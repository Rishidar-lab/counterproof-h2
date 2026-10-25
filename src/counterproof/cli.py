"""Counterproof CLI (spec §19).

    counterproof run --repo . --base <sha> --head <sha> --policy policies/default-v1.yaml
    counterproof verify <bundle>
    counterproof inspect <bundle>

Exit codes for ``run``: 0 = MERGE, 10 = HOLD, 20 = REJECT, 2 = could not run.
Exit codes for ``verify``: 0 = valid, 1 = INVALID BUNDLE, 2 = could not read.

There is deliberately no ``--mock-telegraph`` option. Fixtures are test machinery
and are named as such: ``--candidate-fixture``.
"""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

from counterproof import PHASE, __version__
from counterproof.evidence.bundle import safe_extract
from counterproof.pipeline import run_gate
from counterproof.sandbox.runner import SandboxUnavailable
from counterproof.verify.bundle import verify_bundle

EXIT_BY_VERDICT = {"MERGE": 0, "HOLD": 10, "REJECT": 20}


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="counterproof",
        description="A merge gate that buys adversarial tests, not opinions.",
    )
    p.add_argument(
        "--version", action="version", version=f"counterproof {__version__} (phase {PHASE})"
    )
    sub = p.add_subparsers(dest="cmd", required=True)

    r = sub.add_parser("run", help="run the gate over base..head and emit an evidence bundle")
    r.add_argument("--repo", required=True, help="path to the target git repository")
    r.add_argument("--base", required=True, help="base revision")
    r.add_argument("--head", required=True, help="head revision")
    r.add_argument("--policy", required=True, help="path to a policy YAML")
    r.add_argument(
        "--candidate-fixture",
        action="append",
        default=[],
        metavar="PATH",
        help="TEST MACHINERY ONLY: a mock candidate fixture. Yields a LOCAL_TEST bundle; "
        "never evidence of live procurement.",
    )
    r.add_argument("--sandbox", default="auto", choices=["auto", "docker", "bubblewrap"])
    r.add_argument("--out", default=None, help="output root (default ./out)")
    r.add_argument("--json", action="store_true", help="emit machine-readable summary")

    v = sub.add_parser("verify", help="independently verify an evidence bundle offline")
    v.add_argument("bundle")
    v.add_argument(
        "--repo", default=None, help="optional: also recompute the patch hash from this repo"
    )
    v.add_argument("--json", action="store_true")

    i = sub.add_parser("inspect", help="list or pretty-print a bundle's artifacts")
    i.add_argument("bundle")
    i.add_argument(
        "--artifact", default=None, help="relative path inside the bundle to pretty-print"
    )

    t = sub.add_parser(
        "telegraph-probe",
        help="LIVE DRY RUN: reach the real x402 402 and STOP at the spend ceiling. "
        "No wallet, no key, no signing, no payment.",
    )
    t.add_argument("--node", default="https://devnode.telegraphprotocol.com")
    t.add_argument(
        "--mode",
        default="direct",
        choices=["direct", "engine"],
        help="DIRECT: explicit miner + exact route. ENGINE: Telegraph LLM-routed /engine/v1/ask.",
    )
    t.add_argument("--miner", default="901", help="direct mode only")
    t.add_argument("--intent", default="CODE_PATCH_VERIFY", help="engine mode falsification intent")
    t.add_argument(
        "--query", default="Find a counterexample for this patch.", help="engine mode query"
    )
    t.add_argument(
        "--max-usdc",
        default="0",
        help="hard spend ceiling in USDC (default 0 => stops at PAYMENT_AUTHORIZATION_REQUIRED)",
    )
    t.add_argument("--prompt", default="Return the single word: ping.")
    t.add_argument("--out", default=None, help="evidence output root (default ./out)")
    t.add_argument(
        "--signer-env",
        default=None,
        metavar="VAR",
        help="env var holding the payer private key (never a CLI arg). Enables EIP-3009 signing "
        "when the ceiling authorizes a payment.",
    )
    t.add_argument(
        "--ephemeral-signer",
        action="store_true",
        help="generate an unfunded throwaway Base Sepolia key in-memory (never persisted) to "
        "exercise the full signer path without a real wallet.",
    )
    t.add_argument(
        "--allow-broadcast",
        action="store_true",
        help="REFUSED in this phase: broadcast is not implemented; signing stops before any send.",
    )
    t.add_argument("--json", action="store_true")

    ve = sub.add_parser(
        "verify-evidence",
        help="verify an evidence DAG (EVIDENCE_DAG.json): structure, run-root, and "
        "per-node content digests against artifacts in the same directory.",
    )
    ve.add_argument("graph", help="path to EVIDENCE_DAG.json")
    ve.add_argument("--json", action="store_true")
    return p


def cmd_run(args: argparse.Namespace) -> int:
    try:
        result = run_gate(
            args.repo,
            args.base,
            args.head,
            args.policy,
            candidate_fixtures=list(args.candidate_fixture),
            sandbox_pref=args.sandbox,
            out_root=args.out,
        )
    except SandboxUnavailable as exc:
        print(f"counterproof: FAILING CLOSED — {exc}", file=sys.stderr)
        return 2

    verdict = result.verdict["verdict"]
    if args.json:
        print(
            json.dumps(
                {
                    "run_id": result.run_id,
                    "verdict": verdict,
                    "bundle": str(result.bundle_path),
                    "backend": result.backend_name,
                    "tier": result.risk["tier"],
                    "patch_hash": result.manifest["patch_hash"],
                    "classifications": [r["classification"] for r in result.reproductions],
                },
                indent=2,
            )
        )
    else:
        print(f"run_id    : {result.run_id}")
        print(f"sandbox   : {result.backend_name}")
        print(f"patch     : {result.manifest['patch_hash']}")
        print(f"risk tier : {result.risk['tier']} (gate_modified={result.risk['gate_modified']})")
        print(
            "local     : "
            + ", ".join(f"{c['tool']}={c['status']}" for c in result.local_checks["checks"])
        )
        for repro in result.reproductions:
            print(f"candidate : {repro['candidate_id']} -> {repro['classification']}")
        print(f"VERDICT   : {verdict}")
        print(f"bundle    : {result.bundle_path}")
        print()
        print(result.verdict["statement"])
    return EXIT_BY_VERDICT.get(verdict, 2)


def cmd_verify(args: argparse.Namespace) -> int:
    report = verify_bundle(args.bundle, repo=args.repo)
    if args.json:
        print(
            json.dumps(
                {
                    "classification": report.classification,
                    "ok": report.ok,
                    "run_id": report.run_id,
                    "claimed_verdict": report.claimed_verdict,
                    "recomputed_verdict": report.recomputed_verdict,
                    "checked": report.checked,
                    "findings": [
                        {"level": f.level, "code": f.code, "detail": f.detail}
                        for f in report.findings
                    ],
                },
                indent=2,
            )
        )
    else:
        print(f"classification    : {report.classification}")
        print(f"run_id            : {report.run_id}")
        print(f"claimed verdict   : {report.claimed_verdict}")
        print(f"recomputed verdict: {report.recomputed_verdict}")
        if report.checked:
            print(
                "checked           : "
                + ", ".join(f"{k}={v}" for k, v in sorted(report.checked.items()))
            )
        if report.findings:
            print("findings:")
            for f in report.findings:
                print(f"  [{f.level}] {f.code}: {f.detail}")
        else:
            print("findings          : none")
    return 0 if report.ok else 1


def cmd_inspect(args: argparse.Namespace) -> int:
    with tempfile.TemporaryDirectory(prefix="cp_inspect_") as tmp:
        root = Path(tmp) / "bundle"
        try:
            safe_extract(args.bundle, root)
        except Exception as exc:
            print(f"counterproof: cannot read bundle: {exc}", file=sys.stderr)
            return 2

        if args.artifact:
            p = root / args.artifact
            if not p.is_file():
                print(f"counterproof: no such artifact: {args.artifact}", file=sys.stderr)
                return 2
            raw = p.read_bytes()
            try:
                print(json.dumps(json.loads(raw.decode("utf-8")), indent=2, sort_keys=True))
            except Exception:
                sys.stdout.buffer.write(raw)
            return 0

        index = json.loads((root / "EVIDENCE_INDEX.json").read_text(encoding="utf-8"))
        verdict = json.loads((root / "VERDICT.json").read_text(encoding="utf-8"))
        print(f"run_id       : {index['run_id']}")
        print(f"verdict      : {verdict['verdict']} (claimed; use `verify` to recompute)")
        print(f"bundle_class : {verdict['bundle_class']}")
        print(
            f"artifacts    : {index['counts']['total']} "
            f"({index['counts']['trusted']} trusted / {index['counts']['untrusted']} untrusted)"
        )
        print()
        print(f"{'TRUST':<10} {'STAGE':<13} {'PATH'}")
        for e in index["entries"]:
            print(f"{e['trust']:<10} {e['stage']:<13} {e['path']}")
    return 0


TELEGRAPH_EXIT = {
    "PAYMENT_AUTHORIZATION_REQUIRED": 0,  # the Phase-2 dry-run acceptance condition
    "AUTHORIZED_NO_SIGNER": 0,
    "SIGNED_PAYMENT_READY_BUT_BROADCAST_DISABLED": 0,  # the Phase-2.5 acceptance condition
    "REJECTED": 3,
    "PROTOCOL_ERROR": 4,
    "DISCOVERY_FAILED": 4,
}


def cmd_telegraph_probe(args: argparse.Namespace) -> int:
    import json as _json
    from pathlib import Path as _Path

    from counterproof.procurement.telegraph.adapter import (
        STATUS_AUTHORIZED_NO_SIGNER,
        TelegraphProcurement,
        _git_commit,
        default_engine_spend_policy,
        default_spend_policy,
        write_evidence,
    )

    if args.allow_broadcast:
        print(
            "counterproof: REFUSING -- broadcast is not implemented in this phase; "
            "no payment can be sent. Re-run without --allow-broadcast.",
            file=sys.stderr,
        )
        return 5

    if args.mode == "engine":
        policy = default_engine_spend_policy(node_url=args.node, max_total_usdc=args.max_usdc)
        adapter = TelegraphProcurement(
            node_url=args.node, miner_id="ENGINE", spend_policy=policy, prompt=args.prompt
        )
        gate = adapter.run_engine_until_gate(query=args.query, intent=args.intent)
    else:
        policy = default_spend_policy(
            node_url=args.node, miner_id=args.miner, max_total_usdc=args.max_usdc
        )
        adapter = TelegraphProcurement(
            node_url=args.node, miner_id=args.miner, spend_policy=policy, prompt=args.prompt
        )
        gate = adapter.run_until_gate()

    out_root = _Path(args.out) if args.out else _Path.cwd() / "out"
    evidence_dir = out_root / f"telegraph-dryrun-{adapter.run_id}"
    manifest = write_evidence(evidence_dir, gate, policy)

    final_status = gate.status
    signer_address: str | None = None

    # If the ceiling authorized a payment, exercise the full SIGNER path but STOP
    # before broadcast. eth-account is imported lazily so the core never needs it.
    if gate.status == STATUS_AUTHORIZED_NO_SIGNER and (args.ephemeral_signer or args.signer_env):
        from counterproof.procurement.telegraph.payer.exact_evm import (
            ExactEvmPayer,
            KeyProvider,
            PayerError,
        )
        from counterproof.procurement.telegraph.payment_machine import PaymentMachine

        machine = PaymentMachine.load_or_init(adapter.run_id, evidence_dir / "payment_state.json")
        if machine.requires_human_review():
            print(
                "counterproof: a payment was already attempted; human review required.",
                file=sys.stderr,
            )
            return 6
        kp = (
            KeyProvider.ephemeral_throwaway()
            if args.ephemeral_signer
            else KeyProvider(env_var=args.signer_env)
        )
        payer = ExactEvmPayer(kp, allow_broadcast=False)
        assert gate.challenge is not None and gate.decision is not None  # implied by AUTHORIZED
        try:
            prepared = payer.prepare(
                challenge=gate.challenge,
                decision=gate.decision,
                request_bytes=gate.request_bytes or b"",
                run_id=adapter.run_id,
                git_commit=_git_commit(),
            )
        except PayerError as exc:
            print(f"counterproof: payer refused -- {exc}", file=sys.stderr)
            machine.record_authorization_required()
            return 3
        machine.record_signed_broadcast_disabled()
        (evidence_dir / "SIGNED_PAYMENT.safe.json").write_text(
            _json.dumps(prepared.safe_metadata, indent=2, sort_keys=True), encoding="utf-8"
        )
        final_status = prepared.status
        signer_address = prepared.signer_address

    amount = gate.decision.amount_base_units if gate.decision else None
    if args.json:
        print(
            json.dumps(
                {
                    "final_status": final_status,
                    "gate_status": gate.status,
                    "http_status": gate.http_status,
                    "miner_id": gate.miner_id,
                    "resource_url": gate.resource_url,
                    "amount_base_units": amount,
                    "ceiling_base_units": gate.decision.ceiling_base_units
                    if gate.decision
                    else None,
                    "signer_address": signer_address,
                    "payment_made": False,
                    "broadcast": False,
                    "reasons": gate.reasons,
                    "evidence_dir": str(evidence_dir),
                },
                indent=2,
            )
        )
    else:
        print(f"final status: {final_status}")
        print(f"gate status : {gate.status}")
        print(f"node        : {gate.node_url}")
        print(f"miner       : {gate.miner_id}")
        print(f"resource    : {gate.resource_url}")
        print(f"http        : {gate.http_status}")
        if gate.decision:
            print(f"amount      : {amount} base units  ceiling: {gate.decision.ceiling_base_units}")
        if signer_address:
            print(f"signer      : {signer_address}  (throwaway/unfunded; key never persisted)")
        print("payment     : NONE (no broadcast, no USDC moved)")
        for r in gate.reasons:
            print(f"  - {r}")
        print(f"evidence    : {evidence_dir}  ({len(manifest)} files)")
    return TELEGRAPH_EXIT.get(final_status, 2)


def cmd_verify_evidence(args: argparse.Namespace) -> int:
    from pathlib import Path as _Path

    from counterproof.evidence.dag import verify_graph

    gp = _Path(args.graph)
    try:
        graph = json.loads(gp.read_text(encoding="utf-8"))
    except Exception as exc:
        print(f"counterproof: cannot read evidence graph: {exc}", file=sys.stderr)
        return 2

    base = gp.parent

    def resolver(node_id: str) -> bytes | None:
        # resolve a node's bound content if an artifact file of that name exists
        for cand in (base / node_id, base / f"{node_id}.json", base / "nodes" / node_id):
            if cand.is_file():
                return cand.read_bytes()
        return None

    findings = verify_graph(graph, resolver=resolver)
    if args.json:
        print(
            json.dumps(
                {
                    "ok": not findings,
                    "run_id": graph.get("run_id"),
                    "run_root_digest": graph.get("run_root_digest"),
                    "findings": findings,
                },
                indent=2,
            )
        )
    else:
        print(f"run_id    : {graph.get('run_id')}")
        print(f"run_root  : {graph.get('run_root_digest')}")
        print(f"nodes     : {len(graph.get('nodes', []))}")
        if findings:
            print("findings  :")
            for f in findings:
                print(f"  [TAMPER] {f}")
        else:
            print("findings  : none (evidence graph intact)")
    return 0 if not findings else 1


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    if args.cmd == "run":
        return cmd_run(args)
    if args.cmd == "verify":
        return cmd_verify(args)
    if args.cmd == "inspect":
        return cmd_inspect(args)
    if args.cmd == "telegraph-probe":
        return cmd_telegraph_probe(args)
    if args.cmd == "verify-evidence":
        return cmd_verify_evidence(args)
    parser.error(f"unknown command {args.cmd!r}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
