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

from counterproof import PHASE, SEASON, __version__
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
        "--version",
        action="version",
        version=f"counterproof {__version__} ({SEASON}; v1 spine phase {PHASE})",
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
        "--profile",
        default="config/telegraph/sepolia.yaml",
        help="pin expected network/asset/payee from this profile instead of the "
        "historical OBSERVED snapshot (same profile the purchase path uses)",
    )
    t.add_argument(
        "--mode",
        default="direct",
        choices=["direct", "engine"],
        help="DIRECT: explicit miner + exact route. ENGINE: Telegraph LLM-routed /engine/v1/ask.",
    )
    t.add_argument("--miner", default="901", help="direct mode only")
    t.add_argument(
        "--intent",
        default=None,
        help="ENGINE: the falsification intent (default CODE_PATCH_VERIFY). "
        "DIRECT: overrides the provider intent argument from the profile route "
        "(default: the route's own argument, else SECURITY_REVIEW)",
    )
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

    # ---- H2 procurement surface -------------------------------------------
    d = sub.add_parser(
        "doctor",
        help="check runtime, profile, ledger, signer, sandbox and Telegraph reachability. "
        "Spends nothing.",
    )
    d.add_argument("--profile", default="config/telegraph/sepolia.yaml")
    d.add_argument("--ledger", default=None)
    d.add_argument("--repo", default=None, help="optional target repo to check for a registry")
    d.add_argument("--offline", action="store_true", help="skip the live discovery probe")
    d.add_argument("--json", action="store_true")

    pr = sub.add_parser(
        "procure",
        help="run ONE full Counterproof job: buy candidate intelligence, then independently "
        "reproduce it locally. Dry run by default.",
    )
    pr.add_argument("--repo", required=True)
    pr.add_argument("--base", required=True)
    pr.add_argument("--head", required=True)
    pr.add_argument(
        "--claim",
        required=True,
        help="the software claim / bug report / security hypothesis under test",
    )
    pr.add_argument("--profile", default="config/telegraph/sepolia.yaml")
    pr.add_argument("--out-root", default="evidence/jobs")
    pr.add_argument("--live", action="store_true", help="release a real (testnet) payment")
    pr.add_argument("--provider", default=None, help="pin a provider id (else profile priority)")
    pr.add_argument("--intent", default=None, help="override the profile's intent preference")
    pr.add_argument("--max-usdc", default=None, help="per-call ceiling override, e.g. 0.01")
    pr.add_argument("--epoch", default=None, help="acquisition epoch (default epoch-1)")
    pr.add_argument("--signer-env", default=None, help="env var holding the payer key")
    pr.add_argument("--signer-file", default=None, help="file holding the payer key (outside git)")
    pr.add_argument("--ephemeral-signer", action="store_true", help="throwaway in-memory key")
    pr.add_argument("--sandbox", default="auto", choices=["auto", "docker", "bubblewrap"])
    pr.add_argument("--ledger", default=None, help="ledger sqlite path")
    pr.add_argument("--replay", default=None, help="offline session fixture (no network)")
    pr.add_argument("--h2", action="store_true", help="also write the H2_RUN.md judge narrative")
    pr.add_argument("--json", action="store_true")

    vj = sub.add_parser(
        "verify-job",
        help="offline: recompute every artifact hash and re-derive the verdict from evidence.",
    )
    vj.add_argument("dir")
    vj.add_argument("--json", action="store_true")

    pv = sub.add_parser(
        "provenance",
        help="read-only: model provider identifier namespaces and the intent provenance "
        "layers of a sealed bundle. Writes nothing unless --out is given.",
    )
    pv.add_argument("dir")
    pv.add_argument("--signal", default=None, help="raw /engine/v1/signal/<hash> body")
    pv.add_argument("--out", default=None, help="write the document to this path")
    pv.add_argument("--check", action="store_true", help="also re-verify the sealed bundle hashes")
    pv.add_argument("--json", action="store_true")

    rv = sub.add_parser(
        "review",
        help="read-only: build the static judge page from the sealed qualifying bundle and "
        "its provenance overlay. Writes only into --out.",
    )
    rv.add_argument("--bundle", default="evidence/coordination/coord-cf847643ea71044b")
    rv.add_argument(
        "--provenance",
        default=None,
        help="provenance overlay dir (default: <bundle>-provenance when it exists)",
    )
    rv.add_argument("--profile", default="config/telegraph/sepolia.yaml")
    rv.add_argument("--coordination-root", default="evidence/coordination")
    rv.add_argument("--demo-root", default="evidence/demo")
    rv.add_argument("--out", default="docs/hackathon/site")
    rv.add_argument("--generated-at", default=None)
    rv.add_argument("--json", action="store_true")

    lg = sub.add_parser("ledger", help="show the durable payment ledger (no wallet needed)")
    lg.add_argument("--ledger", default="evidence/ledger/payments.sqlite3")
    lg.add_argument("--json", action="store_true")

    co = sub.add_parser(
        "coordinate",
        help="run the autonomous coordination experiment (fund -> negotiate -> pay -> observe "
        "-> verify -> reconcile). Dry by default.",
    )
    co.add_argument("--repo", default=None, help="required unless --reconcile is used")
    co.add_argument("--base", default=None)
    co.add_argument("--head", default=None)
    co.add_argument("--claim", default=None)
    co.add_argument("--profile", default="config/telegraph/sepolia.yaml")
    co.add_argument("--out-root", default="evidence/coordination")
    co.add_argument(
        "--purpose",
        default="DRY_RUN",
        choices=["DRY_RUN", "VALIDATION", "QUALIFYING"],
        help="QUALIFYING is the event-window purchase; VALIDATION is a real pre-event one",
    )
    co.add_argument("--live", action="store_true", help="release a real testnet payment")
    co.add_argument("--no-fund", action="store_true", help="skip the funding ladder")
    co.add_argument("--no-faucets", action="store_true", help="do not probe faucet APIs")
    co.add_argument("--provider", default=None)
    co.add_argument("--intent", default=None)
    co.add_argument("--epoch", default=None)
    co.add_argument("--signer-file", default=None)
    co.add_argument("--signer-env", default=None)
    co.add_argument("--sponsor-file", default=None)
    co.add_argument("--sponsor-env", default=None)
    co.add_argument("--sandbox", default="auto", choices=["auto", "docker", "bubblewrap"])
    co.add_argument("--ledger", default=None)
    co.add_argument("--json", action="store_true")
    co.add_argument(
        "--reconcile",
        metavar="DIR",
        default=None,
        help="offline: recompute a previous coordination bundle's reconciliation",
    )
    co.add_argument("--report", action="store_true", help="print the generated REPORT.md")
    co.add_argument(
        "--reobserve",
        metavar="DIR",
        default=None,
        help="offline: re-observe a sealed bundle's payment later (writes a late revision)",
    )

    dm = sub.add_parser(
        "demo",
        help="offline end-to-end demo over a frozen session: spends nothing, needs no network.",
    )
    dm.add_argument("--out-root", default="evidence/demo")
    dm.add_argument("--repo", default=None, help="demo repository path (built if absent)")
    dm.add_argument("--keep-repo", action="store_true")
    dm.add_argument("--json", action="store_true")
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


def _inspect_root(root: Path, artifact: str | None) -> int:
    if artifact:
        p = root / artifact
        if not p.is_file():
            print(f"counterproof: no such artifact: {artifact}", file=sys.stderr)
            return 2
        raw = p.read_bytes()
        try:
            print(json.dumps(json.loads(raw.decode("utf-8")), indent=2, sort_keys=True))
        except Exception:
            sys.stdout.buffer.write(raw)
        return 0

    if (root / "EVIDENCE_INDEX.json").is_file():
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

    # A sealed job bundle (H2 procurement/coordination): list what it holds,
    # straight from the writer's own `hashes.sha256`, so a reviewer can pick a
    # path and re-read it with `--artifact`.
    manifest_path = root / "manifest.json"
    listing_path = root / "hashes.sha256"
    if manifest_path.is_file() and listing_path.is_file():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        verdict_path = root / "verdict.json"
        verdict = (
            json.loads(verdict_path.read_text(encoding="utf-8")).get("verdict")
            if verdict_path.is_file()
            else None
        )
        print(f"job          : {manifest.get('job_id')}")
        print(f"schema       : {manifest.get('schema')}")
        print(f"artifacts    : {manifest.get('artifact_count')} (claimed; `verify-job` recomputes)")
        print(f"verdict      : {verdict} (claimed; `verify-job` recomputes)")
        print(f"manifest     : {manifest.get('manifest_sha256')}")
        print()
        print(f"{'BYTES':>9}  {'SHA256':<12}  PATH")
        for line in listing_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            digest, _, rel = line.partition("  ")
            p = root / rel
            size = p.stat().st_size if p.is_file() else "-"
            print(f"{size!s:>9}  {digest[:12]:<12}  {rel}")
        print()
        print(f"read one     : counterproof inspect {root} --artifact <path>")
        return 0

    print(f"counterproof: {root} is neither a run bundle nor a sealed job bundle")
    return 2


def cmd_inspect(args: argparse.Namespace) -> int:
    # A sealed job bundle is a directory on disk; a `run` bundle is a tar archive.
    if Path(args.bundle).is_dir():
        return _inspect_root(Path(args.bundle), args.artifact)
    with tempfile.TemporaryDirectory(prefix="cp_inspect_") as tmp:
        root = Path(tmp) / "bundle"
        try:
            safe_extract(args.bundle, root)
        except Exception as exc:
            print(f"counterproof: cannot read bundle: {exc}", file=sys.stderr)
            return 2
        return _inspect_root(root, args.artifact)


TELEGRAPH_EXIT = {
    "PAYMENT_AUTHORIZATION_REQUIRED": 0,  # the Phase-2 dry-run acceptance condition
    "AUTHORIZED_NO_SIGNER": 0,
    "SIGNED_PAYMENT_READY_BUT_BROADCAST_DISABLED": 0,  # the Phase-2.5 acceptance condition
    "REJECTED": 3,
    "PROTOCOL_ERROR": 4,
    "DISCOVERY_FAILED": 4,
}


def cmd_telegraph_probe(args: argparse.Namespace) -> int:
    import dataclasses as _dataclasses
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

    # The OBSERVED pins in adapter.py are a historical Base-Sepolia snapshot
    # (eip155:84532). The devnode has since moved to Ethereum Sepolia, so a probe
    # built from OBSERVED fails closed with "no accept for expected network". Pin
    # the live values from the same profile the purchase path uses. OBSERVED is
    # left intact: it is a dated observation record and three unit tests assert
    # against it.
    profile = None
    route = None
    if args.profile:
        from counterproof.procurement.telegraph.config import ProfileError, load_profile

        try:
            profile = load_profile(args.profile)
        except ProfileError as exc:
            print(
                f"counterproof: profile unusable ({exc}); falling back to OBSERVED pins",
                file=sys.stderr,
            )

    if args.mode == "engine":
        policy = default_engine_spend_policy(node_url=args.node, max_total_usdc=args.max_usdc)
    else:
        policy = default_spend_policy(
            node_url=args.node, miner_id=args.miner, max_total_usdc=args.max_usdc
        )
    if profile is not None:
        policy = _dataclasses.replace(
            policy,
            expected_network=profile.network,
            expected_asset=profile.token_address,
            expected_pay_to=profile.pay_to,
        )
        # The "/chat" suffix default_spend_policy appends is stale in the same way:
        # this devnode serves each provider's native endpoint, which the profile
        # records in route_mappings (provider 5530 -> /v1/intent).
        if args.mode != "engine":
            route = profile.mapper_for(args.miner)
            if route is not None:
                policy = _dataclasses.replace(
                    policy,
                    intended_resource_url=(
                        f"{args.node.rstrip('/')}/miner-dispatcher/v1/{args.miner}{route.endpoint}"
                    ),
                )

    if args.mode == "engine":
        adapter = TelegraphProcurement(
            node_url=args.node, miner_id="ENGINE", spend_policy=policy, prompt=args.prompt
        )
        gate = adapter.run_engine_until_gate(
            query=args.query, intent=args.intent or "CODE_PATCH_VERIFY"
        )
    else:
        adapter = TelegraphProcurement(
            node_url=args.node,
            miner_id=args.miner,
            spend_policy=policy,
            prompt=args.prompt,
            # Send the provider's own contract, not the miner-901 chat shape, when
            # the profile documents a route for this miner. The intent argument is
            # part of the native payload for a direct route, so --intent must land
            # there rather than being silently ignored.
            native_mapper=(route.mapper if route is not None else None),
            intent_argument=(args.intent or (route.intent_argument if route is not None else None)),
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
                expected_chain_id=profile.chain_id if profile is not None else None,
                expected_asset=profile.token_address if profile is not None else None,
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
    from counterproof.evidence.dag import verify_graph

    gp = Path(args.graph)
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


PROCURE_EXIT = {"CONFIRMED": 0, "INCONCLUSIVE": 10, "REJECTED": 20, "ERROR": 30}


def cmd_doctor(args: argparse.Namespace) -> int:
    from counterproof.doctor import doctor_json, render, run_doctor

    report = run_doctor(
        profile_path=args.profile,
        ledger_path=args.ledger,
        target_repo=args.repo,
        do_network=not args.offline,
    )
    print(doctor_json(report) if args.json else render(report))
    return 0 if not report.failed else 2


def cmd_procure(args: argparse.Namespace) -> int:
    from counterproof.procure import ProcureError, ProcureOptions, procure

    opts = ProcureOptions(
        repo=args.repo,
        base=args.base,
        head=args.head,
        claim=args.claim,
        profile_path=args.profile,
        out_root=args.out_root,
        live=bool(args.live),
        provider_pin=args.provider,
        intent=args.intent,
        max_usdc=args.max_usdc,
        epoch=args.epoch,
        signer_env=args.signer_env,
        signer_file=args.signer_file,
        sandbox=args.sandbox,
        h2_label=bool(args.h2),
        ledger_path=args.ledger,
        ephemeral_signer=bool(args.ephemeral_signer),
    )
    http = None
    if args.replay:
        from counterproof.procurement.telegraph.offline import OfflineSession, ReplayHttpClient

        http = ReplayHttpClient(OfflineSession.load(args.replay))
    try:
        result = procure(opts, http=http)
    except ProcureError as exc:
        print(f"counterproof: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(result.summary(), indent=2, sort_keys=True))
    else:
        print(f"job       : {result.job_id}")
        print(f"state     : {result.state}")
        print(f"purchase  : {result.purchase_id}")
        print(f"verdict   : {result.verdict} (about the purchased intelligence)")
        print(f"patch     : {result.patch_effect}")
        for n in result.notes:
            print(f"  note: {n}")
        print(f"evidence  : {result.job_dir}")
        if result.manifest:
            print(f"manifest  : sha256:{result.manifest.get('manifest_sha256')}")
        print()
        print(f"next: counterproof verify-job {result.job_dir}")
    return PROCURE_EXIT.get(result.verdict or "ERROR", 2)


def cmd_verify_job(args: argparse.Namespace) -> int:
    from counterproof.evidence.jobbundle import verify_job_bundle

    rep = verify_job_bundle(args.dir)
    if args.json:
        print(json.dumps(rep.as_dict(), indent=2, sort_keys=True))
    else:
        print(f"job                : {rep.job_id}")
        print(f"artifacts checked  : {rep.checked}")
        print(f"stored verdict     : {rep.stored_verdict}")
        print(f"recomputed verdict : {rep.recomputed_verdict}")
        if rep.findings:
            print("findings           :")
            for f in rep.findings:
                print(f"  [TAMPER] {f}")
        else:
            print("findings           : none (every hash and the verdict recompute)")
        if rep.unlisted:
            print("unlisted files     :")
            for f in rep.unlisted:
                print(f"  [NOTE  ] {f} (written after the manifest; cannot change the verdict)")
    return 0 if rep.ok else 1


def cmd_provenance(args: argparse.Namespace) -> int:
    from counterproof.coordination import provenance as P
    from counterproof.identity.run import utc_now_iso

    try:
        doc = P.build_provenance(args.dir, signal_path=args.signal).as_dict()
    except P.ProvenanceError as exc:
        print(f"provenance: {exc}")
        return 2
    doc["generated_at"] = utc_now_iso()

    drift: list[str] = []
    if args.check:
        drift = P.check_sealed(args.dir)
    doc["sealed_bundle"] = {"checked": bool(args.check), "findings": drift}

    text = json.dumps(doc, indent=2, sort_keys=True) + "\n"
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    if args.json or args.out:
        print(text, end="")
    else:
        identity = doc["provider_identity"]
        layers = doc["intent_provenance"]
        print(f"provider        : {identity['name']}")
        print(f"routing id      : {identity['routing_id']}")
        print(f"registration id : {identity['registration_id']}")
        print(f"requested       : {layers['requested_intent']}")
        print(f"execution       : {layers['provider_execution_intent']}")
        print(f"routing         : {layers['telegraph_routing_intent']}")
        print(f"receipt         : {layers['receipt_intent']}")
        print(f"warnings        : {', '.join(w['code'] for w in doc['warnings']) or 'none'}")
        print(f"payment         : {doc['effects']['payment_status']['value']} (unchanged)")
        print(f"verdict         : {doc['effects']['verification_verdict']['value']} (unchanged)")
        if args.check:
            print(f"sealed drift    : {', '.join(drift) or 'none'}")
    return 1 if drift else 0


def cmd_review(args: argparse.Namespace) -> int:
    """Build the static, read-only judge page. Reads evidence; writes only into --out."""
    import glob as _glob

    from counterproof.identity.run import utc_now_iso
    from counterproof.reviewer.model import build_model
    from counterproof.reviewer.render import render_site

    bundle = Path(args.bundle)
    if not bundle.is_dir():
        print(f"review: no sealed bundle at {bundle}")
        return 2

    prov = Path(args.provenance) if args.provenance else Path(f"{bundle}-provenance")
    demos = tuple(sorted(_glob.glob(str(Path(args.demo_root) / "*" / "*-job-*"))))
    model = build_model(
        bundle,
        provenance_dir=prov if prov.is_dir() else None,
        profile_path=args.profile,
        coordination_root=args.coordination_root,
        demo_dirs=demos,
        generated_at=args.generated_at or utc_now_iso(),
    )
    summary = render_site(model, args.out)

    if args.json:
        print(json.dumps(summary, indent=2, sort_keys=True))
    else:
        print(f"bundle : {bundle}")
        print(f"gate   : {summary['gate']}  (rule {summary['rule']})")
        print(f"written: {summary['out_dir']} -> {', '.join(summary['files'])}")
        print(f"open   : {Path(summary['out_dir']) / 'index.html'}")
    return 0


COORDINATION_EXIT = {
    "AUTONOMOUS_SUCCESS": 0,
    "AUTONOMOUS_SUCCESS_WITH_RECOVERY": 0,
    "PARTIAL_AUTONOMY": 10,
    "INCONCLUSIVE": 10,
    "COORDINATION_FAILED": 20,
    "HUMAN_INTERVENTION_REQUIRED": 30,
}


def cmd_coordinate(args: argparse.Namespace) -> int:
    from counterproof.coordination.reconciliation import reconcile_directory

    if args.reobserve:
        from counterproof.coordination.reconciliation import reobserve
        from counterproof.procurement.telegraph.config import load_profile

        profile = load_profile(args.profile)
        out = reobserve(args.reobserve, profile=profile)
        print(
            json.dumps(out, indent=2, sort_keys=True)
            if args.json
            else (
                f"verdict : {out['verdict']}\nreason  : {out['reason']}\n"
                f"tx      : {out.get('tx_hash')}\n"
                f"written : {Path(args.reobserve) / 'RECONCILIATION.late.json'}"
            )
        )
        return 0 if out["verdict"] == "CONFIRMED_UNDER_POLICY" else 1

    if args.reconcile:
        rec = reconcile_directory(args.reconcile)
        print(
            json.dumps(rec.as_evidence(), indent=2, sort_keys=True)
            if args.json
            else (
                f"result    : {rec.coordination_result}\n"
                f"reason    : {rec.reason}\n"
                f"payment   : {rec.payment_status}\n"
                f"mismatches: {rec.mismatches or 'none'}\n"
                f"findings  : {rec.findings or 'none'}"
            )
        )
        return (
            0
            if rec.coordination_result in ("AUTONOMOUS_SUCCESS", "AUTONOMOUS_SUCCESS_WITH_RECOVERY")
            else 1
        )

    from counterproof.coordination.orchestrator import CoordinationOptions, run_coordination

    opts = CoordinationOptions(
        repo=args.repo,
        base=args.base,
        head=args.head,
        claim=args.claim,
        profile_path=args.profile,
        out_root=args.out_root,
        purpose=args.purpose,
        live=bool(args.live),
        fund=not args.no_fund,
        provider_pin=args.provider,
        intent=args.intent,
        epoch=args.epoch,
        signer_file=args.signer_file,
        signer_env=args.signer_env,
        sponsor_file=args.sponsor_file,
        sponsor_env=args.sponsor_env,
        sandbox=args.sandbox,
        ledger_path=args.ledger,
        probe_faucets=not args.no_faucets,
    )
    result = run_coordination(opts)
    if args.json:
        print(json.dumps(result.summary(), indent=2, sort_keys=True))
    else:
        s = result.summary()
        print(
            f"coordination : {s['coordination_id']}  purpose={s['purpose'] if 'purpose' in s else opts.purpose}"
        )
        print(f"state        : {s['state']}")
        print(f"result       : {s['coordination_result']}")
        print(f"verdict      : {s['verdict']} (about the purchased intelligence)")
        print(f"patch effect : {s['patch_effect']}")
        print(f"manifest     : sha256:{s['manifest_sha256']}")
        print(f"evidence     : {s['evidence_dir']}")
        if s.get("metrics"):
            print(f"metrics      : {json.dumps(s['metrics'], sort_keys=True)}")
        for n in s.get("notes", []):
            print(f"  note: {n}")
        print()
        print(f"next: counterproof verify-job {s['evidence_dir']}")
        print(f"      counterproof coordinate --reconcile {s['evidence_dir']}")
    if args.report:
        print()
        print((Path(result.directory) / "REPORT.md").read_text(encoding="utf-8"))
    return COORDINATION_EXIT.get(result.result, 2)


def cmd_ledger(args: argparse.Namespace) -> int:
    from counterproof.procurement.telegraph.ledger import Ledger

    led = Ledger(args.ledger)
    if args.json:
        print(json.dumps(led.export(), indent=2, sort_keys=True))
    else:
        b = led.budget_summary()
        print(f"ledger     : {args.ledger}")
        print(
            f"epoch      : {b['wallet_epoch']}  reserved={b['reserved_atomic']}  consumed={b['consumed_atomic']}"
        )
        print(f"events ok  : {not led.verify_event_chain()}")
        print(f"{'PURCHASE':<26} {'STATE':<22} {'AMOUNT':<8} PROVIDER")
        for p in led.purchases():
            print(
                f"{p['purchase_id'][:24]:<26} {p['state']:<22} "
                f"{p['amount_atomic'] or '-':<8} {p['provider'] or '-'}"
            )
    led.close()
    return 0


def cmd_demo(args: argparse.Namespace) -> int:
    """Offline end-to-end demo: no network, no money, real code path."""
    import subprocess as _sp

    repo_root = Path(__file__).resolve().parents[2]
    out_root = Path(args.out_root)
    out_root.mkdir(parents=True, exist_ok=True)

    # Built under evidence/target/ (git-ignored) so the demo output dir only ever
    # contains sealed bundles, not an embedded git repository.
    repo = Path(args.repo) if args.repo else out_root.parent / "target" / "authz_demo"
    if not (repo / ".git").is_dir():
        _sp.run(
            [sys.executable, str(repo_root / "fixtures" / "make_demo_repo.py"), str(repo)],
            check=True,
            capture_output=True,
        )
    revs = (
        _sp.run(
            ["git", "-C", str(repo), "rev-list", "--reverse", "HEAD"],
            capture_output=True,
            check=True,
        )
        .stdout.decode()
        .split()
    )
    base, head = revs[0], revs[1]

    from counterproof.procure import ProcureOptions, procure
    from counterproof.procurement.telegraph.offline import OfflineSession, ReplayHttpClient

    cases = [
        ("positive", "fixtures/h2/offline_positive.json", "CONFIRMED", "REJECT"),
        ("negative", "fixtures/h2/offline_negative.json", "REJECTED", "NO_EFFECT"),
    ]
    import os

    os.environ.setdefault("COUNTERPROOF_ENABLE_REAL_PURCHASE", "true")
    results = []
    ok = True
    for name, fixture, want_verdict, want_effect in cases:
        session = OfflineSession.load(repo_root / fixture)
        ledger = out_root / f"{name}" / "ledger.sqlite3"
        opts = ProcureOptions(
            repo=str(repo),
            base=base,
            head=head,
            claim=(
                "The refactor of _can_write silently allows anonymous and unknown principals "
                "to write documents (AUTH_NO_ANONYMOUS_WRITE)."
            ),
            profile_path=str(repo_root / "config" / "telegraph" / "sepolia.yaml"),
            out_root=str(out_root / name),
            live=True,
            sandbox="auto",
            ephemeral_signer=True,
            ledger_path=str(ledger),
            epoch=f"demo-{name}",
        )
        try:
            res = procure(opts, http=ReplayHttpClient(session))
        except Exception as exc:
            print(f"[{name}] FAILED to run: {exc!r}", file=sys.stderr)
            ok = False
            continue
        good = res.verdict == want_verdict and res.patch_effect == want_effect
        ok = ok and good
        results.append(
            {
                "case": name,
                "fixture": fixture,
                "verdict": res.verdict,
                "expected_verdict": want_verdict,
                "patch_effect": res.patch_effect,
                "expected_patch_effect": want_effect,
                "evidence_dir": str(res.job_dir),
                "matches_expectation": good,
            }
        )
        print(
            f"[{name}] verdict={res.verdict} patch={res.patch_effect} -> {'OK' if good else 'UNEXPECTED'}"
        )

    if args.json:
        print(json.dumps({"cases": results, "ok": ok}, indent=2, sort_keys=True))
    else:
        print()
        print("Offline demo (no network, no spend). Evidence written under", out_root)
        print("A SYNTHETIC transport was used; the sandbox execution is real.")
    return 0 if ok else 2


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
    if args.cmd == "doctor":
        return cmd_doctor(args)
    if args.cmd == "procure":
        return cmd_procure(args)
    if args.cmd == "verify-job":
        return cmd_verify_job(args)
    if args.cmd == "provenance":
        return cmd_provenance(args)
    if args.cmd == "review":
        return cmd_review(args)
    if args.cmd == "ledger":
        return cmd_ledger(args)
    if args.cmd == "demo":
        return cmd_demo(args)
    if args.cmd == "coordinate":
        return cmd_coordinate(args)
    parser.error(f"unknown command {args.cmd!r}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
