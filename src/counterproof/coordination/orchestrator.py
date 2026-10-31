"""Coordination orchestrator — the experiment driver.

One run composes the whole chain and journals every step:

    intent → requirements → wallet → balance → (funding ladder) → discovery →
    selection → quote → preflight → authorization → one submission → observation →
    finality → intelligence → local verification → reconciliation → sealed evidence

It reuses the tested Telegraph primitives rather than reimplementing them, and it
never lets a downstream step silently change an upstream binding.

Where it deliberately *stops*:

* no legitimate funding route → ``AUTONOMY_BOUNDARY`` (a result, not a workaround);
* payment not confirmed under policy → reconcile, never re-send;
* provider text that is not executable → INCONCLUSIVE with a sealed bundle.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from counterproof.coordination import funding as F
from counterproof.coordination import sentinel as S
from counterproof.coordination import taxonomy as T
from counterproof.coordination.evidence import COORDINATION_ROOT, CoordinationEvidence
from counterproof.coordination.intent import DRY_RUN, QUALIFYING, Bindings, build_intent
from counterproof.coordination.journal import (
    BUYER,
    FUNDING,
    OBSERVER,
    ORCHESTRATOR,
    RECONCILER,
    CoordinationJournal,
)
from counterproof.coordination.metrics import compute_metrics
from counterproof.coordination.negotiation import (
    brief_for_run,
    discover_provider,
    economy_check,
    obtain_quote,
)
from counterproof.coordination.observer import ChainObserver, FinalityPolicy, RpcBackend
from counterproof.coordination.reconciliation import (
    COORDINATION_INTENT,
    frozen_intent_text,
    reconcile_directory,
)
from counterproof.coordination.recovery import OBSERVATION, POLICIES, run_with_policy
from counterproof.coordination.state import CoordinationMachine
from counterproof.coordination.wallet import authority_for, observe_wallet, signer_ref
from counterproof.evidence.hashing import hash_bytes
from counterproof.evidence.jobbundle import derive_verdict, patch_effect
from counterproof.identity.patch import compute_patch_identity
from counterproof.identity.run import utc_now_iso
from counterproof.intelligence.extract import extract_action
from counterproof.job.schema import INPUT_PATCH, JobConstraints, JobTarget, new_job, normalize_claim
from counterproof.procure import (
    EVENT_WINDOW_END,
    EVENT_WINDOW_START,
    _changed_files,
    _git_dirty,
    _repo_id,
    _show,
    event_window_label,
    in_event_window,
)
from counterproof.procurement.telegraph import ledger as L
from counterproof.procurement.telegraph.config import TelegraphProfile, load_profile
from counterproof.procurement.telegraph.http import HttpClient, UrllibHttpClient
from counterproof.procurement.telegraph.intents import mission_for_intent
from counterproof.procurement.telegraph.mapping import ExtractedCounterclaim
from counterproof.procurement.telegraph.paid import PaidOutcome
from counterproof.procurement.telegraph.reproduce import (
    REPRODUCTION_ERROR,
    purchased_disposition,
    reproduce_locally,
)
from counterproof.procurement.telegraph.settlement import (
    JsonRpc,
    verify_settlement,
)
from counterproof.procurement.telegraph.settlement import (
    find_authorization_tx as settle_mod_find,
)
from counterproof.properties import load_registry_at
from counterproof.sandbox.limits import SandboxLimits
from counterproof.sandbox.runner import SandboxUnavailable, select_backend

SENTINEL = "state/h2_coordination_complete.json"


@dataclass
class CoordinationOptions:
    repo: str
    base: str
    head: str
    claim: str
    profile_path: str = "config/telegraph/sepolia.yaml"
    out_root: str = COORDINATION_ROOT
    purpose: str = DRY_RUN
    live: bool = False
    fund: bool = True
    provider_pin: str | None = None
    intent: str | None = None
    epoch: str | None = None
    signer_file: str | None = None
    signer_env: str | None = None
    sponsor_file: str | None = None
    sponsor_env: str | None = None
    sandbox: str = "auto"
    ledger_path: str | None = None
    probe_faucets: bool = True
    sentinel_path: str = SENTINEL
    limits: SandboxLimits | None = None


@dataclass
class CoordinationResult:
    coordination_id: str
    directory: Path
    state: str
    result: str
    verdict: str | None
    patch_effect: str
    purchase_id: str | None
    manifest: dict[str, Any] | None = None
    metrics: dict[str, Any] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)

    def summary(self) -> dict[str, Any]:
        return {
            "coordination_id": self.coordination_id,
            "state": self.state,
            "coordination_result": self.result,
            "verdict": self.verdict,
            "patch_effect": self.patch_effect,
            "purchase_id": self.purchase_id,
            "evidence_dir": str(self.directory),
            "manifest_sha256": (self.manifest or {}).get("manifest_sha256"),
            "metrics": self.metrics.get("counts"),
            "autonomy_boundaries": self.metrics.get("autonomy_boundaries"),
            "notes": self.notes,
        }


# --------------------------------------------------------------------- helpers


def _env(name: str, default: str | None = None, *, lower: bool = False) -> str | None:
    val = os.environ.get(name, default)
    if val is None:
        return None
    return val.lower() if lower else val


def _env_flag(name: str) -> bool:
    val = (os.environ.get(name) or "").strip().lower()
    return val not in ("", "0", "false", "no")


def _sentinel_present(path: str | Path) -> dict[str, Any] | None:
    p = Path(path)
    if not p.is_file():
        return None
    try:
        doc = json.loads(p.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return None
    return doc if isinstance(doc, dict) else None


def _write_sentinel(path: str | Path, doc: dict[str, Any]) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(doc, indent=2, sort_keys=True), encoding="utf-8")
    tmp.replace(p)  # atomic: a crash cannot leave a half-written marker


def _funding_ladder(
    *,
    agent: F.FundingAgent,
    observation: Any,
    requirements: F.ResourceRequirements,
    journal: CoordinationJournal,
    sponsor: F.SponsorBinding | None,
) -> tuple[str | None, dict[str, Any]]:
    """Evaluate every route in order; return (chosen_route, evaluation)."""
    routes: list[dict[str, Any]] = []
    routes.append(agent.route_preexisting(observation, requirements))
    r_mint = (
        agent.route_sponsor_mint(requirements)
        if sponsor
        else {
            "route": F.ROUTE_SPONSOR_MINT,
            "available": False,
            "reason": "no sponsor configured",
        }
    )
    routes.append(r_mint)
    r_gas = (
        agent.route_gas_margin(observation, requirements)
        if sponsor
        else {
            "route": F.ROUTE_SPONSOR_GAS,
            "available": False,
            "reason": "no sponsor configured",
        }
    )
    routes.append(r_gas)
    faucet_eval = {
        "route": F.ROUTE_FAUCET,
        "available": agent.faucets_enabled,
        "reason": "faucet probe runs only if sponsor routes cannot cover the gap",
    }
    routes.append(faucet_eval)
    routes.append(agent.route_gas_sponsorship())

    chosen = None
    for r in routes:
        journal.append(
            actor=FUNDING,
            event="FUNDING_ROUTE_EVALUATED",
            detail=f"{r['route']}: available={r.get('available')} — {r.get('reason')}",
            data={k: v for k, v in r.items() if k != "reason"},
        )
        if chosen is None and r.get("available"):
            chosen = str(r["route"])
    return chosen, {"routes": routes}


def _sponsor_binding(
    opts: CoordinationOptions, profile: TelegraphProfile
) -> F.SponsorBinding | None:
    ref = signer_ref(
        file=opts.sponsor_file or _env("COUNTERPROOF_SPONSOR_FILE"),
        env=opts.sponsor_env or _env("COUNTERPROOF_SPONSOR_KEY"),
    )
    if ref is None or not ref.has_key():
        return None
    return F.SponsorBinding(
        ref=ref,
        chain_id=profile.chain_id,
        max_token_atomic=profile.wallet_epoch_cap_atomic(),
        max_eth_wei=50_000_000_000,  # 50 gwei: bounded gas drip
        note="workspace testnet sponsor (A2A test key), explicitly configured",
    )


# ---------------------------------------------------------------------- driver


def run_coordination(
    opts: CoordinationOptions, *, http: HttpClient | None = None, payer: Any | None = None
) -> CoordinationResult:
    profile = load_profile(opts.profile_path)
    http = http or UrllibHttpClient()
    limits = opts.limits or SandboxLimits()
    window_label = event_window_label()
    in_window = in_event_window()

    # ---- identity + intent skeleton (provider bound after discovery)
    patch = compute_patch_identity(opts.repo, opts.base, opts.head)
    registry, registry_bytes = load_registry_at(opts.repo, opts.base)
    if not registry:
        raise RuntimeError("target repository has no .counterproof/invariants.yaml at BASE")
    refs = tuple(sorted(registry.keys()))
    blocking_refs = tuple(r for r in refs if registry[r]["kind"] != "BEHAVIORAL_EXPECTATION")
    primary_ref = blocking_refs[0] if blocking_refs else refs[0]
    intent_id = opts.intent or profile.intent_preference[0]
    epoch = opts.epoch or _env("COUNTERPROOF_ACQUISITION_EPOCH") or "h2-epoch-1"

    repo_id = _repo_id(opts.repo)
    job = new_job(
        repository_id=repo_id,
        target=JobTarget(
            repo=str(Path(opts.repo).resolve()),
            base_sha=patch.base_sha,
            head_sha=patch.head_sha,
            patch_hash=patch.patch_hash,
            registry_ref=", ".join(refs),
            registry_sha256=hash_bytes(registry_bytes) if registry_bytes else None,
        ),
        input_type=INPUT_PATCH,
        claim=opts.claim,
        normalized_claim=normalize_claim(opts.claim),
        constraints=JobConstraints(
            intent_preference=(intent_id,),
            profile_name=profile.name,
            profile_hash=profile.profile_hash(),
            provider_pin=opts.provider_pin,
            per_call_cap_atomic=profile.per_call_cap_atomic(),
            wallet_epoch_cap_atomic=profile.wallet_epoch_cap_atomic(),
            sandbox=opts.sandbox,
            live=opts.live,
        ),
        acquisition_epoch=epoch,
    )

    intent = build_intent(
        job_id=job.job_id,
        purpose=opts.purpose,
        buyer="pending-signer",
        provider=opts.provider_pin or "",
        mission=mission_for_intent(intent_id),
        intent=intent_id,
        chain_id=profile.chain_id,
        asset=profile.token_address,
        pay_to=profile.pay_to,
        maximum_payment_atomic=profile.per_call_cap_atomic(),
        maximum_gas_wei=0,
        valid_after_unix=int(datetime.now(UTC).timestamp()),
        valid_before_unix=int(datetime.now(UTC).timestamp()) + 3600,
        profile_name=profile.name,
        profile_hash=profile.profile_hash(),
        epoch=epoch,
        registry_ref=primary_ref,
        notes=[
            f"event_window={window_label}",
            "testnet only (eip155:11155111)",
            "one release per slot; reconcile before any resend",
        ],
    )

    ev = CoordinationEvidence(
        opts.out_root, intent.coordination_id, git_commit=profile.provenance_commit()
    )
    journal = CoordinationJournal(path=ev.journal_path, coordination_id=intent.coordination_id)
    machine = CoordinationMachine(coordination_id=intent.coordination_id, journal=journal)
    ev.write_json(
        "coordination_intent.pre_binding.json",
        intent.as_dict(),
        role="intent-pre-binding",
    )
    journal.append(
        actor=ORCHESTRATOR,
        event="INTENT_FORMED",
        detail=(
            f"purpose={opts.purpose} intent={intent_id} max_payment={intent.maximum_payment_atomic} "
            f"window={window_label}"
        ),
        data={"intent_skeleton_hash": intent.intent_hash(), "job_id": job.job_id},
    )

    # Broadcast gate: the same explicit, default-off switch as `procure`. Checked
    # before anything at all happens, so a live run can never be accidental.
    if opts.live and _env("COUNTERPROOF_ENABLE_REAL_PURCHASE", "false", lower=True) not in (
        "1",
        "true",
        "yes",
    ):
        journal.append(
            actor=ORCHESTRATOR,
            event="LIVE_GATE_CLOSED",
            human_intervention=T.OTHER,
            failure_class=T.HUMAN_DEPENDENCY,
            detail="--live given but COUNTERPROOF_ENABLE_REAL_PURCHASE is not true",
        )
        machine.move("AUTONOMY_BOUNDARY", "live gate closed", human_intervention=T.OTHER)
        return _finish_boundary(
            ev,
            machine,
            journal,
            intent,
            job,
            profile,
            opts,
            stage="BROADCAST_GATE",
            reason="LIVE_GATE_CLOSED",
            tried=[],
            capability="export COUNTERPROOF_ENABLE_REAL_PURCHASE=true",
            intervention=T.OTHER,
        )

    # One-shot qualifying guard, enforced here as well as in the runner script: a
    # machine-verifiable QUALIFYING completion for this epoch stops the run before
    # anything signs or spends. Force only unlocks a *different* explicit epoch —
    # it can never bypass a valid qualifying sentinel for the same epoch.
    if opts.live and opts.purpose == QUALIFYING:
        decision = S.gate(
            opts.sentinel_path,
            epoch=epoch,
            force=_env_flag("COUNTERPROOF_FORCE_QUALIFYING"),
            explicit_epoch=bool(opts.epoch) or _env("COUNTERPROOF_ACQUISITION_EPOCH") is not None,
            archive=True,
        )
        if decision.blocked:
            journal.append(
                actor=ORCHESTRATOR,
                event="QUALIFYING_SENTINEL_BLOCK",
                human_intervention=T.OTHER,
                detail=decision.reason,
                data={"state": decision.state, "epoch": epoch},
            )
            machine.move("AUTONOMY_BOUNDARY", decision.reason, human_intervention=T.OTHER)
            return _finish_boundary(
                ev,
                machine,
                journal,
                intent,
                job,
                profile,
                opts,
                stage="QUALIFYING_SENTINEL",
                reason=decision.reason,
                tried=[],
                capability=decision.guidance or "inspect the sentinel state",
                intervention=T.OTHER,
            )

    ledger = L.Ledger(Path(opts.ledger_path or profile.ledger_path))
    ledger.register_budget_epoch(
        epoch, profile.wallet_epoch_cap_atomic(), profile.per_call_cap_atomic()
    )
    requirements = F.calculate_requirements(profile)
    machine.move(
        "RESOURCE_REQUIREMENTS_CALCULATED",
        "requirements calculated from the pinned ceiling +20% margin",
        requirements=requirements.as_evidence(),
    )
    ev.write_json("resource_requirements.json", requirements.as_evidence(), role="requirements")

    # ---- wallet + balance
    ref = signer_ref(
        file=opts.signer_file or profile.signer_file,
        env=opts.signer_env or profile.signer_env,
    )
    if ref is None or not ref.has_key():
        machine.move(
            "AUTONOMY_BOUNDARY",
            "no buyer signer available: credential provisioning needed",
            actor=FUNDING,
            human_intervention=T.CREDENTIAL_PROVISIONING,
        )
        return _finish_boundary(
            ev,
            machine,
            journal,
            intent,
            job,
            profile,
            opts,
            stage="WALLET_DISCOVERED",
            reason=T.CREDENTIAL_PROVISIONING,
            tried=[],
            capability="a buyer key file or env var",
            intervention=T.CREDENTIAL_PROVISIONING,
        )
    buyer_address = ref.address()
    journal.append(
        actor=BUYER,
        event="WALLET_DISCOVERED",
        detail=f"buyer signer from {ref.describe()} -> {buyer_address}",
        data={"authority": authority_for(profile).as_dict()},
    )
    intent.buyer = buyer_address
    machine.move(
        "WALLET_DISCOVERED", f"buyer wallet {buyer_address}", wallet={"address": buyer_address}
    )

    if not profile.rpc_url:
        machine.move("AUTONOMY_BOUNDARY", "profile has no RPC; cannot observe balances")
        return _finish_boundary(
            ev,
            machine,
            journal,
            intent,
            job,
            profile,
            opts,
            stage="BALANCE_CHECKED",
            reason=T.NETWORK,
            tried=[],
            capability="a pinned RPC endpoint",
        )

    before = observe_wallet(
        profile=profile, address=buyer_address, rpc_url=profile.rpc_url, token=profile.token_address
    )
    ev.write_json("wallet_state_before.json", before.as_evidence(), role="wallet-state")
    journal.append(
        actor=BUYER,
        event="BALANCE_CHECKED",
        detail=(
            f"buyer eth={before.eth_wei} wei token={before.token_atomic} atomic "
            f"(required token={requirements.required_token_atomic}, gas={requirements.buyer_gas_required_wei})"
        ),
        data={"eth_wei": before.eth_wei, "token_atomic": before.token_atomic},
    )
    machine.move("BALANCE_CHECKED", "balances observed read-only", balances=before.as_evidence())

    funded = (before.token_atomic or 0) >= requirements.required_token_atomic

    # ---- funding ladder
    sponsor = _sponsor_binding(opts, profile)
    agent = F.FundingAgent(
        profile=profile,
        sponsor=sponsor,
        rpc=JsonRpc(profile.rpc_url, timeout=profile.connect_timeout_seconds),
        buyer_address=buyer_address,
        faucets_enabled=opts.probe_faucets,
    )
    funding_attempts: list[dict[str, Any]] = []
    if funded:
        machine.move(
            "FUNDING_SUFFICIENT",
            "existing balance already covers the requirement (ROUTE 0)",
            actor=FUNDING,
        )
        journal.append(
            actor=FUNDING,
            event="FUNDING_ROUTE_SELECTED",
            detail=f"{F.ROUTE_PREEXISTING}: nothing to provision",
        )
    elif not opts.fund:
        machine.move(
            "FUNDING_REQUIRED",
            "insufficient balance and funding disabled",
            funding_gap={
                "required": str(requirements.required_token_atomic),
                "have": str(before.token_atomic),
                "funding_disabled": True,
            },
        )
        chosen, evaluation = _funding_ladder(
            agent=agent,
            observation=before,
            requirements=requirements,
            journal=journal,
            sponsor=sponsor,
        )
        machine.move("AUTONOMY_BOUNDARY", "funding disabled by option")
        return _finish_boundary(
            ev,
            machine,
            journal,
            intent,
            job,
            profile,
            opts,
            stage="FUNDING_REQUIRED",
            reason="FUNDING_DISABLED",
            tried=evaluation["routes"],
            capability="run without --no-fund",
        )
    else:
        gap = {
            "required_token_atomic": str(requirements.required_token_atomic),
            "have_token_atomic": str(before.token_atomic),
            "buyer_gas_required_wei": str(requirements.buyer_gas_required_wei),
            "have_eth_wei": str(before.eth_wei),
        }
        machine.move("FUNDING_REQUIRED", "balance below requirement", funding_gap=gap)
        ev.write_json(
            "funding_gap.json",
            {
                "required_token_atomic": str(requirements.required_token_atomic),
                "have_token_atomic": str(before.token_atomic),
                "buyer_gas_required_wei": str(requirements.buyer_gas_required_wei),
                "have_eth_wei": str(before.eth_wei),
            },
            role="funding-gap",
        )
        chosen, evaluation = _funding_ladder(
            agent=agent,
            observation=before,
            requirements=requirements,
            journal=journal,
            sponsor=sponsor,
        )
        ev.write_json("funding_route_evaluation.json", evaluation, role="funding-routes")
        if chosen is None:
            boundary = F.write_boundary(
                ev.path("autonomy_boundary.json"),
                stage="RESOURCE_PROVISIONING",
                reason=T.NO_MACHINE_INTERFACE,
                limitation=T.IMPLEMENTATION,
                tried=evaluation["routes"],
                capability_required="a legitimate machine funding interface (faucet API or sponsor key)",
            )
            machine.move(
                "AUTONOMY_BOUNDARY",
                "no legitimate automated funding route: "
                + ", ".join(str(r["route"]) for r in evaluation["routes"]),
                actor=FUNDING,
                human_intervention=T.FUNDING,
            )
            journal.append(
                actor=FUNDING,
                event="AUTONOMY_BOUNDARY_RECORDED",
                human_intervention=T.FUNDING,
                failure_class=T.HUMAN_DEPENDENCY,
                detail=f"stage=RESOURCE_PROVISIONING reason={boundary['reason']}",
                data={"tried": [r["route"] for r in evaluation["routes"]]},
            )
            return _finish_boundary(
                ev,
                machine,
                journal,
                intent,
                job,
                profile,
                opts,
                stage="RESOURCE_PROVISIONING",
                reason=str(boundary["reason"]),
                tried=evaluation["routes"],
                capability=str(boundary["capability_required"]),
            )

        machine.move(
            "FUNDING_ROUTE_DISCOVERED", f"route {chosen} selected", funding_route={"route": chosen}
        )
        machine.move(
            "FUNDING_REQUESTED",
            f"executing {chosen}",
            actor=FUNDING,
            funding_request={"route": chosen},
        )

        try:
            if chosen == F.ROUTE_SPONSOR_MINT:
                shortfall = max(requirements.required_token_atomic - (before.token_atomic or 0), 1)
                attempt = agent.execute_mint(buyer_address, shortfall)
            elif chosen == F.ROUTE_SPONSOR_GAS:
                attempt = agent.execute_gas_margin(
                    buyer_address,
                    max(requirements.buyer_gas_required_wei, F.MIN_GAS_MARGIN_WEI),
                )
            else:  # faucet / preexisting-with-shortfall
                attempt = {
                    "route": chosen,
                    "faucet_attempts": F.probe_faucets(
                        buyer_address, enabled=agent.faucets_enabled
                    ),
                    "tx": None,
                }
        except Exception as exc:
            journal.append(
                actor=FUNDING,
                event="FUNDING_EXECUTION_FAILED",
                failure_class=T.RESOURCE,
                detail=f"{type(exc).__name__}: {exc}",
            )
            attempt = {"route": chosen, "error": f"{type(exc).__name__}: {exc}"}
        funding_attempts.append(attempt)
        tx = attempt.get("tx") or {}
        machine.move(
            "FUNDING_OBSERVED",
            f"funding outcome: {tx.get('status', attempt.get('error', 'unknown'))}",
            actor=FUNDING,
            funding_observation={k: v for k, v in attempt.items() if k != "route"},
        )

    if not funded and funding_attempts:
        after_funding = observe_wallet(
            profile=profile,
            address=buyer_address,
            rpc_url=profile.rpc_url,
            token=profile.token_address,
        )
        ev.write_json(
            "funding_attempts.json", {"attempts": funding_attempts}, role="funding-attempts"
        )
        covered = (after_funding.token_atomic or 0) >= requirements.required_token_atomic
        if covered:
            machine.move(
                "FUNDING_CONFIRMED", "buyer balance now covers the requirement", actor=FUNDING
            )
        else:
            journal.append(
                actor=FUNDING,
                event="FUNDING_INSUFFICIENT_AFTER_ATTEMPT",
                failure_class=T.RESOURCE,
                detail=f"balance {after_funding.token_atomic} < required {requirements.required_token_atomic}",
            )
            machine.move(
                "FUNDING_REQUIRED", "funding attempt did not cover the requirement", actor=FUNDING
            )
            boundary = F.write_boundary(
                ev.path("autonomy_boundary.json"),
                stage="RESOURCE_PROVISIONING",
                reason=T.OTHER_BOUNDARY,
                limitation=T.ECONOMIC,
                tried=funding_attempts,
                capability_required="more testnet funds or a working faucet interface",
            )
            machine.move(
                "AUTONOMY_BOUNDARY",
                "funding still insufficient",
                actor=FUNDING,
                human_intervention=T.FUNDING,
            )
            return _finish_boundary(
                ev,
                machine,
                journal,
                intent,
                job,
                profile,
                opts,
                stage="RESOURCE_PROVISIONING",
                reason=str(boundary["reason"]),
                tried=funding_attempts,
                capability=str(boundary["capability_required"]),
            )

    post_funding = observe_wallet(
        profile=profile, address=buyer_address, rpc_url=profile.rpc_url, token=profile.token_address
    )
    ev.write_json(
        "wallet_state_after_funding.json", post_funding.as_evidence(), role="wallet-state"
    )

    # ---- discovery (boundary 3): provider bound into the intent and frozen
    snapshot, selection = discover_provider(
        profile=profile,
        http=http,
        intent=intent_id,
        provider_pin=opts.provider_pin,
        journal=journal,
    )
    intent.provider = selection.provider.provider_id
    ev.write_json(
        "discovery.json",
        {
            "url": snapshot.url,
            "http_status": snapshot.http_status,
            "count": snapshot.count,
            "catalogue_sha256": snapshot.snapshot_hash,
        },
        role="discovery",
    )
    ev.write_json("provider_selection.json", selection.as_evidence(), role="selection")
    intent_text, intent_hash = frozen_intent_text(intent)
    ev.write_text(COORDINATION_INTENT, intent_text, role="intent")
    bindings = Bindings.of(intent)
    journal.append(
        actor=BUYER,
        event="INTENT_FROZEN",
        output_hash=intent_hash,
        detail=f"provider {intent.provider} bound; intent hash {intent_hash[:23]}…",
        data={"bindings": bindings.as_dict()},
    )
    machine.move("PROVIDER_DISCOVERY", f"provider {intent.provider} discovered and bound")

    # ---- quote
    changed = _changed_files(opts.repo, patch.base_sha, patch.head_sha)
    brief = brief_for_run(
        repo=opts.repo,
        patch_bytes=patch.patch_bytes,
        base_files={f: (_show(opts.repo, patch.base_sha, f) or "") for f in changed},
        head_files={f: (_show(opts.repo, patch.head_sha, f) or "") for f in changed},
        property_ref=primary_ref,
        property_statement=str(registry[primary_ref].get("description", "")).strip(),
    )
    quote = obtain_quote(
        profile=profile,
        http=http,
        selection=selection,
        brief=brief,
        journal=journal,
        discovery=snapshot,
    )
    ev.write_bytes("provider_request.json", quote.body, role="request")
    ev.write_json("quote.json", quote.as_evidence(), role="quote")
    machine.move(
        "QUOTE_OBTAINED", f"quote {quote.quote.amount_atomic} atomic", quote=quote.as_evidence()
    )

    # economy check vs authority + funded balance (ECONOMIC failure class)
    preflight_wallet = observe_wallet(
        profile=profile, address=buyer_address, rpc_url=profile.rpc_url, token=profile.token_address
    )
    economy_check(
        quote=quote.quote,
        wallet=preflight_wallet,
        maximum_payment_atomic=bindings.maximum_payment_atomic,
        journal=journal,
    )

    # ---- preflight + authorization
    from counterproof.procurement.telegraph.payer.exact_evm import ExactEvmPayer, KeyProvider

    if payer is None:
        key = ref.private_key()
        payer = ExactEvmPayer(KeyProvider(runtime_key=key), allow_broadcast=opts.live)
    purchase_id = L.logical_purchase_id(
        acquisition_epoch=epoch,
        chain_id=profile.chain_id,
        authorizer=buyer_address,
        repository_id=repo_id,
        base_sha=patch.base_sha,
        head_sha=patch.head_sha,
        slot_id=f"slot-{opts.purpose.lower()}",
    )
    ledger.open_slot(
        purchase_id=purchase_id,
        acquisition_epoch=epoch,
        repository_id=repo_id,
        base_sha=patch.base_sha,
        head_sha=patch.head_sha,
        slot_id=f"slot-{opts.purpose.lower()}",
        chain=profile.network,
        authorizer=buyer_address,
    )

    from counterproof.coordination import payment

    try:
        payment.preflight(
            bindings=bindings,
            quote=quote,
            profile=profile,
            wallet=preflight_wallet,
            purchase_id=purchase_id,
            ledger=ledger,
            now_unix=int(datetime.now(UTC).timestamp()),
            purpose=opts.purpose,
            in_event_window=in_window,
            journal=journal,
        )
    except payment.PaymentRefused as exc:
        if "not_already_paid" not in str(exc):
            raise
        # Durable at-most-once: this slot already released an authorization, so this
        # run documents the state instead of buying again. A new --epoch buys again.
        journal.append(
            actor=BUYER,
            event="DUPLICATE_SUBMISSION_AVOIDED",
            detail=f"slot {purchase_id[:16]}… already attempted; no new signature, no new send",
            data={"purchase_id": purchase_id, "epoch": epoch},
        )
        machine.move(
            "RECONCILIATION", "already paid on this slot", reconciliation={"already_paid": True}
        )
        return _finalize(
            ev=ev,
            machine=machine,
            journal=journal,
            intent=intent,
            job=job,
            profile=profile,
            patch=patch,
            registry=registry,
            primary_ref=primary_ref,
            purchase_id=purchase_id,
            outcome=None,
            verification={"ran": False, "disposition": None, "reason": "slot already attempted"},
            verdict="INCONCLUSIVE",
            patch_effect_value="NO_EFFECT",
            notes=["durable at-most-once: nothing was re-sent"],
            reason="slot already attempted",
            window=window_label,
            in_window=in_window,
            ledger=ledger,
            sentinel_path=opts.sentinel_path,
            slot_already_released=True,
        )
    authorization = payment.authorize(
        profile=profile,
        ledger=ledger,
        quote=quote,
        payer=payer,
        purchase_id=purchase_id,
        request_body=quote.body,
        journal=journal,
    )
    ev.write_json("authorization.json", authorization.as_evidence(), role="authorization")
    machine.move(
        "AUTHORIZATION_CREATED",
        f"authorized {quote.quote.amount_atomic} atomic to {profile.pay_to[:10]}…",
        authorization=authorization.as_evidence(),
    )

    if opts.purpose == DRY_RUN or not opts.live:
        journal.append(
            actor=BUYER, event="DRY_RUN_STOP", detail="nothing submitted; signature not released"
        )
        machine.move(
            "RECONCILIATION",
            "dry run: reconcile what was prepared",
            reconciliation={"dry_run": True},
        )
        return _finalize(
            ev=ev,
            machine=machine,
            journal=journal,
            intent=intent,
            job=job,
            profile=profile,
            patch=patch,
            registry=registry,
            primary_ref=primary_ref,
            purchase_id=purchase_id,
            outcome=None,
            verification={
                "ran": False,
                "disposition": None,
                "reason": "dry run: nothing submitted",
            },
            verdict="INCONCLUSIVE",
            patch_effect_value="NO_EFFECT",
            notes=["dry run: no submission, no spend"],
            reason="dry run",
            window=window_label,
            sentinel_path=opts.sentinel_path,
        )

    # ---- one submission
    released = payment.submit_once(
        ledger=ledger, authorization=authorization, http=http, journal=journal
    )
    outcome: PaidOutcome = released.outcome
    ev.write_json(
        "payment_submission.json",
        {
            "purchase_id": purchase_id,
            "status": outcome.response_status,
            "delivered": outcome.delivered,
            "response_sha256": outcome.response_sha256,
            "size": outcome.response_size,
            "remaining_seconds_before_send": round(released.remaining_before_send, 2),
            "safe_headers": outcome.safe_headers,
            "attempt_committed": released.attempt_committed,
            "one_submission_only": True,
        },
        role="submission",
    )
    ev.write_bytes("provider_response.json", outcome.response_bytes, role="response")
    ev.write_text("provider_response.sha256", outcome.response_sha256, role="response-digest")
    ev.write_json(
        "payment_receipt_claims.json",
        {
            "payment_response": outcome.payment_response.as_evidence(),
            "x_telegraph_receipt": outcome.telegraph_receipt.as_evidence(),
            "claims_not_proof": True,
        },
        role="receipts",
        trust="UNTRUSTED",
    )
    machine.move(
        "PAYMENT_SUBMITTED",
        f"one submission, HTTP {outcome.response_status}",
        actor=BUYER,
        submission={"status": outcome.response_status},
    )

    # ---- observation (independent; the submitter is not the witness)
    observer_backend = RpcBackend(profile.rpc_url, timeout=profile.connect_timeout_seconds)
    observer = ChainObserver(
        backend=observer_backend,
        token=profile.token_address,
        max_wait_seconds=75.0,
        retry_delay=6.0,
    )
    policy = FinalityPolicy(
        # Sepolia's finalized tag lags inclusion by ~2 epochs (~13 min), so an
        # immediate observation must use a depth rule. The mode is recorded, and the
        # verdict is still CONFIRMED_UNDER_POLICY — never "irreversible".
        require_finalized_tag=False,
        min_confirmations=2,
        require_receipt_success=True,
        require_authorization_used=False,
        mode="DEPTH_2",
    )
    tx_hash = _tx_hash_from_claims(outcome)
    recovery: dict[str, Any] = {"attempted": False}
    if tx_hash is None and profile.rpc_url:
        # The response was lost (or carried no tx hash). The authorization may still
        # have settled, so look for OUR AuthorizationUsed log in a bounded window
        # starting at the block observed just before release.
        from_block = preflight_wallet.observed_at_block or 0
        journal.append(
            actor=OBSERVER,
            event="TX_HASH_UNKNOWN_TRYING_LOG_SEARCH",
            detail=f"bounded search from block {from_block} for (authorizer, nonce)",
            failure_class=T.OBSERVATION,
        )
        found = settle_mod_find(
            rpc_url=profile.rpc_url,
            token=profile.token_address,
            authorizer=authorization.signer_address,
            nonce=authorization.nonce_hex,
            from_block=from_block,
        )
        recovery = dict(found or {})
        recovery["attempted"] = True
        if recovery.get("status") == "FOUND":
            tx_hash = str(recovery["tx_hash"])
            journal.append(
                actor=OBSERVER,
                event="TX_HASH_RECOVERED_FROM_CHAIN",
                detail=f"recovered {tx_hash} at block {recovery.get('block_number')} without a response",
                output_hash=tx_hash,
            )
        else:
            journal.append(
                actor=OBSERVER,
                event="TX_HASH_NOT_RECOVERED",
                failure_class=T.OBSERVATION,
                detail=f"{recovery.get('status')}: {recovery.get('reason')}",
            )
        ev.write_json("tx_recovery.json", recovery, role="tx-recovery")
    observation = None
    if tx_hash:
        res = run_with_policy(
            policy=POLICIES[OBSERVATION],
            fn=lambda: observer.observe(
                tx_hash,
                policy=policy,
                authorizer=authorization.signer_address,
                nonce=authorization.nonce_hex,
            ),
            journal=journal,
            actor=OBSERVER,
        )
        observation = res.value
        if observation is not None:
            doc = observation.as_evidence()
            doc.update(
                {
                    "provider": intent.provider,
                    "network": profile.network,
                    "amount_atomic": str(quote.quote.amount_atomic),
                }
            )
            ev.write_json("payment_observation.json", doc, role="payment-observation")
    auth_used = observer.authorization_used(authorization.signer_address, authorization.nonce_hex)
    journal.append(
        actor=OBSERVER,
        event="AUTHORIZATION_STATE_OBSERVED",
        detail=f"token authorizationState(authorizer, nonce) = {auth_used}",
        data={"authorization_used": auth_used},
    )
    ev.write_json(
        "authorization_state.json",
        {
            "authorization_used": auth_used,
            "source": "pinned token authorizationState(address,bytes32)",
            "independent_of_submitter": True,
        },
        role="authorization-state",
    )
    if observation is None:
        journal.append(
            actor=OBSERVER,
            event="PAYMENT_OBSERVATION_UNAVAILABLE",
            failure_class=T.OBSERVATION,
            detail="no transaction hash in the receipt claims; observation impossible",
        )

        class _UnknownObs:
            state = "UNKNOWN"

            @staticmethod
            def as_evidence() -> dict[str, Any]:
                return {"state": "UNKNOWN", "reason": "no tx hash"}

        observation = _UnknownObs()
    machine.move(
        "PAYMENT_OBSERVED",
        f"observer state {observation.state}",
        actor=OBSERVER,
        payment_observation=observation.as_evidence(),
    )

    # ---- finality + settlement proof
    finality_doc: dict[str, Any] = {
        "policy": policy.as_evidence(),
        "verdict": "PENDING",
        "reason": "no settlement context",
    }
    settlement_doc: dict[str, Any] = {"status": "UNKNOWN", "reason": "no tx hash"}
    if tx_hash:
        obs = verify_settlement(
            allow_depth_finality=True,
            min_confirmations=policy.min_confirmations,
            rpc_url=profile.rpc_url,
            expected_chain_id=profile.chain_id,
            token=profile.token_address,
            authorizer=authorization.signer_address,
            payee=profile.pay_to,
            amount_atomic=quote.quote.amount_atomic,
            nonce=authorization.nonce_hex,
            tx_hash=tx_hash,
            timeout=profile.connect_timeout_seconds,
        )
        settlement_doc = obs.as_evidence()
        confirmed = obs.status == "SETTLED" and getattr(observation, "state", "") == "CONFIRMED"
        finality_doc = {
            "policy": policy.as_evidence(),
            "verdict": "CONFIRMED_UNDER_POLICY" if confirmed else "PENDING",
            "reason": (
                "finalized receipt with matching AuthorizationUsed + Transfer logs and policy depth"
                if confirmed
                else f"settlement={obs.status}; {obs.reason}"
            ),
            "confirmations": getattr(observation, "confirmations", None),
            "block_number": getattr(observation, "block_number", None),
            "irreversibility_claimed": False,
        }
    ev.write_json("finality_observation.json", finality_doc, role="finality")
    ev.write_json("settlement_proof.json", settlement_doc, role="settlement")

    if finality_doc["verdict"] == "CONFIRMED_UNDER_POLICY":
        ledger.record_settlement(
            purchase_id,
            chain=profile.network,
            tx_hash=tx_hash,
            block_number=getattr(observation, "block_number", None),
            block_hash=getattr(observation, "block_hash", None),
            status="SETTLED",
            finality="confirmed_under_policy",
            nonce=authorization.nonce_hex,
            authorization_log_index=settlement_doc.get("authorization_log_index"),
            transfer_log_index=settlement_doc.get("transfer_log_index"),
            raw_observation_sha256=settlement_doc.get("raw_sha256")
            or hash_bytes(json.dumps(settlement_doc, sort_keys=True).encode()),
        )
        ledger.transition(purchase_id, L.SETTLED, "CONFIRMED_UNDER_POLICY")
        ledger.consume(purchase_id)
        machine.move(
            "SETTLEMENT_CONFIRMED",
            f"confirmed under policy at block {getattr(observation, 'block_number', None)}",
            actor=OBSERVER,
            settlement=settlement_doc,
        )
    else:
        journal.append(
            actor=OBSERVER,
            event="SETTLEMENT_NOT_CONFIRMED",
            failure_class=T.FINALITY if tx_hash else T.OBSERVATION,
            detail=finality_doc["reason"],
        )

    # ---- intelligence → constrained action → local verification
    action = extract_action(outcome.response_bytes, registry_refs=refs)
    ev.write_json("provider_action.json", action.as_evidence(), role="action")
    machine.move(
        "INTELLIGENCE_RECEIVED",
        f"{outcome.response_size} bytes captured",
        provider_response={"sha256": outcome.response_sha256, "action": action.kind},
    )

    verification = None
    verdict = "INCONCLUSIVE"
    effect = "NO_EFFECT"
    if action.has_action:
        machine.move("LOCAL_VERIFICATION", "executing the provider's proposed test", actor=BUYER)
        try:
            backend = select_backend(opts.sandbox)
            positive = action.pytest_bytes or b""
            repro, logs = reproduce_locally(
                backend=backend,
                limits=limits,
                repo=opts.repo,
                base_sha=patch.base_sha,
                head_sha=patch.head_sha,
                pytest_bytes=positive,
                claimed_ref=action.claimed_ref or primary_ref,
                claimed_kind="SECURITY_PROPERTY_REF",
                registry=registry,
            )
            disp = purchased_disposition(
                ExtractedCounterclaim(
                    True, positive, "", action.provider_verdict or "", "provider block"
                ),
                repro,
            )
            blocking = (
                registry.get(action.claimed_ref or primary_ref, {}).get("kind")
                != "BEHAVIORAL_EXPECTATION"
            )
            verification = {
                "ran": True,
                "disposition": disp.outcome_class,
                "classification": repro.classification,
                "differential": repro.differential,
                "can_reject_patch": disp.can_reject_patch,
                "blocking_property": bool(blocking),
                "action_sha256": hash_bytes(positive),
                "reason": disp.reason,
            }
            ev.write_json(
                "verification/invocation.json",
                {
                    "backend": backend.name,
                    "descriptor": backend.descriptor(),
                    "argv": ["pytest", "/src", "/work", "cp_purchased_test.py"],
                    "repeats_per_side": 3,
                    "network_disabled": True,
                    "action_sha256": hash_bytes(positive),
                },
                role="verification-invocation",
            )
            ev.write_json("verification/result.json", verification, role="verification-verdict")
            for name, data in logs:
                ev.write_bytes(f"verification/{Path(name).name}", data, role="stream")
            verdict, _why = derive_verdict(disp.outcome_class, verification_ran=True)
            effect = patch_effect(disp.outcome_class, blocking=bool(blocking))
        except SandboxUnavailable as exc:
            verification = {"ran": False, "disposition": REPRODUCTION_ERROR, "reason": str(exc)}
            ev.write_json("verification/result.json", verification, role="verification-verdict")
            verdict = "ERROR"
            journal.append(
                actor=BUYER,
                event="VERIFICATION_UNAVAILABLE",
                failure_class=T.VERIFICATION,
                detail=str(exc),
            )
    else:
        verification = {"ran": False, "disposition": None, "reason": "no executable intelligence"}
        ev.write_json("verification/result.json", verification, role="verification-verdict")

    machine.move(
        "RECONCILIATION",
        "auditor recomputes from evidence",
        actor=RECONCILER,
        verification=verification,
        reconciliation={"computed_at_finalize": True},
    )
    return _finalize(
        ev=ev,
        machine=machine,
        journal=journal,
        intent=intent,
        job=job,
        profile=profile,
        patch=patch,
        registry=registry,
        primary_ref=primary_ref,
        purchase_id=purchase_id,
        outcome=outcome,
        verification=verification,
        verdict=verdict,
        patch_effect_value=effect,
        notes=[],
        reason=finality_doc["verdict"],
        window=window_label,
        in_window=in_window,
        ledger=ledger,
        sentinel_path=opts.sentinel_path,
    )


def _tx_hash_from_claims(outcome: PaidOutcome) -> str | None:
    for claim in (outcome.payment_response, outcome.telegraph_receipt):
        d = claim.decoded or {}
        for key in ("tx_hash", "txHash", "transaction", "transaction_hash"):
            v = d.get(key)
            if isinstance(v, str) and v.startswith("0x") and len(v) == 66:
                return v
    return None


def _finish_boundary(
    ev: CoordinationEvidence,
    machine: CoordinationMachine,
    journal: CoordinationJournal,
    intent: Any,
    job: Any,
    profile: TelegraphProfile,
    opts: CoordinationOptions,
    *,
    stage: str,
    reason: str,
    tried: list[dict[str, Any]],
    capability: str,
    intervention: str = T.FUNDING,
) -> CoordinationResult:
    doc = F.write_boundary(
        ev.path("autonomy_boundary.json"),
        stage=stage,
        reason=reason,
        limitation=T.IMPLEMENTATION,
        tried=tried,
        capability_required=capability,
    )
    journal.append(
        actor=ORCHESTRATOR,
        event="AUTONOMY_BOUNDARY_RECORDED",
        human_intervention=intervention,
        failure_class=T.HUMAN_DEPENDENCY,
        detail=f"stage={stage} reason={reason}",
        data={"capability_required": capability},
    )
    return _finalize(
        ev=ev,
        machine=machine,
        journal=journal,
        intent=intent,
        job=job,
        profile=profile,
        patch=None,
        registry={},
        primary_ref="",
        purchase_id=None,
        outcome=None,
        verification={"ran": False, "disposition": None, "reason": doc["reason"]},
        verdict="INCONCLUSIVE",
        patch_effect_value="NO_EFFECT",
        notes=[f"autonomy boundary at {stage}: {reason}"],
        reason=reason,
        window=event_window_label(),
    )


def _finalize(
    *,
    ev: CoordinationEvidence,
    machine: CoordinationMachine,
    journal: CoordinationJournal,
    intent: Any,
    job: Any,
    profile: TelegraphProfile,
    patch: Any,
    registry: dict[str, Any],
    primary_ref: str,
    purchase_id: str | None,
    outcome: PaidOutcome | None,
    verification: dict[str, Any] | None,
    verdict: str,
    patch_effect_value: str,
    notes: list[str],
    reason: str,
    window: str,
    slot_already_released: bool = False,
    sentinel_path: str | Path | None = None,
    in_window: bool = False,
    ledger: L.Ledger | None = None,
) -> CoordinationResult:
    if verification is not None and not (ev.path("verification/result.json")).exists():
        ev.write_json("verification/result.json", verification, role="verification-verdict")
    reconciliation = reconcile_directory(ev.dir)
    reconciliation_doc = reconciliation.as_evidence()
    if verification and verification.get("ran"):
        reconciliation_doc["local_verification"] = verification.get("disposition")
    ev.write_json("reconciliation_preview.json", reconciliation_doc, role="reconciliation-preview")

    journal.append(
        actor=RECONCILER,
        event="RECONCILIATION_COMPUTED",
        detail=f"result={reconciliation.coordination_result} mismatches={len(reconciliation.mismatches)}",
        data={"result": reconciliation.coordination_result, "reason": reconciliation.reason},
    )
    machine.move("EVIDENCE_FINALIZED", "sealing evidence bundle")

    verdict_doc = {
        "schema": "cp-coordination-verdict-v1",
        "coordination_id": intent.coordination_id,
        "job_id": job.job_id,
        "verdict": verdict,
        "verdict_is_about": "the PURCHASED INTELLIGENCE, not the patch",
        "patch_effect": patch_effect_value,
        "coordination_result": reconciliation.coordination_result,
        "reason": reason,
        "purpose": intent.purpose,
        "wrote_at": utc_now_iso(),
    }
    run_context = {
        "schema": "cp-coordination-run-context-v1",
        "coordination_id": intent.coordination_id,
        "job_id": job.job_id,
        "purpose": intent.purpose,
        "utc_now": utc_now_iso(),
        "event_window": window,
        "event_window_start_utc": EVENT_WINDOW_START.isoformat(),
        "event_window_end_utc": EVENT_WINDOW_END.isoformat(),
        "in_event_window": in_event_window(),
        "chain": profile.network,
        "testnet": profile.chain_id == 11155111,
        "git_commit": profile.provenance_commit(),
        "git_dirty": _git_dirty(str(Path(__file__).resolve().parents[1])),
        "profile_hash": profile.profile_hash(),
        "intent_hash": intent.intent_hash(),
        "buyer": intent.buyer,
        "provider": intent.provider,
        "intent": intent.intent,
        "purchase_id": purchase_id,
        "verification_target": primary_ref,
        "notes": notes,
        "honesty": {
            "testnet": True,
            "no_production_revenue": True,
            "provider_confidence_is_not_truth": True,
            "irreversibility_not_claimed": True,
        },
    }
    ev.write_json("run_context.json", run_context, role="run-context")
    if outcome is not None:
        ev.write_json(
            "provider_response_safe.json",
            {
                "status": outcome.response_status,
                "sha256": outcome.response_sha256,
                "safe_headers": outcome.safe_headers,
            },
            role="response-safe",
        )

    metrics = compute_metrics(
        ev.journal_path,
        reconciliation={"mismatches": reconciliation.mismatches},
    )
    metrics_doc = metrics.as_evidence()
    metrics_doc["coordination_result"] = reconciliation.coordination_result
    ev.write_json("autonomy_metrics.json", metrics_doc, role="metrics")

    # The sentinel is written ONLY by a QUALIFYING run that ran inside the event
    # window and whose payment is confirmed under policy — whether this run
    # observed the settlement, or an earlier attempt's durable ledger row already
    # says SETTLED/CONSUMED. A validation run never touches this file.
    sentinel_written = False
    settlement: tuple[str, str] | None = None
    if intent.purpose == QUALIFYING and in_window:
        if reconciliation.payment_status == "CONFIRMED":
            settlement = ("CONFIRMED", "observed")
        elif slot_already_released and ledger is not None and purchase_id:
            rec = ledger.purchase(purchase_id)
            if rec is not None and rec.state in (L.SETTLED, L.CONSUMED):
                settlement = ("CONFIRMED", "durable_ledger")

    sentinel_target = sentinel_path or SENTINEL
    sentinel_doc: dict[str, Any] | None = None
    if settlement is not None:
        sentinel_doc = {
            "schema": S.SCHEMA_V2,
            "run_class": "QUALIFYING",
            "acquisition_epoch": intent.epoch,
            "event_window_start": EVENT_WINDOW_START.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "event_window_end": EVENT_WINDOW_END.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "completed_at": utc_now_iso(),
            "event_window_validated": True,
            "coordination_id": intent.coordination_id,
            "job_id": job.job_id,
            "intent_hash": intent.intent_hash(),
            "purchase_id": purchase_id,
            "purchase_count": 1,
            "settlement": settlement[0],
            "settlement_source": settlement[1],
            "slot_already_released_in_earlier_attempt": slot_already_released,
            "coordination_result": reconciliation.coordination_result,
            "verdict": verdict,
            "evidence_dir": str(ev.dir.resolve()),
            "git_commit": profile.provenance_commit(),
            "manifest_sha256": None,  # filled after the evidence bundle is sealed
        }
        _write_sentinel(sentinel_target, sentinel_doc)
        sentinel_written = True
        journal.append(
            actor=ORCHESTRATOR,
            event="SENTINEL_WRITTEN",
            detail=f"{sentinel_target}",
            data={"epoch": intent.epoch, "settlement_source": settlement[1]},
        )

    manifest = ev.finalize(verdict_doc=verdict_doc, reconciliation=reconciliation_doc)
    if sentinel_written and sentinel_doc is not None:
        # Re-seal the marker with the bundle digest. Written before finalize (so a
        # crash cannot lose the slot) and rewritten atomically after (so the
        # predicate has the manifest to reconcile against).
        sentinel_doc["manifest_sha256"] = manifest.get("manifest_sha256")
        _write_sentinel(sentinel_target, sentinel_doc)
    return CoordinationResult(
        coordination_id=intent.coordination_id,
        directory=ev.dir,
        state=machine.state,
        result=reconciliation.coordination_result,
        verdict=verdict,
        patch_effect=patch_effect_value,
        purchase_id=purchase_id,
        manifest=manifest,
        metrics=metrics_doc,
        notes=notes + ([f"sentinel written: {sentinel_target}"] if sentinel_written else []),
    )
