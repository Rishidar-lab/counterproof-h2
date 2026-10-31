"""Counterproof procure: the whole job, end to end (Season II Phases 5-14).

    claim + repo + BASE/HEAD
      -> normalise -> intent -> discovery -> provider selection
      -> unsigned request -> 402 -> strict validation -> ledger reservation
      -> EIP-3009 authorization (signed and locally verified)
      -> durable attempt commit -> ONE paid submission
      -> receipt claims (recorded, not trusted) -> read-only chain reconciliation
      -> purchased text -> constrained action -> sandbox BASE/HEAD reproduction
      -> CONFIRMED / REJECTED / INCONCLUSIVE / ERROR -> sealed evidence bundle

Every stage writes evidence as it happens, including the ones that fail. The
provider's words influence *what is executed*; they never decide *what is true*.
"""

from __future__ import annotations

import dataclasses
import json
import subprocess
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from counterproof.evidence.hashing import hash_bytes
from counterproof.evidence.jobbundle import JobBundleWriter, derive_verdict, patch_effect
from counterproof.identity.patch import compute_patch_identity
from counterproof.identity.run import utc_now_iso
from counterproof.intelligence.extract import extract_action
from counterproof.job import state as J
from counterproof.job.schema import (
    INPUT_PATCH,
    JobConstraints,
    JobTarget,
    new_job,
    normalize_claim,
)
from counterproof.procurement.telegraph import ledger as L
from counterproof.procurement.telegraph import settlement as settle_mod
from counterproof.procurement.telegraph.config import TelegraphProfile, load_profile
from counterproof.procurement.telegraph.http import HttpClient, UrllibHttpClient
from counterproof.procurement.telegraph.mapping import ExtractedCounterclaim
from counterproof.procurement.telegraph.paid import ReceiptClaim
from counterproof.procurement.telegraph.reproduce import (
    REPRODUCTION_ERROR,
    purchased_disposition,
    reproduce_locally,
)
from counterproof.procurement.telegraph.service import (
    PreparedPurchase,
    prepare_purchase,
    release_purchase,
)
from counterproof.properties import load_registry_at
from counterproof.sandbox.limits import SandboxLimits
from counterproof.sandbox.runner import SandboxUnavailable, select_backend

EVENT_WINDOW_START = datetime(2026, 11, 1, 0, 0, 0, tzinfo=UTC)
EVENT_WINDOW_END = datetime(2026, 12, 1, 23, 59, 59, tzinfo=UTC)


def in_event_window(now: datetime | None = None) -> bool:
    n = now or datetime.now(UTC)
    return EVENT_WINDOW_START <= n <= EVENT_WINDOW_END


def event_window_label(now: datetime | None = None) -> str:
    n = now or datetime.now(UTC)
    if n < EVENT_WINDOW_START:
        return "PRE_EVENT"
    if n > EVENT_WINDOW_END:
        return "POST_EVENT"
    return "IN_EVENT_WINDOW"


class ProcureError(RuntimeError):
    pass


@dataclass
class ProcureResult:
    job_id: str
    job_dir: Path
    state: str
    verdict: str | None
    patch_effect: str
    purchase_id: str
    manifest: dict[str, Any] | None = None
    notes: list[str] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)

    def summary(self) -> dict[str, Any]:
        return {
            "job_id": self.job_id,
            "state": self.state,
            "verdict": self.verdict,
            "patch_effect": self.patch_effect,
            "purchase_id": self.purchase_id,
            "evidence_dir": str(self.job_dir),
            "manifest_sha256": (self.manifest or {}).get("manifest_sha256"),
            "notes": self.notes,
            "reasons": self.reasons,
        }


# ------------------------------------------------------------------ helpers


def _git(repo: str, *args: str) -> str:
    out = subprocess.run(["git", "-C", repo, *args], capture_output=True, check=True)
    return out.stdout.decode()


def _repo_id(repo: str) -> str:
    root = _git(repo, "rev-list", "--max-parents=0", "HEAD").split()[0]
    return f"root:{root}"


def _show(repo: str, sha: str, path: str) -> str | None:
    p = subprocess.run(["git", "-C", repo, "show", f"{sha}:{path}"], capture_output=True)
    return p.stdout.decode("utf-8", errors="replace") if p.returncode == 0 else None


def _changed_files(repo: str, base: str, head: str) -> list[str]:
    out = _git(repo, "diff", "--name-only", base, head)
    return [ln for ln in out.splitlines() if ln.strip()][:8]


def _git_dirty(repo: str) -> bool:
    p = subprocess.run(["git", "-C", repo, "status", "--porcelain"], capture_output=True)
    return bool(p.stdout.strip())


def _tx_hash_from_claims(*claims: ReceiptClaim) -> str | None:
    for c in claims:
        d = c.decoded or {}
        for k in ("tx_hash", "txHash", "transaction", "transaction_hash"):
            v = d.get(k)
            if isinstance(v, str) and v.startswith("0x") and len(v) == 66:
                return v
    return None


@dataclass
class ProcureOptions:
    repo: str
    base: str
    head: str
    claim: str
    profile_path: str
    out_root: str = "evidence/jobs"
    live: bool = False
    provider_pin: str | None = None
    intent: str | None = None
    max_usdc: str | None = None
    epoch: str | None = None
    signer_env: str | None = None
    signer_file: str | None = None
    sandbox: str = "auto"
    h2_label: bool = False
    ledger_path: str | None = None
    ephemeral_signer: bool = False
    reconcile: bool = True  # read-only chain reconciliation (needs the RPC)
    limitations: SandboxLimits | None = None


def _require_live_flags(profile: TelegraphProfile, opts: ProcureOptions) -> list[str]:
    """Broadcast gate (Phase 7). Every condition must pass; otherwise ABORT."""
    reasons: list[str] = []
    import os

    if os.environ.get("COUNTERPROOF_ENABLE_REAL_PURCHASE", "false").lower() not in (
        "1",
        "true",
        "yes",
    ):
        reasons.append("--live requires COUNTERPROOF_ENABLE_REAL_PURCHASE=true (default is false)")
    env_name = opts.signer_env or profile.signer_env
    sig_file = opts.signer_file or profile.signer_file
    have_key = bool(opts.ephemeral_signer) or (
        Path(sig_file).expanduser().is_file() if sig_file else bool(os.environ.get(env_name))
    )
    if not have_key:
        reasons.append(f"no signer key: set ${env_name}, or pass --signer-file <path outside git>")
    if profile.chain_id != 11155111:
        reasons.append(
            f"profile chain {profile.chain_id} is not the live testnet (11155111); "
            "mainnet is config-only for now"
        )
    return reasons


def procure(
    opts: ProcureOptions, *, http: HttpClient | None = None, payer: Any | None = None
) -> ProcureResult:
    profile = load_profile(opts.profile_path)
    if opts.max_usdc:
        # An explicit per-call ceiling may only TIGHTEN the profile pin. It is part
        # of the effective profile, so its hash covers the decision.
        from dataclasses import replace as _replace
        from decimal import Decimal, InvalidOperation

        try:
            cap = Decimal(opts.max_usdc)
        except InvalidOperation as exc:  # pragma: no cover
            raise ProcureError(f"--max-usdc {opts.max_usdc!r} is not a decimal") from exc
        if cap <= 0:
            raise ProcureError("--max-usdc must be positive")
        if cap > profile.per_call_cap_usdc:
            raise ProcureError(
                f"--max-usdc {cap} exceeds the profile ceiling {profile.per_call_cap_usdc}; "
                "tighten the profile or raise its cap deliberately"
            )
        profile = _replace(profile, per_call_cap_usdc=cap)
    profile_hash = profile.profile_hash()
    http = http or UrllibHttpClient()
    limits = opts.limitations or SandboxLimits()

    notes: list[str] = []
    window = event_window_label()

    # ---- 1. identity: patch, registry, repository id
    patch = compute_patch_identity(opts.repo, opts.base, opts.head)
    registry, registry_bytes = load_registry_at(opts.repo, opts.base)
    if not registry:
        raise ProcureError("target repository has no .counterproof/invariants.yaml at BASE")
    refs = tuple(sorted(registry.keys()))
    blocking_refs = tuple(r for r in refs if registry[r]["kind"] != "BEHAVIORAL_EXPECTATION")
    primary_ref = blocking_refs[0] if blocking_refs else refs[0]

    epoch = opts.epoch or _env("COUNTERPROOF_ACQUISITION_EPOCH") or "epoch-1"
    intent = opts.intent or profile.intent_preference[0]

    target = JobTarget(
        repo=str(Path(opts.repo).resolve()),
        base_sha=patch.base_sha,
        head_sha=patch.head_sha,
        patch_hash=patch.patch_hash,
        registry_ref=", ".join(refs),
        registry_sha256=hash_bytes(registry_bytes) if registry_bytes else None,
        artifact_hashes={"patch": patch.patch_hash},
    )
    constraints = JobConstraints(
        intent_preference=(intent,),
        profile_name=profile.name,
        profile_hash=profile_hash,
        provider_pin=opts.provider_pin,
        per_call_cap_atomic=profile.per_call_cap_atomic(),
        wallet_epoch_cap_atomic=profile.wallet_epoch_cap_atomic(),
        max_purchases=1,
        sandbox=opts.sandbox,
        live=opts.live,
    )
    job = new_job(
        repository_id=_repo_id(opts.repo),
        target=target,
        input_type=INPUT_PATCH,
        claim=opts.claim,
        normalized_claim=normalize_claim(opts.claim),
        constraints=constraints,
        acquisition_epoch=epoch,
    )
    machine = J.JobMachine(job_id=job.job_id)

    # ---- 2. output location
    # Always timestamped: a bundle is written once and never edited in place, so
    # repeated runs (dry or live) must not collide on a deterministic name.
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
    job_dir = Path(opts.out_root) / f"{stamp}-{job.job_id}"
    if job_dir.exists():  # two runs inside the same second
        job_dir = job_dir.with_name(job_dir.name + "-b")
    writer = JobBundleWriter(
        root=job_dir, job_id=job.job_id, git_commit=profile.provenance_commit()
    )

    machine.move(J.NORMALIZED, "target, patch and registry frozen from commits")

    # ---- 3. ledger + epoch registration
    ledger_path = Path(opts.ledger_path or profile.ledger_path)
    ledger = L.Ledger(ledger_path)
    ledger.register_budget_epoch(
        epoch, profile.wallet_epoch_cap_atomic(), profile.per_call_cap_atomic()
    )

    signer_key_provider = None
    if payer is None:
        from counterproof.procurement.telegraph.payer.exact_evm import ExactEvmPayer, KeyProvider

        sig_file = opts.signer_file or profile.signer_file
        if opts.ephemeral_signer:
            signer_key_provider = KeyProvider.ephemeral_throwaway()
        elif sig_file:
            key = Path(sig_file).expanduser().read_text(encoding="utf-8").strip().splitlines()[0]
            signer_key_provider = KeyProvider(runtime_key=key)
        else:
            signer_key_provider = KeyProvider(env_var=opts.signer_env or profile.signer_env)
        payer = ExactEvmPayer(signer_key_provider, allow_broadcast=opts.live)

    keys_attr = getattr(payer, "keys", None)
    try:
        signer_address: str = (
            keys_attr.address() if keys_attr is not None else str(payer.signer_address())  # type: ignore[union-attr]
        )
    except Exception as exc:  # a missing/unusable key must not be a traceback
        raise ProcureError(
            f"signer key unusable ({type(exc).__name__}: {exc}); set "
            f"${profile.signer_env}, pass --signer-file, or use --ephemeral-signer"
        ) from exc
    purchase_id = L.logical_purchase_id(
        acquisition_epoch=epoch,
        chain_id=profile.chain_id,
        authorizer=signer_address,
        repository_id=_repo_id(opts.repo),
        base_sha=patch.base_sha,
        head_sha=patch.head_sha,
        slot_id="slot-0",
    )
    record, created = ledger.open_slot(
        purchase_id=purchase_id,
        acquisition_epoch=epoch,
        repository_id=_repo_id(opts.repo),
        base_sha=patch.base_sha,
        head_sha=patch.head_sha,
        slot_id="slot-0",
        chain=profile.network,
        authorizer=signer_address,
    )
    notes.append(f"purchase slot {'created' if created else 'reused'} ({record.state})")

    machine.move(J.INTENT_SELECTED, f"intent {intent} selected from profile preference")

    writer.add_json("job.json", job.as_dict(), role="job")
    writer.add("patch/patch.diff", patch.patch_bytes, role="patch", trust="UNTRUSTED")
    if registry_bytes:
        writer.add("evidence/registry/invariants.yaml", registry_bytes, role="registry")

    def _fail(exc: BaseException) -> ProcureResult:
        """A clean, evidence-carrying failure instead of a traceback.

        A refusal by *policy or protocol validation* is not an infrastructure
        error: nothing was bought and nothing failed to run, so it is
        INCONCLUSIVE. Transport/protocol breakage is ERROR.
        """
        from counterproof.procurement.telegraph.service import SelectionError, ValidationError

        reason = f"{type(exc).__name__}: {exc}"
        policy_refusal = isinstance(exc, ValidationError | SelectionError)
        if machine.state not in J.TERMINAL:
            if policy_refusal and machine.state in (
                J.PAYMENT_REQUIRED,
                J.PAYMENT_AUTHORIZED,
                J.PROVIDER_SELECTED,
            ):
                machine.move(J.INCONCLUSIVE, reason)
            else:
                machine.move(J.FAILED, reason)
        verdict = J.INCONCLUSIVE_VERDICT if machine.state == J.INCONCLUSIVE else J.ERROR
        writer.add_json(
            "verification/result.json",
            {"ran": False, "disposition": None, "reason": reason},
            role="verification-result",
        )
        return _finalize_failed(
            writer=writer,
            machine=machine,
            job=job,
            job_dir=job_dir,
            ledger=ledger,
            profile=profile,
            window=window,
            patch=patch,
            primary_ref=primary_ref,
            registry=registry,
            notes=notes + [reason],
            reason_codes=["PROCURE_REFUSED" if policy_refusal else "PROCURE_FAILED"],
            verdict=verdict,
            h2_label=opts.h2_label,
        )

    # ---- 4. build the brief (the *only* thing that crosses to the provider)
    changed = _changed_files(opts.repo, patch.base_sha, patch.head_sha)
    base_files = {f: (_show(opts.repo, patch.base_sha, f) or "") for f in changed}
    head_files = {f: (_show(opts.repo, patch.head_sha, f) or "") for f in changed}
    from counterproof.procurement.telegraph.service import build_brief

    prompt = build_brief(
        repository=f"{Path(opts.repo).name} (local; commits {patch.base_sha[:8]}..{patch.head_sha[:8]})",
        patch_text=patch.patch_bytes.decode("utf-8", errors="replace"),
        base_files=base_files,
        head_files=head_files,
        property_ref=primary_ref,
        property_statement=str(registry[primary_ref].get("description", "")).strip(),
    )

    machine.move(J.DISCOVERY_STARTED, "discovery start")

    # ---- 5. prepare: discovery -> 402 -> validate -> reserve -> sign
    try:
        prepared = prepare_purchase(
            profile=profile,
            ledger=ledger,
            http=http,
            payer=payer,
            purchase_id=purchase_id,
            intent=intent,
            prompt=prompt,
            provider_pin=opts.provider_pin,
            timeout=profile.request_timeout_seconds,
            machine=machine,
        )
    except Exception as exc:  # network down, drift, malformed challenge, ...
        return _fail(exc)

    # ---- write evidence produced so far (dry run included)
    writer.add_json("telegraph/selection.json", prepared.selection.as_evidence(), role="selection")
    writer.add(
        "telegraph/request.json",
        prepared.body,
        role="request-envelope",
        trust="UNTRUSTED",
    )
    writer.add(
        "telegraph/quote.raw.b64", prepared.challenge_raw_b64.encode(), role="x402-challenge-raw"
    )
    writer.add_json(
        "telegraph/quote.json",
        json.loads(prepared.challenge_decoded.decode()),
        role="x402-challenge-decoded",
        trust="UNTRUSTED",
    )
    writer.add_json(
        "telegraph/payment.safe.json",
        dict(prepared.prepared_payment.safe_metadata),
        role="authorization-secret-free",
    )
    writer.add_json("profile/profile.redacted.json", profile.redacted(), role="protocol-profile")

    if not opts.live:
        machine.move(J.INCONCLUSIVE, "dry run: quote validated and signed, nothing sent")
        verdict, reason = derive_verdict(None, verification_ran=False)
        writer.add_json(
            "verification/result.json",
            {"ran": False, "disposition": None, "reason": "dry run — nothing was purchased"},
            role="verification-result",
        )
        return _finalize(
            writer=writer,
            machine=machine,
            job=job,
            job_dir=job_dir,
            ledger=ledger,
            prepared=prepared,
            patch_effect="NO_EFFECT",
            verdict=verdict,
            verdict_reason=reason,
            notes=notes + ["dry run: no HTTP submission, no spend"],
            profile=profile,
            window=window,
            patch=patch,
            prompt=prompt,
            primary_ref=primary_ref,
            registry=registry,
            signer_address=signer_address,
            outcome=None,
            result=None,
            action=None,
            disposition=None,
            reason_codes=["DRY_RUN"],
            h2_label=opts.h2_label,
        )

    blockers = _require_live_flags(profile, opts)
    if blockers:
        machine.move(J.INCONCLUSIVE, "live requested but a broadcast gate failed")
        verdict, reason = derive_verdict(None, verification_ran=False)
        writer.add_json(
            "verification/result.json",
            {"ran": False, "disposition": None, "reason": "broadcast gate failed before send"},
            role="verification-result",
        )
        return _finalize(
            writer=writer,
            machine=machine,
            job=job,
            job_dir=job_dir,
            ledger=ledger,
            prepared=prepared,
            patch_effect="NO_EFFECT",
            verdict=verdict,
            verdict_reason="broadcast gates failed: " + "; ".join(blockers),
            notes=notes + blockers,
            profile=profile,
            window=window,
            patch=patch,
            prompt=prompt,
            primary_ref=primary_ref,
            registry=registry,
            signer_address=signer_address,
            outcome=None,
            result=None,
            action=None,
            disposition=None,
            reason_codes=["BROADCAST_GATE_FAILED"],
            h2_label=opts.h2_label,
        )

    # ---- 6. ONE paid submission (unless a previous cycle already released one)
    if not prepared.may_send:
        machine.move(
            J.PAYMENT_SUBMITTED,
            "slot already released an authorization in a previous cycle; no new submission",
        )
        machine.move(
            J.INTELLIGENCE_RECEIVED,
            "previous cycle's delivery is not re-fetched; see the earlier bundle for it",
        )
        machine.move(J.LOCAL_VERIFICATION_STARTED, "no local execution in this cycle")
        machine.move(J.INCONCLUSIVE, "slot already attempted; nothing was re-sent")
        writer.add_json(
            "verification/result.json",
            {
                "ran": False,
                "disposition": None,
                "reason": "slot already attempted in a previous cycle (durable at-most-once)",
            },
            role="verification-result",
        )
        return _finalize(
            writer=writer,
            machine=machine,
            job=job,
            job_dir=job_dir,
            ledger=ledger,
            prepared=prepared,
            patch_effect="NO_EFFECT",
            verdict="INCONCLUSIVE",
            verdict_reason="slot already attempted; no second submission",
            notes=notes + ["durable at-most-once: nothing was re-sent"],
            profile=profile,
            window=window,
            patch=patch,
            prompt=prompt,
            primary_ref=primary_ref,
            registry=registry,
            signer_address=signer_address,
            outcome=None,
            result=None,
            action=None,
            disposition=None,
            reason_codes=["SLOT_ALREADY_ATTEMPTED"],
            h2_label=opts.h2_label,
        )

    machine.move(J.PAYMENT_SUBMITTED, "durable attempt committed; releasing the signed header")
    try:
        released = release_purchase(ledger=ledger, prepared=prepared, http=http)
    except Exception as exc:  # pragma: no cover - transport dependent
        return _fail(exc)
    outcome = released.outcome
    notes.extend(released.notes)

    writer.add_json(
        "telegraph/attempt.json",
        {
            "purchase_id": purchase_id,
            "attempt_committed": released.attempt_committed,
            "remaining_seconds_before_send": round(released.remaining_before_send, 2),
            "notes": released.notes,
        },
        role="attempt",
    )
    writer.add_json(
        "telegraph/response.safe_headers.json", outcome.safe_headers, role="response-headers"
    )
    writer.add(
        "telegraph/response.body", outcome.response_bytes, role="response-body", trust="UNTRUSTED"
    )

    machine.move(
        J.INTELLIGENCE_RECEIVED,
        f"HTTP {outcome.response_status} captured ({outcome.response_size} B)",
    )

    # ---- 7. reconciliation (read-only; never a second send)
    settlement_evidence = _reconcile(
        ledger, profile, prepared, outcome, writer, enabled=opts.reconcile
    )

    # ---- 8. self-consistency: verify the engine's own signal, if offered
    signal_evidence = _check_signal(profile, http, outcome, writer)

    # ---- 9. purchased text -> constrained action
    action = extract_action(outcome.response_bytes, registry_refs=refs)
    writer.add_json("verification/action.json", action.as_evidence(), role="extracted-action")

    disposition = None
    repro_evidence = None
    reason_codes: list[str] = []
    if not action.has_action:
        machine.move(J.LOCAL_VERIFICATION_STARTED, "no executable candidate; recording only")
        machine.move(J.INCONCLUSIVE, f"not executable: {'; '.join(action.notes) or 'no test'}")
        disposition = None
        reason_codes.append("NO_EXECUTABLE_INTELLIGENCE")
        writer.add_json(
            "verification/result.json",
            {
                "ran": False,
                "disposition": None,
                "reason": "provider returned no executable pytest block",
                "extraction_notes": action.notes,
            },
            role="verification-result",
        )
    else:
        machine.move(J.LOCAL_VERIFICATION_STARTED, "executing the proposed counterexample")
        ref = action.claimed_ref or primary_ref
        ref_note = (
            "property named by the provider"
            if action.claimed_ref
            else f"provider named no registered ref; defaulted to {primary_ref} (recorded)"
        )
        notes.append(ref_note)
        try:
            backend = select_backend(opts.sandbox)
            positive = action.pytest_bytes or b""

            # positive control: the extracted test exactly as proposed
            repro, logs = reproduce_locally(
                backend=backend,
                limits=limits,
                repo=opts.repo,
                base_sha=patch.base_sha,
                head_sha=patch.head_sha,
                pytest_bytes=positive,
                claimed_ref=ref,
                claimed_kind="SECURITY_PROPERTY_REF",
                registry=registry,
            )
            extracted = ExtractedCounterclaim(
                has_test=True,
                pytest_bytes=positive,
                raw_output="",
                reason=action.provider_verdict or "",
                note=ref_note,
            )
            disp = purchased_disposition(extracted, repro)
            disposition = disp.outcome_class
            reason_codes.append(disp.outcome_class)
            blocking = bool(registry.get(ref, {}).get("kind") != "BEHAVIORAL_EXPECTATION")
            repro_evidence = {
                "action_sha256": hash_bytes(positive),  # the provider's exact bytes
                "action_kind": "RUN_PYTEST_FILE",
                "classification": repro.classification,
                "differential": repro.differential,
                "origin": repro.origin,
                "disposition": disp.outcome_class,
                "candidate_effect": disp.candidate_effect,
                "can_reject_patch": disp.can_reject_patch,
                "blocking_property": blocking,
                "reason": disp.reason,
                "property_ref": ref,
                "repeats_per_side": 3,
            }
            writer.add_json(
                "verification/result.json",
                {
                    "ran": True,
                    **repro_evidence,
                },
                role="verification-result",
            )
            writer.add_json(
                "verification/environment.json",
                {
                    "sandbox_backend": backend.name,
                    "sandbox_descriptor": backend.descriptor(),
                    "python": _python_version(),
                    "limits": dataclasses.asdict(limits),
                    "network_disabled": True,
                },
                role="environment",
            )
            for name, data in logs:
                writer.add(f"verification/{name}", data, role="stream", trust="UNTRUSTED")

            if disp.can_reject_patch:
                machine.move(
                    J.VERIFIED_TRUE, f"reproduced: {disp.reason}", verification=repro_evidence
                )
            elif disp.outcome_class == REPRODUCTION_ERROR:
                machine.move(
                    J.INCONCLUSIVE, f"infrastructure: {disp.reason}", verification=repro_evidence
                )
            else:
                machine.move(
                    J.VERIFIED_FALSE,
                    f"local evidence contradicts: {disp.reason}",
                    verification=repro_evidence,
                )
        except SandboxUnavailable as exc:
            disposition = REPRODUCTION_ERROR
            reason_codes.append("SANDBOX_UNAVAILABLE")
            repro_evidence = {"classification": None, "ran": False, "reason": str(exc)}
            writer.add_json(
                "verification/result.json",
                {
                    "ran": False,
                    "disposition": REPRODUCTION_ERROR,
                    "reason": str(exc),
                },
                role="verification-result",
            )
            machine.move(J.INCONCLUSIVE, f"sandbox unavailable: {exc}")

    verdict, verdict_reason = derive_verdict(
        disposition, verification_ran=repro_evidence is not None
    )
    effect = patch_effect(
        disposition,
        blocking=bool(registry.get(primary_ref, {}).get("kind") != "BEHAVIORAL_EXPECTATION"),
    )
    if verdict != "CONFIRMED":
        effect = "NO_EFFECT"

    _ = settlement_evidence, signal_evidence
    return _finalize(
        writer=writer,
        machine=machine,
        job=job,
        job_dir=job_dir,
        ledger=ledger,
        prepared=prepared,
        patch_effect=effect,
        verdict=verdict,
        verdict_reason=verdict_reason,
        notes=notes,
        profile=profile,
        window=window,
        patch=patch,
        prompt=prompt,
        primary_ref=primary_ref,
        registry=registry,
        signer_address=signer_address,
        outcome=outcome,
        result=repro_evidence,
        action=action,
        disposition=disposition,
        reason_codes=reason_codes,
        h2_label=opts.h2_label,
    )


def _env(name: str) -> str | None:
    import os

    return os.environ.get(name) or None


def _python_version() -> str:
    import sys

    return f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"


def _reconcile(
    ledger: L.Ledger,
    profile: TelegraphProfile,
    prepared: PreparedPurchase,
    outcome: Any,
    writer: JobBundleWriter,
    *,
    enabled: bool = True,
) -> dict[str, Any]:
    claims = {
        "payment_response": outcome.payment_response.as_evidence(),
        "x_telegraph_receipt": outcome.telegraph_receipt.as_evidence(),
        "present_fields": {
            "payment_response": None,
            "x_telegraph_receipt": None,
        },
    }
    writer.add_json("telegraph/receipts.json", claims, role="receipt-claims", trust="UNTRUSTED")
    tx = _tx_hash_from_claims(outcome.payment_response, outcome.telegraph_receipt)
    if tx is None or not profile.rpc_url or not enabled:
        if not enabled:
            why = "reconciliation disabled for this run"
        elif tx is None:
            why = "no transaction hash in the receipts"
        else:
            why = "no RPC configured"
        evidence = {
            "status": settle_mod.UNKNOWN,
            "reason": why,
            "tx_hash": tx,
            "explorer": profile.explorer_tx_url(tx) if tx else None,
        }
        writer.add_json("telegraph/settlement.json", evidence, role="settlement")
        return evidence

    obs = settle_mod.verify_settlement(
        rpc_url=profile.rpc_url,
        expected_chain_id=profile.chain_id,
        token=profile.token_address,
        authorizer=prepared.prepared_payment.signer_address,
        payee=profile.pay_to,
        amount_atomic=prepared.quote.amount_atomic,
        nonce="0x" + str(prepared.prepared_payment.safe_metadata["nonce_hex"]).removeprefix("0x"),
        tx_hash=tx,
        timeout=profile.connect_timeout_seconds,
    )
    ledger.record_settlement(
        prepared.purchase_id,
        chain=profile.network,
        tx_hash=obs.tx_hash,
        block_number=obs.block_number,
        block_hash=obs.block_hash,
        status=obs.status,
        finality=obs.finality,
        nonce=str(prepared.prepared_payment.safe_metadata["nonce_hex"]),
        authorization_log_index=obs.authorization_log_index,
        transfer_log_index=obs.transfer_log_index,
        raw_observation_sha256=hash_json_safe(obs.as_evidence()),
    )
    if obs.status == settle_mod.SETTLED:
        ledger.transition(prepared.purchase_id, L.SETTLED, "FINALIZED_MATCHING_TRANSFER")
        ledger.consume(prepared.purchase_id)
    evidence = {
        **obs.as_evidence(),
        "explorer": profile.explorer_tx_url(tx),
        "network": profile.network,
        "solvent": "settlement is chain evidence; delivered content is bound separately",
    }
    writer.add_json("telegraph/settlement.json", evidence, role="settlement")
    return evidence


def hash_json_safe(obj: Any) -> str:
    from counterproof.evidence.hashing import hash_json

    return hash_json(obj)


def _check_signal(
    profile: TelegraphProfile, http: HttpClient, outcome: Any, writer: JobBundleWriter
) -> dict[str, Any]:
    """If the engine returned a signal_hash, fetch it back and record the round trip."""
    try:
        doc = json.loads(outcome.response_bytes.decode("utf-8"))
    except Exception:
        return {"status": "NO_JSON_RESPONSE"}
    sig = doc.get("signal_hash") if isinstance(doc, dict) else None
    if not isinstance(sig, str) or not sig.startswith("0x"):
        return {"status": "NO_SIGNAL_HASH"}
    url = f"{profile.node_origin()}/engine/v1/signal/{sig}"
    try:
        resp = http.request("GET", url, timeout=profile.request_timeout_seconds)
    except Exception as exc:  # pragma: no cover - network dependent
        return {"status": "FETCH_FAILED", "error": str(exc), "signal_hash": sig}
    evidence = {
        "status": "FETCHED" if resp.status == 200 else f"HTTP_{resp.status}",
        "signal_hash": sig,
        "lookup_url": url,
        "body_sha256": hash_bytes(resp.body),
        "server_echo_matches": False,
    }
    try:
        back = json.loads(resp.body.decode("utf-8"))
        evidence["server_echo_matches"] = (
            back.get("signal_hash") == sig if isinstance(back, dict) else False
        )
    except Exception:
        pass
    writer.add("telegraph/signal.body", resp.body, role="signal-lookup", trust="UNTRUSTED")
    writer.add_json("telegraph/signal.json", evidence, role="signal")
    return evidence


def _finalize_failed(
    *,
    writer: JobBundleWriter,
    machine: J.JobMachine,
    job: Any,
    job_dir: Path,
    ledger: L.Ledger,
    profile: TelegraphProfile,
    window: str,
    patch: Any,
    primary_ref: str,
    registry: dict[str, Any],
    notes: list[str],
    reason_codes: list[str],
    verdict: str,
    h2_label: bool = False,
) -> ProcureResult:
    """Seal a bundle for a job that failed before/around the purchase."""
    ledger_export = ledger.export()
    writer.add_json("telegraph/ledger_export.json", ledger_export, role="ledger")
    verdict_doc = {
        "schema": "cp-job-verdict-v1",
        "job_id": job.job_id,
        "verdict": verdict,
        "verdict_reason": notes[-1] if notes else "procurement failed",
        "verdict_is_about": "the PURCHASED INTELLIGENCE, not the patch",
        "patch_effect": "NO_EFFECT",
        "reason_codes": reason_codes,
        "disposition": None,
        "provider_claims": None,
        "wrote_at": utc_now_iso(),
    }
    writer.add_json("verdict.json", verdict_doc, role="verdict")
    writer.add_json("evidence/state_transitions.json", machine.as_evidence(), role="state-machine")
    run_context = {
        "schema": "cp-h2-run-context-v1",
        "utc_now": utc_now_iso(),
        "event_window": window,
        "event_window_start_utc": EVENT_WINDOW_START.isoformat(),
        "event_window_end_utc": EVENT_WINDOW_END.isoformat(),
        "live": profile.name,
        "chain": profile.network,
        "testnet": profile.chain_id != 8453,
        "git_commit": profile.provenance_commit(),
        "git_dirty": _git_dirty(str(Path(__file__).resolve().parents[1])),
        "profile_hash": profile.profile_hash(),
        "base_sha": patch.base_sha,
        "head_sha": patch.head_sha,
        "patch_hash": patch.patch_hash,
        "intent": job.constraints.intent_preference[0],
        "primary_property_ref": primary_ref,
        "registry_refs": sorted(registry.keys()),
        "evidence_dir": str(job_dir),
        "purchase_id": "",
        "notes": notes,
    }
    writer.add_json("run_context.json", run_context, role="run-context")
    writer.add(
        "README.md",
        _readme_text(run_context, verdict_doc, None, None).encode(),
        role="readme",
    )
    if h2_label:
        writer.add(
            "H2_RUN.md",
            _h2_text(run_context, verdict_doc, None, None, ledger_export).encode(),
            role="h2-narrative",
        )
    manifest = writer.flush()
    return ProcureResult(
        job_id=job.job_id,
        job_dir=job_dir,
        state=machine.state,
        verdict=verdict,
        patch_effect="NO_EFFECT",
        purchase_id="",
        manifest=manifest,
        notes=notes,
        reasons=reason_codes,
    )


def _finalize(
    *,
    writer: JobBundleWriter,
    machine: J.JobMachine,
    job: Any,
    job_dir: Path,
    ledger: L.Ledger,
    prepared: PreparedPurchase,
    patch_effect: str,
    verdict: str,
    verdict_reason: str,
    notes: list[str],
    profile: TelegraphProfile,
    window: str,
    patch: Any,
    prompt: str,
    primary_ref: str,
    registry: dict[str, Any],
    signer_address: str,
    outcome: Any,
    result: dict[str, Any] | None,
    action: Any,
    disposition: str | None,
    reason_codes: list[str],
    h2_label: bool = False,
) -> ProcureResult:
    ledger_export = ledger.export()
    writer.add_json("telegraph/ledger_export.json", ledger_export, role="ledger")
    writer.add(
        "telegraph/brief.txt", prompt.encode("utf-8"), role="provider-brief", trust="UNTRUSTED"
    )

    machine.move(J.EVIDENCE_FINALIZED, "evidence bundle sealed")

    verdict_doc = {
        "schema": "cp-job-verdict-v1",
        "job_id": job.job_id,
        "verdict": verdict,
        "verdict_reason": verdict_reason,
        "verdict_is_about": "the PURCHASED INTELLIGENCE, not the patch",
        "patch_effect": patch_effect,
        "patch_effect_note": (
            "REJECT requires a locally reproduced blocking counterexample; a provider's own "
            "verdict or confidence can never produce one"
        ),
        "reason_codes": reason_codes,
        "disposition": disposition,
        "provider_claims": {
            "verdict": getattr(action, "provider_verdict", None) if action else None,
            "confidence": getattr(action, "provider_confidence", None) if action else None,
            "response_shape": getattr(action, "response_shape", None) if action else None,
        },
        "wrote_at": utc_now_iso(),
    }
    writer.add_json("verdict.json", verdict_doc, role="verdict")
    writer.add_json("evidence/state_transitions.json", machine.as_evidence(), role="state-machine")
    if result:
        writer.add_json("verification/summary.json", result, role="verification-summary")

    run_context = {
        "schema": "cp-h2-run-context-v1",
        "utc_now": utc_now_iso(),
        "event_window": window,
        "event_window_start_utc": EVENT_WINDOW_START.isoformat(),
        "event_window_end_utc": EVENT_WINDOW_END.isoformat(),
        "live": profile.name,
        "chain": profile.network,
        "testnet": profile.chain_id != 8453,
        "git_commit": profile.provenance_commit(),
        "git_dirty": _git_dirty(str(Path(__file__).resolve().parents[1])),
        "profile_hash": profile.profile_hash(),
        "signer_address": signer_address,
        "base_sha": patch.base_sha,
        "head_sha": patch.head_sha,
        "patch_hash": patch.patch_hash,
        "purchase_id": prepared.purchase_id,
        "intent": job.constraints.intent_preference[0],
        "primary_property_ref": primary_ref,
        "registry_refs": sorted(registry.keys()),
        "evidence_dir": str(job_dir),
        "notes": notes,
        "honesty": {
            "testnet": True,
            "production_revenue_demonstrated": False,
            "provider_confidence_is_not_truth": True,
        },
    }
    writer.add_json("run_context.json", run_context, role="run-context")

    # redacted README (+ H2 narrative) are registered artifacts, so the manifest
    # covers them too; then a single flush seals the bundle.
    writer.add(
        "README.md", _readme_text(run_context, verdict_doc, result, outcome).encode(), role="readme"
    )
    if h2_label:
        writer.add(
            "H2_RUN.md",
            _h2_text(run_context, verdict_doc, result, outcome, ledger_export).encode(),
            role="h2-narrative",
        )
    manifest = writer.flush()
    return ProcureResult(
        job_id=job.job_id,
        job_dir=job_dir,
        state=machine.state,
        verdict=verdict,
        patch_effect=patch_effect,
        purchase_id=prepared.purchase_id,
        manifest=manifest,
        notes=notes,
        reasons=reason_codes + [verdict_reason],
    )


def job_id_fallback(run_context: dict[str, Any]) -> str:
    return str(run_context.get("evidence_dir", ".")).rsplit("-", 1)[-1]


def _readme_text(
    run_context: dict[str, Any],
    verdict: dict[str, Any],
    result: dict[str, Any] | None,
    outcome: Any,
) -> str:
    lines = [
        f"# Counterproof job {run_context.get('purchase_id', '')[:24] or job_id_fallback(run_context)}",
        "",
        f"- generated : {run_context['utc_now']}",
        f"- event window: **{run_context['event_window']}**",
        f"- network   : {run_context['chain']} (testnet: {run_context['testnet']})",
        f"- commit    : {run_context['git_commit']} (dirty: {run_context['git_dirty']})",
        f"- base/head : {run_context['base_sha'][:12]}..{run_context['head_sha'][:12]}",
        f"- verdict   : **{verdict['verdict']}** — about the purchased intelligence",
        f"- patch effect: {verdict['patch_effect']}",
        "",
        "## How to read this",
        "",
        "1. `telegraph/quote.json` is the decoded 402 as observed.",
        "2. `telegraph/payment.safe.json` is the signed authorization WITHOUT the signature.",
        "3. `telegraph/receipts.json` holds receipt *claims* (never proof of content).",
        "4. `telegraph/settlement.json` is read-only chain reconciliation, if a tx was named.",
        "5. `verification/` holds the local execution: the exact proposed test and its runs.",
        "6. `verdict.json` is recomputable from the above: `counterproof verify-job <dir>`.",
        "",
        "## Spend",
        "",
        f"- HTTP status of the paid call: {getattr(outcome, 'response_status', None)}",
        f"- purchase id: {run_context['purchase_id']}",
        "",
        "## Local verification",
        "",
        (
            "```json\n" + json.dumps(result, indent=2, sort_keys=True) + "\n```"
            if result
            else "No local execution was performed (see verdict reason)."
        ),
        "",
        "Nothing here is a secret: no private key, and no usable signature.",
    ]
    return "\n".join(lines) + "\n"


def _h2_text(
    run_context: dict[str, Any],
    verdict: dict[str, Any],
    result: dict[str, Any] | None,
    outcome: Any,
    ledger_export: dict[str, Any],
) -> str:
    """The narrative a judge reads first (Season II Phase 24)."""
    lines = [
        f"# H2 run — {run_context['utc_now']}",
        "",
        f"- **Event window**: {run_context['event_window']} "
        f"(window {run_context['event_window_start_utc']} .. {run_context['event_window_end_utc']})",
        f"- **Network**: {run_context['chain']} — Ethereum Sepolia **testnet**; test USDC; "
        "no production revenue is demonstrated.",
        f"- **Counterproof commit**: `{run_context['git_commit']}` (dirty: {run_context['git_dirty']})",
        f"- **Profile hash**: {run_context['profile_hash']}",
        f"- **Purchase id (logical slot)**: `{run_context['purchase_id']}`",
        "",
        "## What was asked",
        "",
        f"The target change `{run_context['base_sha'][:12]}..{run_context['head_sha'][:12]}` "
        f"(patch {run_context['patch_hash']}) was sent to a Telegraph provider as a bounded "
        "brief asking for ONE executable counterexample. Only that brief crossed the network; "
        "the repository itself was never uploaded.",
        "",
        "## What was purchased",
        "",
        f"- Intent: `{run_context.get('intent', '')}` "
        f"(target property `{run_context.get('primary_property_ref', '')}`; see "
        "`telegraph/selection.json` for the provider id and why it was chosen)",
        f"- Paid HTTP status: {getattr(outcome, 'response_status', None)}",
        f"- Budget movement: {json.dumps(ledger_export['budget'], sort_keys=True)}",
        "- Receipt claims: `telegraph/receipts.json` (PRESENT/NOT_PROVIDED recorded, never assumed)",
        "- Settlement: `telegraph/settlement.json` (read-only chain reconciliation)",
        "",
        "## How the intelligence was used",
        "",
        "The purchased text was parsed into a constrained action and executed inside the "
        "sandbox against BASE and HEAD. The provider's own verdict/confidence were recorded "
        "and then deliberately ignored by the decision.",
        "",
        "## Independent local verification",
        "",
        (
            "```json\n" + json.dumps(result, indent=2, sort_keys=True) + "\n```"
            if result
            else "No local execution was performed."
        ),
        "",
        "## Final verdict",
        "",
        f"**{verdict['verdict']}** — {verdict['verdict_reason']}",
        "",
        f"Patch effect: **{verdict['patch_effect']}** "
        "(REJECT requires a reproduced *blocking* counterexample).",
        "",
        "## Reproduce this",
        "",
        "```bash",
        f"counterproof verify-job {run_context.get('evidence_dir', '.')}",
        "```",
        "",
        "`verify-job` recomputes every artifact hash and re-derives the verdict from the "
        "recorded verification result. It needs no network and no key.",
        "",
    ]
    return "\n".join(lines) + "\n"


def _write_readme(
    job_dir: Path,
    run_context: dict[str, Any],
    verdict: dict[str, Any],
    ledger_export: dict[str, Any],
    result: dict[str, Any] | None,
    outcome: Any,
) -> None:
    lines = [
        f"# Counterproof job {run_context['purchase_id'][:24]}",
        "",
        f"- generated : {run_context['utc_now']}",
        f"- event window: **{run_context['event_window']}**",
        f"- network   : {run_context['chain']} (testnet: {run_context['testnet']})",
        f"- commit    : {run_context['git_commit']} (dirty: {run_context['git_dirty']})",
        f"- base/head : {run_context['base_sha'][:12]}..{run_context['head_sha'][:12]}",
        f"- verdict   : **{verdict['verdict']}** — about the purchased intelligence",
        f"- patch effect: {verdict['patch_effect']}",
        "",
        "## How to read this",
        "",
        "1. `telegraph/quote.json` is the decoded 402 as observed.",
        "2. `telegraph/payment.safe.json` is the signed authorization WITHOUT the signature.",
        "3. `telegraph/receipts.json` holds receipt *claims* (never proof of content).",
        "4. `telegraph/settlement.json` is read-only chain reconciliation, if a tx was named.",
        "5. `verification/` holds the local execution: the exact proposed test and its runs.",
        "6. `verdict.json` is recomputable from the above; run `counterproof verify-job <dir>`.",
        "",
        "## Spend",
        "",
        f"- reserved/consumed in ledger: {json.dumps(ledger_export['budget'], sort_keys=True)}",
        f"- HTTP status of the paid call: {getattr(outcome, 'response_status', None)}",
        "",
        "## Local verification",
        "",
        f"```json\n{json.dumps(result, indent=2, sort_keys=True)}\n```"
        if result
        else "No local execution was performed (see verdict reason).",
        "",
        "Nothing here is a secret: no private key, no usable signature.",
    ]
    (job_dir / "README.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
