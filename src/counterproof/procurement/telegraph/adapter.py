"""Telegraph live adapter (Phase 2).

``run_until_gate()`` performs the whole unpaid flow — discover, build the real
request, obtain the real HTTP 402, parse it, validate against the spend policy —
and STOPS. With ``max_total_usdc=0`` it stops at PAYMENT_AUTHORIZATION_REQUIRED.
It never signs, never pays, and never auto-retries a payment-bearing request.

The paid path (``execute_paid``) takes an injected payer callable (a signer that
does not exist in Phase 2) and is guarded at-most-once. It builds the delivery
binding from the captured response; it does not itself sign or move funds.
"""

from __future__ import annotations

import json
import subprocess
from collections.abc import Callable
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Any

from counterproof.identity.run import new_run_id, utc_now_iso
from counterproof.procurement.telegraph import binding as binding_mod
from counterproof.procurement.telegraph.challenge import (
    ChallengeError,
    X402Challenge,
    parse_payment_required,
)
from counterproof.procurement.telegraph.discovery import (
    DiscoveryError,
    DiscoverySnapshot,
    discover,
    select_miner,
)
from counterproof.procurement.telegraph.http import HttpClient, HttpResponse, UrllibHttpClient
from counterproof.procurement.telegraph.mapping import build_chat_request
from counterproof.procurement.telegraph.service import build_native_request
from counterproof.procurement.telegraph.spend_policy import (
    AUTHORIZED,
    PAYMENT_AUTHORIZATION_REQUIRED,
    REJECTED,
    SpendDecision,
    SpendPolicy,
)

# gate statuses
STATUS_PAYMENT_AUTH_REQUIRED = PAYMENT_AUTHORIZATION_REQUIRED
STATUS_REJECTED = REJECTED
STATUS_AUTHORIZED_NO_SIGNER = "AUTHORIZED_NO_SIGNER"  # policy says ok, but Phase 2 has no signer
STATUS_DISCOVERY_FAILED = "DISCOVERY_FAILED"
STATUS_PROTOCOL_ERROR = "PROTOCOL_ERROR"

OBSERVED = {
    "node_url": "https://devnode.telegraphprotocol.com",
    "miner_id": "901",
    "network": "eip155:84532",
    "asset": "0x036CbD53842c5426634e7929541eC2318f3dCF7e",
    "pay_to": "0x5a2324aA18613FAD4e44bDF0d6c73Ec1f6D87ff8",
}


class PaymentNotAuthorized(RuntimeError):
    pass


class PaymentAlreadyMade(RuntimeError):
    pass


@dataclass
class GateResult:
    status: str
    node_url: str
    miner_id: str
    resource_url: str | None
    discovery: DiscoverySnapshot | None
    miner: dict[str, Any] | None
    http_status: int | None
    challenge: X402Challenge | None
    decision: SpendDecision | None
    request_bytes: bytes | None
    response_headers: list[tuple[str, str]] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)


def default_engine_spend_policy(
    *,
    node_url: str = OBSERVED["node_url"],
    max_total_usdc: Decimal | str | float = Decimal(0),
) -> SpendPolicy:
    """Spend policy for ENGINE-routed requests (/engine/v1/ask). Same pinned
    network/asset/payTo as DIRECT (observed identical); only the resource differs."""
    return SpendPolicy(
        selected_miner_id="ENGINE",
        expected_network=OBSERVED["network"],
        expected_asset=OBSERVED["asset"],
        expected_pay_to=OBSERVED["pay_to"],
        intended_resource_url=f"{node_url.rstrip('/')}/engine/v1/ask",
        max_total_usdc=Decimal(str(max_total_usdc)),
    )


def default_spend_policy(
    *,
    node_url: str = OBSERVED["node_url"],
    miner_id: str = OBSERVED["miner_id"],
    resource_url: str | None = None,
    max_total_usdc: Decimal | str | float = Decimal(0),
) -> SpendPolicy:
    res = resource_url or f"{node_url.rstrip('/')}/miner-dispatcher/v1/{miner_id}/chat"
    return SpendPolicy(
        selected_miner_id=miner_id,
        expected_network=OBSERVED["network"],
        expected_asset=OBSERVED["asset"],
        expected_pay_to=OBSERVED["pay_to"],
        intended_resource_url=res,
        max_total_usdc=Decimal(str(max_total_usdc)),
    )


def _git_commit() -> str:
    try:
        out = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, timeout=5)
        return out.stdout.decode().strip() if out.returncode == 0 else "unknown"
    except Exception:
        return "unknown"


def _resource_url(node_url: str, miner_id: str, miner: dict[str, Any]) -> str:
    base = f"{node_url.rstrip('/')}/miner-dispatcher/v1/{miner_id}"
    for ep in miner.get("endpoints", []):
        if str(ep.get("method", "")).upper() == "POST":
            return base + str(ep.get("path", "/chat"))
    return base + "/chat"


class TelegraphProcurement:
    name = "telegraph-live"

    def __init__(
        self,
        *,
        node_url: str,
        miner_id: str,
        spend_policy: SpendPolicy,
        prompt: str,
        http: HttpClient | None = None,
        max_tokens: int = 256,
        native_mapper: str | None = None,
        intent_argument: str | None = None,
    ) -> None:
        self.node_url = node_url.rstrip("/")
        self.miner_id = str(miner_id)
        self.spend_policy = spend_policy
        self.prompt = prompt
        self.max_tokens = max_tokens
        self.native_mapper = native_mapper
        self.intent_argument = intent_argument
        self.http: HttpClient = http or UrllibHttpClient()
        self.run_id = new_run_id()
        self._paid = False

    def request_body(self) -> bytes:
        """The unpaid request body sent to the provider.

        With a known route mapping the provider's *native* contract is used, so an
        unpaid dry run exercises the same bytes the paid path will send -- including
        the intent argument, which for a direct route lives in the payload rather
        than in a flag. Without a mapping the historical miner-901 chat shape is
        kept, so existing callers behave exactly as before.
        """
        if self.native_mapper:
            _, _, payload = build_native_request(
                self.native_mapper, self.prompt, intent_argument=self.intent_argument
            )
            return json.dumps(payload).encode("utf-8")
        return json.dumps(build_chat_request(self.prompt, max_tokens=self.max_tokens)).encode(
            "utf-8"
        )

    def run_until_gate(self, *, timeout: float = 30.0) -> GateResult:
        # ---- discovery
        try:
            snap = discover(self.node_url, self.http, timeout=timeout)
            miner = select_miner(snap, self.miner_id)
        except DiscoveryError as exc:
            return GateResult(
                status=STATUS_DISCOVERY_FAILED,
                node_url=self.node_url,
                miner_id=self.miner_id,
                resource_url=None,
                discovery=None,
                miner=None,
                http_status=None,
                challenge=None,
                decision=None,
                request_bytes=None,
                reasons=[str(exc)],
            )

        resource_url = _resource_url(self.node_url, self.miner_id, miner)
        request_bytes = self.request_body()

        # ---- unpaid request (NO payment header)
        resp = self.http.request(
            "POST",
            resource_url,
            headers={"Content-Type": "application/json"},
            body=request_bytes,
            timeout=timeout,
        )
        if resp.status != 402:
            return GateResult(
                status=STATUS_PROTOCOL_ERROR,
                node_url=self.node_url,
                miner_id=self.miner_id,
                resource_url=resource_url,
                discovery=snap,
                miner=miner,
                http_status=resp.status,
                challenge=None,
                decision=None,
                request_bytes=request_bytes,
                response_headers=resp.headers,
                reasons=[f"expected HTTP 402 from unpaid request, got {resp.status}"],
            )

        # ---- parse the x402 challenge
        try:
            challenge = parse_payment_required(resp.header("payment-required"))
        except ChallengeError as exc:
            return GateResult(
                status=STATUS_PROTOCOL_ERROR,
                node_url=self.node_url,
                miner_id=self.miner_id,
                resource_url=resource_url,
                discovery=snap,
                miner=miner,
                http_status=resp.status,
                challenge=None,
                decision=None,
                request_bytes=request_bytes,
                response_headers=resp.headers,
                reasons=[f"malformed 402 challenge: {exc}"],
            )

        # ---- spend policy (STOP here; no signer exists)
        decision = self.spend_policy.authorize(challenge, self.miner_id, resource_url)
        if decision.status == REJECTED:
            status = STATUS_REJECTED
        elif decision.status == AUTHORIZED:
            status = STATUS_AUTHORIZED_NO_SIGNER  # Phase 2 never pays, even when authorized
        else:
            status = STATUS_PAYMENT_AUTH_REQUIRED

        return GateResult(
            status=status,
            node_url=self.node_url,
            miner_id=self.miner_id,
            resource_url=resource_url,
            discovery=snap,
            miner=miner,
            http_status=resp.status,
            challenge=challenge,
            decision=decision,
            request_bytes=request_bytes,
            response_headers=resp.headers,
            reasons=list(decision.reasons),
        )

    def run_engine_until_gate(
        self, *, query: str, intent: str, timeout: float = 30.0
    ) -> GateResult:
        """ENGINE routing: express a falsification intent to /engine/v1/ask, reach the
        402, validate against the spend policy, and STOP. No miner discovery; no signer.
        """
        from counterproof.procurement.telegraph.routing import engine_request

        routed = engine_request(self.node_url, query, intent, max_tokens=self.max_tokens)
        resp = self.http.request(
            "POST",
            routed.resource_url,
            headers={"Content-Type": "application/json"},
            body=routed.request_bytes,
            timeout=timeout,
        )
        if resp.status != 402:
            return GateResult(
                status=STATUS_PROTOCOL_ERROR,
                node_url=self.node_url,
                miner_id="ENGINE",
                resource_url=routed.resource_url,
                discovery=None,
                miner=None,
                http_status=resp.status,
                challenge=None,
                decision=None,
                request_bytes=routed.request_bytes,
                response_headers=resp.headers,
                reasons=[f"expected HTTP 402 from unpaid engine request, got {resp.status}"],
            )
        try:
            challenge = parse_payment_required(resp.header("payment-required"))
        except ChallengeError as exc:
            return GateResult(
                status=STATUS_PROTOCOL_ERROR,
                node_url=self.node_url,
                miner_id="ENGINE",
                resource_url=routed.resource_url,
                discovery=None,
                miner=None,
                http_status=resp.status,
                challenge=None,
                decision=None,
                request_bytes=routed.request_bytes,
                response_headers=resp.headers,
                reasons=[f"malformed engine 402 challenge: {exc}"],
            )
        decision = self.spend_policy.authorize(challenge, "ENGINE", routed.resource_url)
        if decision.status == REJECTED:
            status = STATUS_REJECTED
        elif decision.status == AUTHORIZED:
            status = STATUS_AUTHORIZED_NO_SIGNER
        else:
            status = STATUS_PAYMENT_AUTH_REQUIRED
        return GateResult(
            status=status,
            node_url=self.node_url,
            miner_id="ENGINE",
            resource_url=routed.resource_url,
            discovery=None,
            miner={"routing": routed.descriptor},
            http_status=resp.status,
            challenge=challenge,
            decision=decision,
            request_bytes=routed.request_bytes,
            response_headers=resp.headers,
            reasons=list(decision.reasons),
        )

    def execute_paid(
        self,
        gate: GateResult,
        payer: Callable[[bytes, SpendDecision], HttpResponse],
    ) -> dict[str, Any]:
        """Perform the one authorized paid retry via an injected payer, at most once.

        ``payer`` is the signer/settlement callable. None exists in Phase 2, so this
        is never reached live; tests inject a fake payer to exercise capture + the
        at-most-once guard with money mocked. There is NO automatic retry.
        """
        if gate.decision is None or gate.decision.status != AUTHORIZED:
            raise PaymentNotAuthorized(f"payment not authorized (status={gate.status})")
        if self._paid:
            raise PaymentAlreadyMade("a payment has already been made this run; no second payment")
        self._paid = True

        assert gate.request_bytes is not None and gate.challenge is not None
        resp = payer(gate.request_bytes, gate.decision)  # single-shot; caller must not retry
        delivery = binding_mod.build_delivery_binding(
            run_id=self.run_id,
            git_commit=_git_commit(),
            captured_at=utc_now_iso(),
            miner_id=self.miner_id,
            node_url=self.node_url,
            resource_url=gate.resource_url or "",
            request_bytes=gate.request_bytes,
            response_status=resp.status,
            response_headers=resp.headers,
            response_bytes=resp.body,
            challenge=gate.challenge,
            decision=gate.decision,
        )
        return {
            "response_status": resp.status,
            "delivery_binding": delivery,
            "response_bytes": resp.body,
        }


def write_evidence(out_dir: str | Path, gate: GateResult, policy: SpendPolicy) -> dict[str, str]:
    """Write a dry-run evidence package. Returns a manifest of written files."""
    from counterproof.evidence.hashing import hash_bytes

    d = Path(out_dir)
    d.mkdir(parents=True, exist_ok=True)
    written: dict[str, str] = {}

    def put(name: str, data: bytes) -> None:
        (d / name).write_bytes(data)
        written[name] = hash_bytes(data)

    context = {
        "schema": "cp-telegraph-dryrun-1",
        "captured_at": utc_now_iso(),
        "git_commit": _git_commit(),
        "node_url": gate.node_url,
        "miner_id": gate.miner_id,
        "resource_url": gate.resource_url,
        "gate_status": gate.status,
        "http_status": gate.http_status,
        "reasons": gate.reasons,
        "spend_policy": policy.to_json(),
        "discovery": (
            {
                "url": gate.discovery.url,
                "http_status": gate.discovery.http_status,
                "miner_count": gate.discovery.count,
                "snapshot_hash": gate.discovery.snapshot_hash,
            }
            if gate.discovery
            else None
        ),
        "decision": (
            {
                "status": gate.decision.status,
                "authorized": gate.decision.authorized,
                "amount_base_units": gate.decision.amount_base_units,
                "ceiling_base_units": gate.decision.ceiling_base_units,
                "reasons": gate.decision.reasons,
            }
            if gate.decision
            else None
        ),
        "payment_made": False,
        "signer_present": False,
    }
    put("DRYRUN.json", json.dumps(context, indent=2, sort_keys=True).encode())
    if gate.request_bytes is not None:
        put("unpaid-request.json", gate.request_bytes)
    if gate.challenge is not None:
        chal = {
            "x402_version": gate.challenge.x402_version,
            "error": gate.challenge.error,
            "resource_url": gate.challenge.resource_url,
            "accepts": [
                {
                    "scheme": a.scheme,
                    "network": a.network,
                    "asset": a.asset,
                    "amount": a.amount,
                    "payTo": a.pay_to,
                    "extra": a.extra,
                    "maxTimeoutSeconds": a.max_timeout_seconds,
                }
                for a in gate.challenge.accepts
            ],
        }
        put("challenge.decoded.json", json.dumps(chal, indent=2, sort_keys=True).encode())
    safe_hdrs = {
        k.lower(): v
        for k, v in gate.response_headers
        if k.lower() in binding_mod.SAFE_RESPONSE_HEADERS
    }
    put("response-402.headers.json", json.dumps(safe_hdrs, indent=2, sort_keys=True).encode())
    return written
