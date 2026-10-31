"""counterproof doctor — one command that says what is usable right now.

Checks are explicit and independent. Nothing here spends money: the worst it does
is an unpaid GET to the discovery endpoint. It never prints a private key — only
the derived address and the *name* of the variable that holds it.

Exit code 0 => every critical check passed. 2 => at least one critical check
failed and a live run would be refused (fail closed).
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from counterproof.identity.run import utc_now_iso

OK = "OK"
WARN = "WARN"
FAIL = "FAIL"


@dataclass
class Check:
    name: str
    status: str
    detail: str
    critical: bool = True

    def as_dict(self) -> dict[str, Any]:
        return {"check": self.name, "status": self.status, "detail": self.detail}


@dataclass
class DoctorReport:
    checks: list[Check] = field(default_factory=list)

    def add(self, name: str, status: str, detail: str, *, critical: bool = True) -> None:
        self.checks.append(Check(name, status, detail, critical))

    @property
    def failed(self) -> list[Check]:
        return [c for c in self.checks if c.status == FAIL and c.critical]

    def as_dict(self) -> dict[str, Any]:
        return {
            "schema": "cp-doctor-v1",
            "at": utc_now_iso(),
            "ok": not self.failed,
            "checks": [c.as_dict() for c in self.checks],
        }


def run_doctor(
    *,
    profile_path: str = "config/telegraph/sepolia.yaml",
    ledger_path: str | None = None,
    target_repo: str | None = None,
    do_network: bool = True,
) -> DoctorReport:
    r = DoctorReport()

    # ---- runtime
    py = sys.version_info
    if (py.major, py.minor) >= (3, 12):
        r.add("python", OK, f"{py.major}.{py.minor}.{py.micro}")
    else:
        r.add("python", FAIL, f"{py.major}.{py.minor} < 3.12")

    for mod, critical in (
        ("rfc8785", True),
        ("jsonschema", True),
        ("yaml", True),
        ("eth_account", True),
    ):
        try:
            __import__(mod)
            r.add(f"dep:{mod}", OK, "importable")
        except Exception as exc:  # pragma: no cover - env dependent
            r.add(f"dep:{mod}", FAIL if critical else WARN, f"{exc}", critical=critical)

    # ---- profile
    profile = None
    try:
        from counterproof.procurement.telegraph.config import load_profile

        profile = load_profile(profile_path)
        r.add(
            "profile",
            OK,
            f"{profile.name}: {profile.label or profile.network} (hash {profile.profile_hash()[:23]}…)",
        )
    except Exception as exc:
        r.add("profile", FAIL, f"{profile_path}: {exc}")

    # ---- event window
    from counterproof.procure import EVENT_WINDOW_END, EVENT_WINDOW_START, event_window_label

    label = event_window_label()
    r.add(
        "event_window",
        OK if label == "IN_EVENT_WINDOW" else WARN,
        f"{label} ({utc_now_iso()}; window {EVENT_WINDOW_START.date()}..{EVENT_WINDOW_END.date()})",
        critical=False,
    )

    # ---- broadcast gate
    import os

    enabled = os.environ.get("COUNTERPROOF_ENABLE_REAL_PURCHASE", "false").lower() in (
        "1",
        "true",
        "yes",
    )
    r.add(
        "broadcast_gate",
        OK if enabled else WARN,
        "COUNTERPROOF_ENABLE_REAL_PURCHASE="
        + ("true" if enabled else "false (real spend disabled)"),
        critical=False,
    )

    # ---- signer (never prints the key)
    if profile is not None:
        env_name = profile.signer_env
        key = os.environ.get(env_name)
        sig_file = None
        if not key and profile.signer_file:
            p = Path(profile.signer_file).expanduser()
            if p.is_file():
                key = p.read_text().strip().splitlines()[0]
                sig_file = str(p)
        if key:
            try:
                from counterproof.procurement.telegraph.payer.eip3009 import address_from_key

                addr = address_from_key(key)
                r.add("signer", OK, f"address {addr} (from {sig_file or '$' + env_name})")
                if profile.rpc_url:
                    from counterproof.procurement.telegraph.settlement import token_balance

                    bal = token_balance(
                        rpc_url=profile.rpc_url, token=profile.token_address, address=addr
                    )
                    need = profile.per_call_cap_atomic()
                    if bal is None:
                        r.add(
                            "balance", WARN, "test-USDC balance unavailable (RPC)", critical=False
                        )
                    elif bal >= need:
                        r.add("balance", OK, f"{bal} base units (>= {need} needed for one call)")
                    else:
                        r.add(
                            "balance",
                            WARN,
                            f"{bal} base units of test USDC — fund for a live run "
                            "(scripts/h2_wallet.sh --fund-cmd)",
                            critical=False,
                        )
            except Exception as exc:
                r.add("signer", FAIL, f"key present but unusable: {exc}")
        else:
            r.add(
                "signer",
                WARN,
                f"no key in ${env_name} and no --signer-file (dry runs still work)",
                critical=False,
            )

    # ---- ledger + evidence dirs
    lp = Path(
        ledger_path or (profile.ledger_path if profile else "evidence/ledger/payments.sqlite3")
    )
    try:
        from counterproof.procurement.telegraph.ledger import Ledger

        led = Ledger(lp)
        budget = led.budget_summary()
        findings = led.verify_event_chain()
        led.close()
        r.add(
            "ledger",
            OK if not findings else FAIL,
            f"{lp} epoch={budget.get('wallet_epoch')} reserved={budget.get('reserved_atomic')} "
            f"consumed={budget.get('consumed_atomic')} events_ok={not findings}",
        )
    except Exception as exc:
        r.add("ledger", FAIL, f"{lp}: {exc}")

    # ---- sandbox
    try:
        from counterproof.sandbox.runner import BubblewrapBackend, DockerBackend

        for b in (DockerBackend(), BubblewrapBackend()):
            ok, why = b.available()
            r.add(
                f"sandbox:{b.name}",
                OK if ok else WARN,
                "usable" if ok else why,
                critical=False,
            )
        if not any(c.status == OK for c in r.checks if c.name.startswith("sandbox:")):
            r.add("sandbox", FAIL, "no usable sandbox backend; local verification impossible")
        else:
            r.add("sandbox", OK, "at least one backend available")
    except Exception as exc:  # pragma: no cover
        r.add("sandbox", FAIL, str(exc))

    # ---- target repo
    if target_repo:
        p = Path(target_repo)
        reg = p / ".counterproof" / "invariants.yaml"
        r.add(
            "target_registry",
            OK if reg.is_file() else FAIL,
            f"{reg} {'found' if reg.is_file() else 'missing'}",
        )

    # ---- network (unpaid)
    if do_network and profile is not None:
        try:
            from counterproof.procurement.telegraph.discovery import discover
            from counterproof.procurement.telegraph.http import UrllibHttpClient

            snap = discover(profile.node_origin(), UrllibHttpClient(), timeout=20.0)
            r.add(
                "telegraph_discovery",
                OK,
                f"{snap.url} -> {snap.http_status}, {snap.count} providers, sha256 {snap.snapshot_hash[7:23]}…",
            )
            from counterproof.procurement.telegraph.service import SelectionError, select_provider

            for intent in profile.intent_preference:
                try:
                    sel = select_provider(profile, snap, intent=intent)
                    r.add(
                        f"provider:{intent}",
                        OK,
                        f"id {sel.provider.provider_id} ({sel.provider.name}) mapper {sel.mapper}",
                        critical=False,
                    )
                except SelectionError as exc:
                    r.add(f"provider:{intent}", WARN, str(exc), critical=False)
        except Exception as exc:
            r.add("telegraph_discovery", FAIL, f"{exc}")

    return r


def render(report: DoctorReport) -> str:
    lines = []
    for c in report.checks:
        mark = {"OK": "ok  ", "WARN": "warn", "FAIL": "FAIL"}[c.status]
        lines.append(f"[{mark}] {c.name:22s} {c.detail}")
    lines.append("")
    if report.failed:
        lines.append(f"{len(report.failed)} critical check(s) failed — a live run would be refused")
    else:
        lines.append("all critical checks passed")
    return "\n".join(lines)


def doctor_json(report: DoctorReport) -> str:
    return json.dumps(report.as_dict(), indent=2, sort_keys=True)
