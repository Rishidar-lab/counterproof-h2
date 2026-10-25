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
    t.add_argument("--miner", default="901")
    t.add_argument(
        "--max-usdc",
        default="0",
        help="hard spend ceiling in USDC (default 0 => stops at PAYMENT_AUTHORIZATION_REQUIRED)",
    )
    t.add_argument("--prompt", default="Return the single word: ping.")
    t.add_argument("--out", default=None, help="evidence output root (default ./out)")
    t.add_argument("--json", action="store_true")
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
    "PAYMENT_AUTHORIZATION_REQUIRED": 0,  # the dry-run acceptance condition
    "AUTHORIZED_NO_SIGNER": 0,
    "REJECTED": 3,
    "PROTOCOL_ERROR": 4,
    "DISCOVERY_FAILED": 4,
}


def cmd_telegraph_probe(args: argparse.Namespace) -> int:
    from pathlib import Path as _Path

    from counterproof.procurement.telegraph.adapter import (
        TelegraphProcurement,
        default_spend_policy,
        write_evidence,
    )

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

    amount = gate.decision.amount_base_units if gate.decision else None
    if args.json:
        print(
            json.dumps(
                {
                    "gate_status": gate.status,
                    "http_status": gate.http_status,
                    "miner_id": gate.miner_id,
                    "resource_url": gate.resource_url,
                    "amount_base_units": amount,
                    "ceiling_base_units": gate.decision.ceiling_base_units
                    if gate.decision
                    else None,
                    "payment_made": False,
                    "signer_present": False,
                    "reasons": gate.reasons,
                    "evidence_dir": str(evidence_dir),
                },
                indent=2,
            )
        )
    else:
        print(f"gate status : {gate.status}")
        print(f"node        : {gate.node_url}")
        print(f"miner       : {gate.miner_id}")
        print(f"resource    : {gate.resource_url}")
        print(f"http        : {gate.http_status}")
        if gate.decision:
            print(f"amount      : {amount} base units  ceiling: {gate.decision.ceiling_base_units}")
        print("payment     : NONE (no wallet, no key, no signing, no USDC moved)")
        for r in gate.reasons:
            print(f"  - {r}")
        print(f"evidence    : {evidence_dir}  ({len(manifest)} files)")
    return TELEGRAPH_EXIT.get(gate.status, 2)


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
    parser.error(f"unknown command {args.cmd!r}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
