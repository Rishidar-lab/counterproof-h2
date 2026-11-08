"""Telegraph purchase service: selection -> request -> 402 -> validate -> sign -> ONE send.

This is the module the rest of Counterproof talks to when it wants to *buy*
intelligence. It is deliberately explicit about three separate things that are
easy to conflate:

* **selection** — which live provider, chosen deterministically, recorded;
* **validation** — does the quote match the pinned profile, exactly;
* **release** — the single irreversible submission, gated by durable ledger state.

Nothing signs twice. Nothing retries. Nothing adopts a drifted value from a
challenge: a mismatch is a STOP with a reason, because a silently updated payee or
token is a much worse failure than a refused purchase.
"""

from __future__ import annotations

import json
import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any

from counterproof.evidence.hashing import hash_bytes
from counterproof.identity.run import utc_now_iso
from counterproof.procurement.telegraph import ledger as L
from counterproof.procurement.telegraph.challenge import (
    Accept,
    X402Challenge,
    parse_payment_required,
)
from counterproof.procurement.telegraph.config import TelegraphProfile
from counterproof.procurement.telegraph.discovery import DiscoverySnapshot, discover
from counterproof.procurement.telegraph.http import HttpClient
from counterproof.procurement.telegraph.paid import PaidOutcome, send_paid_once

# --------------------------------------------------------------- selection

SUPPORTED_MAPPERS = ("verity_intent_v1", "chat_v1")


class SelectionError(RuntimeError):
    pass


class ValidationError(RuntimeError):
    pass


class ReleaseError(RuntimeError):
    pass


@dataclass(frozen=True)
class ProviderView:
    provider_id: str
    name: str
    slug: str
    price_atomic: int | None
    intents: tuple[str, ...]
    endpoint_paths: tuple[str, ...]
    protocol: str

    @classmethod
    def from_catalogue(cls, m: dict[str, Any]) -> ProviderView:
        price = m.get("min_price_usdc")
        return cls(
            provider_id=str(m.get("id")),
            name=str(m.get("name", "")),
            slug=str(m.get("slug", "")),
            price_atomic=int(price)
            if isinstance(price, int | str) and str(price).isdigit()
            else None,
            intents=tuple(str(i) for i in (m.get("supported_intents") or [])),
            endpoint_paths=tuple(str(e.get("path", "")) for e in (m.get("endpoints") or [])),
            protocol=str(m.get("protocol", "")),
        )

    def as_evidence(self) -> dict[str, Any]:
        return {
            "provider_id": self.provider_id,
            "name": self.name,
            "slug": self.slug,
            "advertised_price_atomic": self.price_atomic,
            "protocol": self.protocol,
            "endpoint_paths": list(self.endpoint_paths),
        }


@dataclass(frozen=True)
class Selection:
    intent: str
    provider: ProviderView
    mapper: str
    endpoint: str
    considered: tuple[dict[str, Any], ...]
    discovery_sha256: str
    discovery_url: str
    discovery_http_status: int
    catalogue_count: int
    selected_at: str

    def as_evidence(self) -> dict[str, Any]:
        return {
            "schema": "cp-selection-v1",
            "intent": self.intent,
            "provider": self.provider.as_evidence(),
            "mapper": self.mapper,
            "endpoint": self.endpoint,
            "discovery": {
                "url": self.discovery_url,
                "http_status": self.discovery_http_status,
                "catalogue_count": self.catalogue_count,
                "catalogue_sha256": self.discovery_sha256,
            },
            "considered": list(self.considered),
            "selected_at": self.selected_at,
            "note": "Provider selection is an acquisition decision; it confers no truth value.",
        }


def select_provider(
    profile: TelegraphProfile,
    snapshot: DiscoverySnapshot,
    *,
    intent: str,
    provider_pin: str | None = None,
) -> Selection:
    """Deterministic, explicit, recorded selection. Never a silent fallback."""
    catalogue = snapshot.miners()
    providers = [ProviderView.from_catalogue(m) for m in catalogue]

    def mapped(p: ProviderView) -> bool:
        m = profile.mapper_for(p.provider_id)
        return bool(m and m.mapper in SUPPORTED_MAPPERS)

    supported = [p for p in providers if intent in p.intents and mapped(p)]
    if provider_pin:
        pinned = [p for p in supported if p.provider_id == str(provider_pin)]
        if not pinned:
            raise SelectionError(
                f"pinned provider {provider_pin!r} is not an active {intent} provider with a "
                f"mapped route (candidates: {[p.provider_id for p in supported][:8]})"
            )
        chosen = pinned[0]
        reason = "operator pin"
    else:
        if not supported:
            raise SelectionError(
                f"no active provider supports {intent} with a pinned route mapping"
            )
        priority = {str(x): i for i, x in enumerate(profile.provider_priority)}
        supported.sort(
            key=lambda p: (
                priority.get(p.provider_id, 10_000),
                p.price_atomic if p.price_atomic is not None else 10**18,
                p.provider_id,
            )
        )
        chosen = supported[0]
        reason = "profile priority, then advertised price, then provider id"

    mapping = profile.mapper_for(chosen.provider_id)
    assert mapping is not None
    considered = [
        {
            "provider_id": p.provider_id,
            "intent_supported": intent in p.intents,
            "mapped": mapped(p),
            "advertised_price_atomic": p.price_atomic,
        }
        for p in sorted(providers, key=lambda x: x.provider_id)
        if intent in p.intents
    ]
    return Selection(
        intent=intent,
        provider=chosen,
        mapper=mapping.mapper,
        endpoint=mapping.endpoint,
        considered=tuple(considered),
        discovery_sha256=snapshot.snapshot_hash,
        discovery_url=snapshot.url,
        discovery_http_status=snapshot.http_status,
        catalogue_count=snapshot.count,
        selected_at=utc_now_iso() + f" ({reason})",
    )


# ------------------------------------------------------------------ request

BRIEF_HEADER = "COUNTERPROOF SECURITY REVIEW REQUEST"


def build_brief(
    *,
    repository: str,
    patch_text: str,
    base_files: dict[str, str],
    head_files: dict[str, str],
    property_ref: str,
    property_statement: str,
    max_chars: int = 6000,
) -> str:
    """The bounded, deterministic brief sent to the provider.

    It states the *output contract* explicitly, so the returned intelligence can be
    executed rather than merely read.
    """
    parts = [
        BRIEF_HEADER,
        "",
        "Review this change for ONE security-relevant regression, then return it as an",
        "executable counterexample.",
        "",
        "OUTPUT CONTRACT:",
        "Return exactly ONE fenced python code block containing exactly one pytest",
        "function. The block is written to a file next to the sources and executed with",
        "pytest against two snapshots (BASE = before, HEAD = after). The test must PASS",
        "against BASE and FAIL against HEAD when the regression is real. Import the",
        "module by its plain name. Do not use the network, fixtures, or conftest.",
        f"Name the registered property in a comment: {property_ref}\n",
        f"Repository: {repository}",
        "",
        f"Registered blocking property {property_ref}: {property_statement}",
        "",
        "--- BEGIN DIFF ---",
        patch_text.strip(),
        "--- END DIFF ---",
        "",
    ]
    for name, src in base_files.items():
        parts += [f"--- BASE {name} ---", src.rstrip(), f"--- END BASE {name} ---", ""]
    for name, src in head_files.items():
        parts += [f"--- HEAD {name} ---", src.rstrip(), f"--- END HEAD {name} ---", ""]
    text = "\n".join(parts)
    if len(text) > max_chars:
        text = text[:max_chars] + "\n[truncated by counterproof]\n"
    return text


def transmitted_intent(intent_argument: str | None, bound_intent: str) -> str:
    """The intent string actually placed in a provider's native payload.

    A route may pin an explicit ``intent_argument`` in the profile; that wins.
    Otherwise the intent Counterproof *bound* is transmitted, so the bytes on the wire
    say what the selection and the entry claim they say. The hardcoded
    ``SECURITY_REVIEW`` default is what produced the recorded four-layer
    intent/provider divergence.
    """
    if intent_argument:
        return intent_argument
    return bound_intent


def build_native_request(
    mapper: str, prompt: str, *, intent_argument: str | None = None
) -> tuple[str, str, dict[str, Any]]:
    """Return (method, endpoint_path, payload) for the provider's native contract."""
    if mapper == "verity_intent_v1":
        return (
            "POST",
            "/v1/intent",
            {"intent": intent_argument or "SECURITY_REVIEW", "input": {"code": prompt}},
        )
    if mapper == "chat_v1":
        return (
            "POST",
            "/chat",
            {"messages": [{"role": "user", "content": prompt}], "max_tokens": 768, "stream": False},
        )
    raise SelectionError(f"unknown mapper {mapper!r}")


def engine_request(
    profile: TelegraphProfile, provider_id: str, method: str, endpoint: str, payload: dict[str, Any]
) -> tuple[str, bytes]:
    """Wrap a native request in the funded Engine direct-ask envelope."""
    url = profile.engine_ask_url(provider_id)
    body = json.dumps({"method": method, "endpoint": endpoint, "payload": payload}).encode("utf-8")
    return url, body


# --------------------------------------------------------------- validation


@dataclass(frozen=True)
class Quote:
    accept: Accept
    amount_atomic: int
    challenge: X402Challenge
    raw_header_b64: str
    header_sha256: str
    decoded_sha256: str
    observed_monotonic: float
    observed_at: str
    deadline_monotonic: float
    reasons: tuple[str, ...] = ()


def _resource_matches(intended: str, observed: str | None) -> bool:
    """The engine reports the *inner* path (``/v1/ask/<id>``) in resource.url.

    Accept either the exact URL we requested or that inner path — nothing else.
    """
    if observed is None:
        return True  # absent resource: recorded, not fatal (documented)
    if observed == intended:
        return True
    if observed.startswith("/") and intended.endswith(observed):
        return True
    return False


def validate_quote(
    profile: TelegraphProfile,
    challenge: X402Challenge,
    *,
    intended_url: str,
    observed_monotonic: float,
) -> Quote:
    """Strict validation against the profile PIN. Any mismatch is a STOP."""
    reasons: list[str] = []
    accepts = challenge.accept_for_network(profile.network, scheme="exact", require_asset=True)
    if accepts is None:
        raise ValidationError(
            f"no supported 'exact' accept for {profile.network} "
            f"(offered: {[(a.scheme, a.network) for a in challenge.accepts]})"
        )
    a = accepts
    if a.asset.lower() != profile.token_address.lower():
        raise ValidationError(f"token mismatch: {a.asset} != {profile.token_address} (profile pin)")
    if a.pay_to.lower() != profile.pay_to.lower():
        raise ValidationError(
            f"payee mismatch: {a.pay_to} != {profile.pay_to} — profile pin drifted; STOP "
            "(never adopt a new payee silently)"
        )
    if not a.amount.isdigit() or int(a.amount) <= 0:
        raise ValidationError(f"non-canonical amount {a.amount!r}")
    amount = int(a.amount)
    if amount > profile.per_call_cap_atomic():
        raise ValidationError(
            f"amount {amount} exceeds per-call cap {profile.per_call_cap_atomic()}"
        )
    name = str(a.extra.get("name", ""))
    version = str(a.extra.get("version", ""))
    if name != profile.domain_name:
        raise ValidationError(f"EIP-712 domain name {name!r} != pinned {profile.domain_name!r}")
    if version != profile.domain_version:
        raise ValidationError(
            f"EIP-712 domain version {version!r} != pinned {profile.domain_version!r}"
        )
    if a.max_timeout_seconds is None or a.max_timeout_seconds <= 0:
        raise ValidationError("missing/invalid maxTimeoutSeconds")
    if not _resource_matches(intended_url, challenge.resource_url):
        raise ValidationError(
            f"resource mismatch: challenge {challenge.resource_url!r} != intended {intended_url!r}"
        )
    if challenge.x402_version != 2:
        raise ValidationError(f"unsupported x402Version {challenge.x402_version}")

    ttl = min(profile.challenge_ttl_seconds, int(a.max_timeout_seconds))
    return Quote(
        accept=a,
        amount_atomic=amount,
        challenge=challenge,
        raw_header_b64="",
        header_sha256="",
        decoded_sha256="",
        observed_monotonic=observed_monotonic,
        observed_at=utc_now_iso(),
        deadline_monotonic=observed_monotonic + ttl,
        reasons=tuple(reasons),
    )


def remaining_seconds(quote: Quote, now_monotonic: float | None = None) -> float:
    return quote.deadline_monotonic - (
        now_monotonic if now_monotonic is not None else time.monotonic()
    )


# ------------------------------------------------------------------ prepare


@dataclass
class PreparedPurchase:
    profile: TelegraphProfile
    selection: Selection
    purchase_id: str
    method: str
    url: str
    headers: dict[str, str]
    body: bytes
    request_fingerprint: str
    quote: Quote
    challenge_raw_b64: str
    challenge_decoded: bytes
    prepared_payment: Any  # payer.PreparedPayment (kept opaque here)
    taken_at_monotonic: float
    may_send: bool = True
    notes: list[str] = field(default_factory=list)

    def as_evidence(self) -> dict[str, Any]:
        return {
            "purchase_id": self.purchase_id,
            "method": self.method,
            "url": self.url,
            "body_sha256": hash_bytes(self.body),
            "body_size": len(self.body),
            "request_fingerprint": self.request_fingerprint,
            "amount_atomic": self.quote.amount_atomic,
            "network": self.profile.network,
            "token": self.profile.token_address,
            "payee": self.profile.pay_to,
            "signer": self.prepared_payment.signer_address,
            "signing_lifetime_seconds": self.prepared_payment.safe_metadata.get("valid_before", 0),
            "may_send": self.may_send,
            "notes": list(self.notes),
        }


def prepare_purchase(
    *,
    profile: TelegraphProfile,
    ledger: L.Ledger,
    http: HttpClient,
    payer: Any,
    purchase_id: str,
    intent: str,
    prompt: str,
    provider_pin: str | None = None,
    timeout: float = 30.0,
    machine: Any | None = None,
    may_send: bool = True,
) -> PreparedPurchase:
    """Discover, request, validate, reserve budget, allocate nonce and sign.

    Ledger transitions: UNINITIALIZED -> DISCOVERED -> CHALLENGE_RECEIVED ->
    CHALLENGE_VALIDATED -> AUTHORIZATION_CREATED. No HTTP submission happens here.

    ``may_send=False`` means a previous cycle on this slot already released an
    authorization: this cycle re-validates and re-signs for evidence but does not
    submit again (the durable at-most-once rule).
    """
    existing = ledger.purchase(purchase_id)
    attempted = existing is not None and existing.attempt_id is not None
    restart = existing is not None and existing.state != L.UNINITIALIZED

    # 1. discovery (bounded, hashed, recorded)
    try:
        snapshot = discover(profile.node_origin(), http, timeout=timeout)
    except Exception as exc:
        ledger.transition(purchase_id, L.FAILED_FINAL, f"DISCOVERY_FAILED: {exc}")
        raise
    ledger.transition(
        purchase_id,
        L.DISCOVERED,
        ("CYCLE_RESTART: " if restart else "") + "DISCOVERY_CAPTURED",
        cycle_restart=restart,
        allow_post_attempt=attempted,
        fields={"request_fingerprint": None},
    )
    selection = select_provider(profile, snapshot, intent=intent, provider_pin=provider_pin)
    if machine is not None:
        from counterproof.job import state as J

        machine.move(
            J.PROVIDER_SELECTED,
            f"provider {selection.provider.provider_id} selected for {intent} "
            f"(mapper {selection.mapper})",
        )
    mapping = profile.mapper_for(selection.provider.provider_id)
    assert mapping is not None
    native = build_native_request(
        selection.mapper,
        prompt,
        intent_argument=transmitted_intent(mapping.intent_argument, intent),
    )
    url, body = engine_request(profile, selection.provider.provider_id, *native)
    headers = {"Content-Type": "application/json", "Accept": "application/json"}
    rf = L.request_fingerprint(
        purchase_id=purchase_id,
        method="POST",
        url=url,
        headers=[[k.lower(), v] for k, v in sorted(headers.items())],
        body=body,
    )

    # 2. ONE unsigned request -> expect exactly one 402 challenge
    resp = http.request("POST", url, headers=headers, body=body, timeout=timeout)
    if resp.status != 402:
        ledger.transition(purchase_id, L.FAILED_FINAL, f"UNEXPECTED_STATUS_{resp.status}")
        raise ValidationError(f"expected HTTP 402 from the unsigned request, got {resp.status}")
    header_val = resp.header("payment-required")
    try:
        challenge = parse_payment_required(header_val)
    except Exception as exc:
        ledger.transition(purchase_id, L.FAILED_FINAL, f"MALFORMED_CHALLENGE: {exc}")
        raise
    observed_monotonic = time.monotonic()
    if machine is not None:
        from counterproof.job import state as J

        machine.move(J.PAYMENT_REQUIRED, f"402 captured; quote {header_val and 'present'}")
    ledger.transition(
        purchase_id,
        L.CHALLENGE_RECEIVED,
        "402_CAPTURED",
        fields={
            "request_fingerprint": rf,
            "challenge_fingerprint": hash_bytes((header_val or "").encode()),
            "resource_url": url,
            "provider": selection.provider.provider_id,
            "intent": selection.intent,
            "route": selection.mapper,
        },
    )

    # 3. strict validation against the pin, then atomic reservation of budget
    quote = validate_quote(
        profile, challenge, intended_url=url, observed_monotonic=observed_monotonic
    )
    ledger.transition(
        purchase_id,
        L.CHALLENGE_VALIDATED,
        "CHALLENGE_VALIDATED",
        fields={
            "amount_atomic": str(quote.amount_atomic),
            "token": profile.token_address,
            "payee": profile.pay_to,
        },
    )
    ledger.reserve(purchase_id, quote.amount_atomic)

    # 4. sign exactly the approved quote; persist the nonce BEFORE releasing it
    prepared = payer.prepare(
        challenge=challenge,
        decision=_decision_from_quote(quote),
        request_bytes=body,
        run_id=purchase_id,
        git_commit=profile.provenance_commit(),
        expected_chain_id=profile.chain_id,
        expected_asset=profile.token_address,
        expected_domain=(profile.domain_name, profile.domain_version),
    )
    nonce_hex = "0x" + str(prepared.safe_metadata["nonce_hex"]).removeprefix("0x")
    ledger.allocate_nonce(
        chain=profile.network,
        token=profile.token_address,
        authorizer=prepared.signer_address,
        nonce=nonce_hex,
        purchase_id=purchase_id,
    )
    ledger.transition(
        purchase_id,
        L.AUTHORIZATION_CREATED,
        "SIGNATURE_LOCALLY_VERIFIED",
        fields={
            "authorization_fingerprint": prepared.safe_metadata["signed_authorization_digest"],
            "valid_after": prepared.safe_metadata["valid_after"],
            "valid_before": prepared.safe_metadata["valid_before"],
        },
    )
    if machine is not None:
        from counterproof.job import state as J

        machine.move(
            J.PAYMENT_AUTHORIZED,
            f"EIP-3009 authorization signed and locally recovered ({prepared.signer_address})",
        )
    return PreparedPurchase(
        profile=profile,
        selection=selection,
        purchase_id=purchase_id,
        method="POST",
        url=url,
        headers=headers,
        body=body,
        request_fingerprint=rf,
        quote=quote,
        challenge_raw_b64=header_val or "",
        challenge_decoded=json.dumps(
            {
                "x402Version": challenge.x402_version,
                "error": challenge.error,
                "resource": challenge.resource,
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
                    for a in challenge.accepts
                ],
            },
            indent=2,
            sort_keys=True,
        ).encode(),
        prepared_payment=prepared,
        taken_at_monotonic=observed_monotonic,
        may_send=may_send and not attempted,
    )


def _decision_from_quote(quote: Quote) -> Any:
    """Adapt a Quote to the legacy ``SpendDecision`` shape the payer expects."""
    from counterproof.procurement.telegraph.spend_policy import AUTHORIZED, SpendDecision

    return SpendDecision(
        status=AUTHORIZED,
        authorized=True,
        selected=quote.accept,
        amount_base_units=quote.amount_atomic,
        ceiling_base_units=quote.amount_atomic,
        reasons=[],
    )


# ------------------------------------------------------------------ release


@dataclass
class ReleaseResult:
    outcome: PaidOutcome
    attempt_committed: bool
    remaining_before_send: float
    notes: list[str] = field(default_factory=list)


def release_purchase(
    *,
    ledger: L.Ledger,
    prepared: PreparedPurchase,
    http: HttpClient,
    now_monotonic: Callable[[], float] = time.monotonic,
) -> ReleaseResult:
    """Commit the durable attempt, then make exactly ONE paid submission."""
    notes: list[str] = []
    remaining = remaining_seconds(prepared.quote, now_monotonic())
    if remaining < prepared.profile.min_remaining_seconds:
        ledger.transition(
            prepared.purchase_id,
            L.FAILED_FINAL,
            f"CHALLENGE_STALE: {remaining:.1f}s remaining before send",
        )
        raise ReleaseError(
            f"challenge has {remaining:.1f}s left (< {prepared.profile.min_remaining_seconds}s); "
            "not signing into an expiring quote"
        )

    rec = ledger.purchase(prepared.purchase_id)
    assert rec is not None
    if rec.state == L.SETTLEMENT_UNKNOWN or rec.state in L.NO_SECOND_SEND:
        raise ReleaseError("an attempt is already committed; a repeat would be a second send")
    attempt_id = hash_bytes(
        f"{prepared.purchase_id}:{prepared.prepared_payment.safe_metadata['signed_authorization_digest']}:1".encode()
    )
    ledger.transition(
        prepared.purchase_id,
        L.BROADCAST_ATTEMPTED,
        "ATTEMPT_COMMITTED_BEFORE_SEND",
        fields={"attempt_id": attempt_id},
        expected_state=L.AUTHORIZATION_CREATED,
    )
    # A transport failure here does NOT mean unpaid: the header was already released,
    # so the caller must reconcile instead of re-sending.
    try:
        outcome = send_paid_once(
            http,
            method=prepared.method,
            url=prepared.url,
            headers=prepared.headers,
            body=prepared.body,
            payment_signature_header=prepared.prepared_payment.payment_signature_header,
            timeout=prepared.profile.paid_request_timeout_seconds,
        )
    except Exception as exc:
        from counterproof.evidence.hashing import hash_bytes as _hb
        from counterproof.procurement.telegraph.paid import PaidOutcome as _PO

        outcome = _PO.transport_failure(
            request_sha256=_hb(prepared.body), error=f"{type(exc).__name__}: {exc}"
        )
    if outcome.delivered:
        notes.append("200 delivered: settlement still requires independent chain evidence")
    elif outcome.transport_failed:
        notes.append("transport failed AFTER release: SETTLEMENT_UNKNOWN, do not re-send")
    else:
        notes.append(f"status {outcome.response_status}: SETTLEMENT_UNKNOWN until reconciled")
    ledger.transition(
        prepared.purchase_id,
        L.SETTLEMENT_UNKNOWN,
        (
            "DELIVERY_TRANSPORT_FAILURE_PENDING_RECONCILIATION"
            if outcome.transport_failed
            else f"DELIVERY_{outcome.response_status}_PENDING_RECONCILIATION"
        ),
        expected_state=L.BROADCAST_ATTEMPTED,
    )
    return ReleaseResult(
        outcome=outcome,
        attempt_committed=True,
        remaining_before_send=remaining,
        notes=notes,
    )
