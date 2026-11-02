"""Independent on-chain re-check of a sealed bundle's settlement claim.

``counterproof verify-job`` is complete but *offline*: it proves a bundle is
internally consistent and that its verdict re-derives from its own bytes. It
cannot distinguish a real settlement from a self-consistent fabrication, because
both are only bytes in the bundle.

Counterproof's thesis is that a claim is not evidence until it is reproduced
against something the claimant does not control. This module applies that standard
to Counterproof's *own* payment claim: it reads the settlement the bundle asserts,
re-establishes it from public JSON-RPC endpoints, and compares the two field by
field.

Properties, because a reviewer should not have to trust this file either:

* **Read-only.** Only ``eth_chainId``, ``eth_getTransactionReceipt`` and
  ``eth_getBlockByNumber`` are issued. Nothing is signed, sent or spent.
* **Expected values come from the bundle, never from the config.** The question is
  "does the chain agree with what this bundle claims", not "does the chain agree
  with our profile". Profile drift is reported separately, as a note.
* **"I could not learn" is never reported as "the claim is false."** This is the
  load-bearing distinction. A public endpoint that does not serve a historical
  receipt answers ``result: null``, which is indistinguishable in shape from a
  transaction that never existed — and the endpoint pinned in the profile does
  exactly this for most requests (measured 2026-11-02: 1 of 5 attempts served the
  receipt; the rest returned null). A verifier that called that a mismatch would
  make a **true** claim look refuted. So a receipt that is not served is retried,
  then tried at another endpoint, and if no endpoint serves it the result is
  UNVERIFIED (exit 3) — never MISMATCH.
* **Only a real answer can refute.** A served receipt that is reverted, or whose
  token logs do not match the claimed authorizer/payee/amount/nonce, is a genuine
  answer and exits 1.
* **Finality is reported, never upgraded.** The capture-time observation used a
  depth policy; this re-check prefers the strict finalized-head rule. Whichever
  rule was satisfied is printed verbatim. Neither is called "irreversible".
* **Writes nothing unless ``--out`` is given.**
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path
from typing import Any

from counterproof.procurement.telegraph.settlement import (
    SETTLED,
    RpcObservation,
    SettlementObservation,
    verify_settlement,
)

SCHEMA = "cp-onchain-recheck-v1"

EXIT_OK = 0
EXIT_MISMATCH = 1
EXIT_USAGE = 2
EXIT_UNVERIFIED = 3

# Measured 2026-11-02 against the sealed qualifying transaction. publicnode is the
# endpoint pinned in the profile and is therefore tried first, but it is a load
# balancer whose members mostly do not serve this historical receipt, so a second
# endpoint is needed for the check to be reproducible at all. Both are public and
# keyless; see docs/REPRODUCIBILITY.md for the per-endpoint measurements.
DEFAULT_RPCS: tuple[str, ...] = (
    "https://ethereum-sepolia-rpc.publicnode.com",
    "https://1rpc.io/sepolia",
)

# How an endpoint's non-settlement answer is classified. Only ANSWERED can refute.
ENDPOINT = "ENDPOINT_COULD_NOT_ANSWER"
NOT_SERVED = "RECEIPT_NOT_SERVED_BY_THIS_ENDPOINT"
NOT_FINAL = "INCLUDED_BUT_NOT_FINAL_UNDER_THIS_RULE"
ANSWERED = "ENDPOINT_ANSWERED_AND_DISAGREES"

# Fields compared between the bundle's claim and the independent observation.
_COMPARED: tuple[tuple[str, str], ...] = (
    ("tx_hash", "tx_hash"),
    ("block_number", "block_number"),
    ("block_hash", "block_hash"),
    ("authorization_log_index", "authorization_log_index"),
    ("transfer_log_index", "transfer_log_index"),
)


class ClaimError(RuntimeError):
    """The bundle does not carry a settlement claim this module can re-check."""


# --------------------------------------------------------------------- the claim


def _read_json(path: Path) -> dict[str, Any]:
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise ClaimError(f"missing artifact: {path.name}") from exc
    except json.JSONDecodeError as exc:
        raise ClaimError(f"{path.name} is not valid JSON: {exc}") from exc
    if not isinstance(doc, dict):
        raise ClaimError(f"{path.name} is not a JSON object")
    return doc


def _chain_id_from_network(network: str) -> int:
    """``eip155:11155111`` -> 11155111. Anything else is a refusal, not a guess."""
    prefix = "eip155:"
    if not network.startswith(prefix):
        raise ClaimError(f"unsupported network identifier {network!r} (expected eip155:<id>)")
    tail = network[len(prefix) :]
    if not tail.isdigit():
        raise ClaimError(f"non-numeric chain id in network identifier {network!r}")
    return int(tail)


def read_claim(bundle: Path) -> dict[str, Any]:
    """Extract the settlement claim a bundle makes, from the bundle alone.

    Cross-checks the two places the bundle records the authorization nonce
    (``settlement_proof.json`` and ``authorization.json``); disagreement between
    them is a claim defect and is raised here rather than silently resolved.
    """
    proof = _read_json(bundle / "settlement_proof.json")
    fields = proof.get("fields")
    if not isinstance(fields, dict):
        raise ClaimError("settlement_proof.json has no `fields` object")

    status = proof.get("status")
    if status != SETTLED:
        raise ClaimError(f"bundle does not claim a settlement (status {status!r})")

    required = ("authorizer", "payee", "token", "amount_atomic", "nonce")
    missing = [k for k in required if not fields.get(k)]
    if missing:
        raise ClaimError("settlement_proof.json#/fields lacks " + ", ".join(missing))

    try:
        amount = int(str(fields["amount_atomic"]))
    except ValueError as exc:
        raise ClaimError(f"amount_atomic {fields['amount_atomic']!r} is not an integer") from exc

    nonce = str(fields["nonce"])
    auth_path = bundle / "authorization.json"
    if auth_path.is_file():
        recorded = str(_read_json(auth_path).get("nonce_hex") or "")
        if recorded and recorded.lower() != nonce.lower():
            raise ClaimError(
                "the bundle disagrees with itself about the authorization nonce: "
                f"settlement_proof {nonce} != authorization {recorded}"
            )

    ctx_path = bundle / "run_context.json"
    network = ""
    if ctx_path.is_file():
        network = str(_read_json(ctx_path).get("chain") or "")
    if not network:
        raise ClaimError("run_context.json does not record the chain the payment was made on")

    return {
        "bundle": str(bundle),
        "network": network,
        "chain_id": _chain_id_from_network(network),
        "status": status,
        "tx_hash": str(proof.get("tx_hash") or ""),
        "block_number": proof.get("block_number"),
        "block_hash": proof.get("block_hash"),
        "authorization_log_index": proof.get("authorization_log_index"),
        "transfer_log_index": proof.get("transfer_log_index"),
        "finality_at_capture": proof.get("finality"),
        "confirmations_at_capture": fields.get("confirmations"),
        "authorizer": str(fields["authorizer"]),
        "payee": str(fields["payee"]),
        "token": str(fields["token"]),
        "amount_atomic": amount,
        "nonce": nonce,
    }


# ------------------------------------------------------------- classification


def classify(observed: SettlementObservation) -> str:
    """Why did this endpoint not establish the settlement? Only ANSWERED refutes.

    ``verify_settlement`` is deliberately fail-closed and collapses every negative
    into ``UNKNOWN`` plus a reason, because for *deciding whether to proceed* the
    difference does not matter. For *re-checking a historical claim* it is the whole
    question, so the reasons are separated here.
    """
    r = observed.reason
    if "transport failure" in r or "unavailable" in r or "exposes no finalized head" in r:
        return ENDPOINT
    if "!= expected" in r:  # this endpoint serves a different chain than the claim
        return ENDPOINT
    if "no receipt yet" in r:
        return NOT_SERVED
    if "above finalized head" in r or "< policy minimum" in r:
        return NOT_FINAL
    return ANSWERED


def compare(claim: dict[str, Any], observed: SettlementObservation) -> list[str]:
    """Field-by-field comparison of an established settlement against the claim.

    Pure: no I/O, so the fail-closed behaviour is testable without a network.
    """
    findings: list[str] = []

    if observed.status != SETTLED:
        findings.append(f"[CHAIN] the chain does not establish settlement: {observed.reason}")

    for label, attr in _COMPARED:
        want = claim.get(label)
        got = getattr(observed, attr, None)
        if want is None:
            continue
        if got is None:
            findings.append(f"[CHAIN] {label}: claimed {want!r}, chain reported nothing")
            continue
        if isinstance(want, str) and isinstance(got, str):
            if want.lower() != got.lower():
                findings.append(f"[CHAIN] {label}: claimed {want}, chain says {got}")
        elif want != got:
            findings.append(f"[CHAIN] {label}: claimed {want!r}, chain says {got!r}")

    # The observation echoes the token-level fields it required a log match on, so a
    # bundle cannot assert a payee/amount/nonce other than the logs actually matched.
    of = observed.fields or {}
    for key in ("authorizer", "payee", "token", "nonce"):
        want_s, got_s = str(claim.get(key, "")), str(of.get(key, ""))
        if got_s and want_s.lower() != got_s.lower():
            findings.append(f"[CHAIN] {key}: claimed {want_s}, chain matched {got_s}")
    if of.get("amount_atomic") is not None:
        try:
            if int(str(of["amount_atomic"])) != int(claim["amount_atomic"]):
                findings.append(
                    f"[CHAIN] amount_atomic: claimed {claim['amount_atomic']}, "
                    f"chain matched {of['amount_atomic']}"
                )
        except (TypeError, ValueError):
            findings.append(f"[CHAIN] amount_atomic is unreadable: {of['amount_atomic']!r}")

    return findings


def profile_notes(claim: dict[str, Any], profile: dict[str, Any] | None) -> list[str]:
    """Drift between the bundle's claim and the pinned profile: notes, not failures.

    The bundle is the subject under test; the profile is only a cross-reference.
    Drift means the configuration moved after the run — expected on a testnet, and
    it must be visible rather than silently reconciled.
    """
    if not profile:
        return []
    notes: list[str] = []
    pairs = (
        ("chain_id", claim.get("chain_id"), profile.get("chain_id")),
        ("token", claim.get("token"), profile.get("token_address")),
        ("payee", claim.get("payee"), profile.get("pay_to")),
    )
    for label, a, b in pairs:
        if b is None:
            continue
        if str(a).lower() != str(b).lower():
            notes.append(f"profile drift: {label} bundle {a} != profile {b}")
    return notes


def load_profile(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    try:
        import yaml

        doc = yaml.safe_load(path.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001 - a cross-reference must never fail the check
        return None
    return doc if isinstance(doc, dict) else None


# -------------------------------------------------------------------- the check


def _observe(
    claim: dict[str, Any],
    *,
    rpc_url: str,
    timeout: float,
    allow_depth_finality: bool,
    min_confirmations: int,
) -> tuple[SettlementObservation, RpcObservation]:
    obs = RpcObservation()
    observed = verify_settlement(
        rpc_url=rpc_url,
        expected_chain_id=int(claim["chain_id"]),
        token=claim["token"],
        authorizer=claim["authorizer"],
        payee=claim["payee"],
        amount_atomic=int(claim["amount_atomic"]),
        nonce=claim["nonce"],
        tx_hash=claim["tx_hash"],
        timeout=timeout,
        observation=obs,
        allow_depth_finality=allow_depth_finality,
        min_confirmations=min_confirmations,
    )
    return observed, obs


def recheck(
    *,
    bundle: Path,
    rpc_urls: list[str] | tuple[str, ...] = DEFAULT_RPCS,
    attempts: int = 3,
    timeout: float = 15.0,
    allow_depth_finality: bool = False,
    min_confirmations: int = 2,
    profile: Path | None = None,
) -> dict[str, Any]:
    """Re-establish a bundle's settlement claim from public RPC endpoints.

    Endpoints are tried in order, each up to ``attempts`` times. The first endpoint
    that *answers* decides the result; endpoints that cannot answer are recorded and
    skipped. Returns a report; it never raises on a network condition.
    """
    claim = read_claim(bundle)
    log: list[dict[str, Any]] = []
    decided: SettlementObservation | None = None
    decided_url = ""
    rpc_calls = 0

    for url in rpc_urls:
        for attempt in range(1, max(1, attempts) + 1):
            observed, obs = _observe(
                claim,
                rpc_url=url,
                timeout=timeout,
                allow_depth_finality=allow_depth_finality,
                min_confirmations=min_confirmations,
            )
            rpc_calls += obs.as_evidence()["call_count"]
            kind = "SETTLEMENT_ESTABLISHED" if observed.status == SETTLED else classify(observed)
            log.append(
                {
                    "rpc_url": url,
                    "attempt": attempt,
                    "outcome": kind,
                    "reason": observed.reason,
                    "rpc_calls": obs.as_evidence()["call_count"],
                }
            )
            if kind in ("SETTLEMENT_ESTABLISHED", ANSWERED, NOT_FINAL):
                decided, decided_url = observed, url
                break
        if decided is not None:
            break

    notes = profile_notes(claim, load_profile(profile) if profile else None)

    if decided is None:
        served = any(e["outcome"] == NOT_SERVED for e in log)
        result = "UNVERIFIED_NO_ENDPOINT_SERVED_THE_RECEIPT" if served else "UNVERIFIED_RPC_ERROR"
        findings: list[str] = []
        observed_evidence: dict[str, Any] = {}
    else:
        kind = "SETTLEMENT_ESTABLISHED" if decided.status == SETTLED else classify(decided)
        observed_evidence = decided.as_evidence()
        if kind == "SETTLEMENT_ESTABLISHED":
            findings = compare(claim, decided)
            result = "MISMATCH" if findings else "INDEPENDENTLY_CONFIRMED"
        elif kind == NOT_FINAL:
            findings = []
            result = "UNVERIFIED_NOT_FINAL_UNDER_THIS_RULE"
        else:
            findings = compare(claim, decided)
            result = "MISMATCH"

    return {
        "schema": SCHEMA,
        "result": result,
        "deciding_rpc": decided_url,
        "rpc_urls_tried": list(rpc_urls),
        "attempt_log": log,
        "rpc_calls_total": rpc_calls,
        "claim": claim,
        "observed": observed_evidence,
        "findings": findings,
        "profile_notes": notes,
        "terms": (
            "INDEPENDENTLY_CONFIRMED means a public RPC reproduced every field of the "
            "bundle's settlement claim under the stated finality rule. It does not mean "
            "irreversible, and it says nothing about the purchased intelligence. "
            "UNVERIFIED_* means this check could not learn — it is not evidence against "
            "the claim."
        ),
    }


def is_unverified(result: str) -> bool:
    return result.startswith("UNVERIFIED")


# ------------------------------------------------------------------- reporting


def _print(report: dict[str, Any]) -> None:
    claim, observed = report["claim"], report["observed"]
    print(f"bundle            : {claim['bundle']}")
    print(f"network           : {claim['network']} (chain id {claim['chain_id']})")
    print(f"tx                : {claim['tx_hash']}")
    print("")
    print("endpoint attempts (verbatim):")
    for e in report["attempt_log"]:
        print(f"  {e['rpc_url']} #{e['attempt']}: {e['outcome']} — {e['reason'] or 'ok'}")
    print("")
    if observed:
        print(f"deciding endpoint : {report['deciding_rpc']}")
        print("claimed by the bundle -> reproduced from the chain")
        print(f"  block           : {claim['block_number']} -> {observed.get('block_number')}")
        print(f"  block hash      : {claim['block_hash']} -> {observed.get('block_hash')}")
        print(
            f"  log indexes     : {claim['authorization_log_index']}/"
            f"{claim['transfer_log_index']} -> "
            f"{observed.get('authorization_log_index')}/{observed.get('transfer_log_index')}"
        )
        fields = observed.get("fields") or {}
        print(f"  amount (atomic) : {claim['amount_atomic']} -> {fields.get('amount_atomic')}")
        print(f"  authorizer      : {claim['authorizer']} -> {fields.get('authorizer')}")
        print(f"  payee           : {claim['payee']} -> {fields.get('payee')}")
        print(f"  token           : {claim['token']} -> {fields.get('token')}")
        print("")
        print(f"finality at capture  : {claim['finality_at_capture']}")
        # `confirmations` is top-level only in the depth rule; the finalized-head
        # rule records it under `fields`, matching the sealed bundle's own shape.
        confs = observed.get("confirmations")
        if confs is None:
            confs = fields.get("confirmations")
        print(f"finality at re-check : {observed.get('finality')} (confirmations {confs})")
        print(f"chain status         : {observed.get('status')} — {observed.get('reason')}")
    print(f"rpc calls issued     : {report['rpc_calls_total']} (read-only)")
    for note in report["profile_notes"]:
        print(f"note              : {note}")
    if report["findings"]:
        print("findings          :")
        for f in report["findings"]:
            print(f"  {f}")
    else:
        print("findings          : none")
    print("")
    print(f"result            : {report['result']}")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(
        prog="counterproof-verify-settlement-onchain",
        description=(
            "Independently re-check a sealed bundle's settlement claim against public "
            "JSON-RPC endpoints. Read-only: nothing is signed, sent or spent. "
            "Exit 0 = independently confirmed, 1 = an endpoint answered and disagrees, "
            "3 = could not learn (NOT evidence against the claim)."
        ),
    )
    ap.add_argument("bundle", help="path to a sealed evidence bundle directory")
    ap.add_argument(
        "--rpc",
        action="append",
        default=None,
        help="JSON-RPC endpoint; repeatable. Default: $COUNTERPROOF_RPC, else the "
        "two public Sepolia endpoints measured in docs/REPRODUCIBILITY.md",
    )
    ap.add_argument("--attempts", type=int, default=3, help="attempts per endpoint")
    ap.add_argument("--timeout", type=float, default=15.0, help="per-call timeout in seconds")
    ap.add_argument(
        "--profile",
        default="config/telegraph/sepolia.yaml",
        help="pinned profile to cross-reference (drift is a note, never a failure)",
    )
    ap.add_argument(
        "--depth-finality",
        action="store_true",
        help="accept inclusion depth instead of the finalized-head rule",
    )
    ap.add_argument("--min-confirmations", type=int, default=2)
    ap.add_argument("--json", action="store_true", help="print the machine-readable report")
    ap.add_argument("--out", default=None, help="also write the report to this path")
    args = ap.parse_args(argv)

    if args.rpc:
        urls: tuple[str, ...] = tuple(args.rpc)
    elif os.environ.get("COUNTERPROOF_RPC"):
        urls = (os.environ["COUNTERPROOF_RPC"],)
    else:
        urls = DEFAULT_RPCS

    try:
        report = recheck(
            bundle=Path(args.bundle),
            rpc_urls=urls,
            attempts=args.attempts,
            timeout=args.timeout,
            allow_depth_finality=args.depth_finality,
            min_confirmations=args.min_confirmations,
            profile=Path(args.profile) if args.profile else None,
        )
    except ClaimError as exc:
        print(f"cannot re-check this bundle: {exc}", file=sys.stderr)
        return EXIT_USAGE

    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
    else:
        _print(report)

    if args.out:
        Path(args.out).write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", "utf-8")
        print(f"report written    : {args.out}")

    if report["result"] == "INDEPENDENTLY_CONFIRMED":
        return EXIT_OK
    if is_unverified(report["result"]):
        print(
            f"{report['result']}: this check could not learn whether the claim holds. "
            "That is not evidence against it. Try --rpc <your own endpoint>.",
            file=sys.stderr,
        )
        return EXIT_UNVERIFIED
    return EXIT_MISMATCH


if __name__ == "__main__":  # pragma: no cover - thin CLI entry
    raise SystemExit(main())
