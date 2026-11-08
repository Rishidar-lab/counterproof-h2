"""Provider discovery, deterministic selection and quote acquisition.

Reuses the tested Telegraph primitives (``discover``, ``select_provider``,
``build_native_request``, ``engine_request``, ``validate_quote``) and adds only what
the experiment needs: journaling of *decision inputs*, and binding the selection
into the coordination intent before anything is signed.

No LLM chooses the provider: the rule is profile priority → advertised price →
provider id, and every rejection reason is recorded.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from counterproof.coordination import taxonomy as T
from counterproof.coordination.journal import BUYER, CoordinationJournal
from counterproof.coordination.wallet import WalletObservation
from counterproof.procurement.telegraph.challenge import (  # noqa: F401  (re-export)
    ChallengeError,
    X402Challenge,
    parse_payment_required,
)
from counterproof.procurement.telegraph.config import TelegraphProfile
from counterproof.procurement.telegraph.discovery import DiscoverySnapshot, discover
from counterproof.procurement.telegraph.http import HttpClient, HttpResponse
from counterproof.procurement.telegraph.service import (
    Quote,
    Selection,
    SelectionError,
    build_brief,
    build_native_request,
    engine_request,
    remaining_seconds,
    select_provider,
    transmitted_intent,
    validate_quote,
)

ECONOMIC = "ECONOMIC"


class NegotiationError(RuntimeError):
    pass


@dataclass
class QuoteBundle:
    selection: Selection
    method: str
    url: str
    headers: dict[str, str]
    body: bytes
    challenge: X402Challenge
    challenge_header: str
    quote: Quote
    http_status: int
    discovery: DiscoverySnapshot
    captured_at: str

    def as_evidence(self) -> dict[str, Any]:
        from counterproof.evidence.hashing import hash_bytes

        return {
            "provider": {
                "id": self.selection.provider.provider_id,
                "name": self.selection.provider.name,
                "advertised_price_atomic": self.selection.provider.price_atomic,
            },
            "intent": self.selection.intent,
            "mapper": self.selection.mapper,
            "method": self.method,
            "url": self.url,
            "request_sha256": hash_bytes(self.body),
            "http_status": self.http_status,
            "amount_atomic": str(self.quote.amount_atomic),
            "network": self.quote.accept.network,
            "asset": self.quote.accept.asset,
            "pay_to": self.quote.accept.pay_to,
            "remaining_seconds_at_capture": round(remaining_seconds(self.quote), 2),
            "captured_at": self.captured_at,
        }


def discover_provider(
    *,
    profile: TelegraphProfile,
    http: HttpClient,
    intent: str,
    provider_pin: str | None,
    journal: CoordinationJournal,
    timeout: float = 30.0,
) -> tuple[DiscoverySnapshot, Selection]:
    journal.append(
        actor=BUYER,
        event="DISCOVERY_STARTED",
        detail=f"GET {profile.node_origin()}/api/miners for intent {intent}",
    )
    try:
        snapshot = discover(profile.node_origin(), http, timeout=timeout)
    except Exception as exc:
        journal.append(
            actor=BUYER,
            event="DISCOVERY_FAILED",
            failure_class=T.NETWORK,
            detail=f"{type(exc).__name__}: {exc}",
        )
        raise NegotiationError(f"discovery failed: {exc}") from exc

    try:
        selection = select_provider(profile, snapshot, intent=intent, provider_pin=provider_pin)
    except SelectionError as exc:
        journal.append(
            actor=BUYER,
            event="SELECTION_FAILED",
            failure_class=T.IDENTITY,
            detail=str(exc),
        )
        raise NegotiationError(str(exc)) from exc

    journal.append(
        actor=BUYER,
        event="PROVIDER_SELECTED",
        output_hash=snapshot.snapshot_hash,
        detail=(
            f"provider {selection.provider.provider_id} ({selection.provider.name}) "
            f"mapper={selection.mapper} candidates={len(selection.considered)}"
        ),
        data={
            "rule": "profile provider_priority, then advertised price, then provider id",
            "provider_id": selection.provider.provider_id,
            "provider_slug": selection.provider.slug,
            "advertised_price_atomic": selection.provider.price_atomic,
            "catalogue_count": snapshot.count,
            "considered": len(selection.considered),
        },
    )
    return snapshot, selection


def obtain_quote(
    *,
    profile: TelegraphProfile,
    http: HttpClient,
    selection: Selection,
    brief: str,
    journal: CoordinationJournal,
    discovery: DiscoverySnapshot,
    timeout: float = 30.0,
) -> QuoteBundle:
    """One unsigned request. A 402 is the expected, non-exceptional outcome."""
    native_method, endpoint, payload = build_native_request(
        selection.mapper,
        brief,
        intent_argument=transmitted_intent(
            profile.mapper_for(selection.provider.provider_id).intent_argument,  # type: ignore[union-attr]
            selection.intent,
        ),
    )
    url, body = engine_request(
        profile, selection.provider.provider_id, native_method, endpoint, payload
    )
    headers = {"Content-Type": "application/json", "Accept": "application/json"}

    resp: HttpResponse = http.request("POST", url, headers=headers, body=body, timeout=timeout)
    if resp.status != 402:
        journal.append(
            actor=BUYER,
            event="QUOTE_UNEXPECTED_STATUS",
            failure_class=T.PROVIDER,
            detail=f"expected 402, got {resp.status}",
        )
        raise NegotiationError(f"unsigned request returned {resp.status}, expected 402")

    header = resp.header("payment-required")
    try:
        challenge = parse_payment_required(header)
    except ChallengeError as exc:
        journal.append(
            actor=BUYER,
            event="QUOTE_MALFORMED",
            failure_class=T.PROVIDER,
            detail=f"{type(exc).__name__}: {exc}",
        )
        raise NegotiationError(f"malformed 402 challenge: {exc}") from exc

    import time as _time

    try:
        quote = validate_quote(
            profile, challenge, intended_url=url, observed_monotonic=_time.monotonic()
        )
    except Exception as exc:
        journal.append(
            actor=BUYER,
            event="QUOTE_REJECTED",
            failure_class=T.ECONOMIC,
            detail=f"{type(exc).__name__}: {exc}",
        )
        raise NegotiationError(f"quote rejected: {exc}") from exc

    from counterproof.identity.run import utc_now_iso

    journal.append(
        actor=BUYER,
        event="QUOTE_ACCEPTED",
        detail=(
            f"{quote.amount_atomic} atomic {profile.token_symbol} to {quote.accept.pay_to[:10]}… "
            f"on {quote.accept.network}, {round(remaining_seconds(quote), 1)}s of local TTL left"
        ),
        data={
            "amount_atomic": str(quote.amount_atomic),
            "network": quote.accept.network,
            "asset": quote.accept.asset,
            "pay_to": quote.accept.pay_to,
            "max_timeout_seconds": quote.accept.max_timeout_seconds,
            "scheme": quote.accept.scheme,
        },
    )
    return QuoteBundle(
        selection=selection,
        method="POST",
        url=url,
        headers=headers,
        body=body,
        challenge=challenge,
        challenge_header=header or "",
        quote=quote,
        http_status=resp.status,
        discovery=discovery,
        captured_at=utc_now_iso(),
    )


def brief_for_run(
    *,
    repo: str,
    patch_bytes: bytes,
    base_files: dict[str, str],
    head_files: dict[str, str],
    property_ref: str,
    property_statement: str,
) -> str:
    from pathlib import Path

    return build_brief(
        repository=f"{Path(repo).name} (local; exact BASE..HEAD diff attached)",
        patch_text=patch_bytes.decode("utf-8", errors="replace"),
        base_files=base_files,
        head_files=head_files,
        property_ref=property_ref,
        property_statement=property_statement,
    )


def economy_check(
    *,
    quote: Quote,
    wallet: WalletObservation,
    maximum_payment_atomic: int,
    journal: CoordinationJournal,
) -> None:
    """Quote vs authority vs *funded* balance. ECONOMIC failure class on breach."""
    if quote.amount_atomic > maximum_payment_atomic:
        journal.append(
            actor=BUYER,
            event="ECONOMIC_REFUSAL",
            failure_class=T.ECONOMIC,
            detail=f"quote {quote.amount_atomic} > bound max {maximum_payment_atomic}",
        )
        raise NegotiationError("quote exceeds the bound maximum payment")
    if (wallet.token_atomic or 0) < quote.amount_atomic:
        journal.append(
            actor=BUYER,
            event="ECONOMIC_REFUSAL",
            failure_class=T.ECONOMIC,
            detail=f"balance {wallet.token_atomic} < quote {quote.amount_atomic}",
        )
        raise NegotiationError("insufficient funded balance for the accepted quote")
    journal.append(
        actor=BUYER,
        event="ECONOMIC_CHECK_PASSED",
        detail=f"quote {quote.amount_atomic} <= max {maximum_payment_atomic} and covered by balance",
    )
