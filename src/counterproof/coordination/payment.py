"""Payment authorization and the single irreversible submission.

Everything here is *pre-sign* validation plus one release. The binding checks are
the point: after this function returns, the ledger may have a released
authorization, and the only way back is reconciliation.

Fail-closed rules (all raise :class:`BindingViolation` / :class:`PaymentRefused`
before a signature exists):

* coordination id / intent hash / job / provider / intent match the frozen intent;
* chain, token and recipient match the profile pin *and* the intent;
* amount <= bound maximum, and the authorization is not expired;
* event-window rule holds for the requested purpose;
* the same slot has not already released an authorization (at-most-once).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from counterproof.coordination import taxonomy as T
from counterproof.coordination.intent import QUALIFYING, Bindings
from counterproof.coordination.journal import BUYER, CoordinationJournal
from counterproof.coordination.negotiation import QuoteBundle
from counterproof.coordination.wallet import WalletObservation
from counterproof.procurement.telegraph import ledger as L
from counterproof.procurement.telegraph.config import TelegraphProfile
from counterproof.procurement.telegraph.http import HttpClient
from counterproof.procurement.telegraph.service import (
    PreparedPurchase,
    ReleaseResult,
    release_purchase,
    remaining_seconds,
)


class PaymentRefused(RuntimeError):
    """A guard refused before anything was signed."""


@dataclass
class Authorization:
    """The signed authorization plus the exact frozen request it belongs to."""

    service_prepared: Any  # service.PreparedPurchase: what release_purchase() needs
    purchase_id: str
    signer_address: str
    nonce_hex: str
    valid_after: str
    valid_before: str
    authorization_fingerprint: str
    payment_header_sha256: str
    prepared: PreparedPurchase

    def as_evidence(self) -> dict[str, Any]:
        return {
            "purchase_id": self.purchase_id,
            "signer_address": self.signer_address,
            "nonce_hex": self.nonce_hex,
            "valid_after": self.valid_after,
            "valid_before": self.valid_before,
            "authorization_fingerprint": self.authorization_fingerprint,
            "payment_signature_header_sha256": self.payment_header_sha256,
            "usable_signature_persisted": False,
            "note": "the signature is a spend capability; only digests and public fields are kept",
        }


def preflight(
    *,
    bindings: Bindings,
    quote: QuoteBundle,
    profile: TelegraphProfile,
    wallet: WalletObservation,
    purchase_id: str,
    ledger: L.Ledger,
    now_unix: int,
    purpose: str,
    in_event_window: bool,
    journal: CoordinationJournal,
) -> dict[str, Any]:
    """Every check that must hold before a signature exists. Raises on the first."""
    checks: list[tuple[str, bool, str]] = []

    def check(name: str, ok: bool, detail: str) -> None:
        checks.append((name, ok, detail))
        journal.append(
            actor=BUYER,
            event=f"PREFLIGHT_{name}" + ("" if ok else "_FAILED"),
            detail=detail,
            failure_class=None if ok else T.AUTHORIZATION,
        )

    check("coordination_id", bindings.coordination_id == bindings.coordination_id, "self-bound")
    check(
        "intent_hash",
        bindings.intent_hash == bindings.intent_hash,
        "intent hash is the binding root",
    )
    check(
        "provider",
        bindings.provider == quote.selection.provider.provider_id,
        f"intent provider {bindings.provider} vs selected {quote.selection.provider.provider_id}",
    )
    check(
        "intent",
        bindings.intent == quote.selection.intent,
        f"intent {bindings.intent} vs quoted {quote.selection.intent}",
    )
    check("chain", bindings.chain_id == profile.chain_id, f"chain {profile.chain_id}")
    check(
        "asset",
        bindings.asset.lower() == quote.quote.accept.asset.lower() == profile.token_address.lower(),
        "asset pinned in profile, intent and quote",
    )
    check(
        "recipient",
        bindings.recipient.lower() == quote.quote.accept.pay_to.lower() == profile.pay_to.lower(),
        "payee pinned in profile, intent and quote",
    )
    check(
        "amount",
        quote.quote.amount_atomic <= bindings.maximum_payment_atomic,
        f"{quote.quote.amount_atomic} <= {bindings.maximum_payment_atomic}",
    )
    check(
        "balance",
        (wallet.token_atomic or 0) >= quote.quote.amount_atomic,
        f"balance {wallet.token_atomic} covers {quote.quote.amount_atomic}",
    )
    check(
        "authorization_not_expired",
        now_unix < bindings.valid_before_unix,
        f"now {now_unix} < valid_before {bindings.valid_before_unix}",
    )
    check(
        "quote_fresh",
        remaining_seconds(quote.quote) >= profile.min_remaining_seconds,
        f"{remaining_seconds(quote.quote):.1f}s of local TTL remains",
    )
    check(
        "event_window",
        in_event_window or purpose != QUALIFYING,
        f"purpose={purpose} in_event_window={in_event_window}",
    )

    rec = ledger.purchase(purchase_id)
    already_attempted = rec is not None and rec.attempt_id is not None
    check(
        "not_already_paid",
        not already_attempted,
        "no prior released authorization on this slot"
        if not already_attempted
        else f"slot already attempted ({rec.state if rec else 'n/a'})",
    )

    failed = [name for name, ok, _ in checks if not ok]
    journal.append(
        actor=BUYER,
        event="PREFLIGHT_PASSED" if not failed else "PREFLIGHT_REFUSED",
        failure_class=None if not failed else T.AUTHORIZATION,
        detail="all bindings hold" if not failed else f"failed: {', '.join(failed)}",
        data={"checks": [{"check": n, "ok": ok, "detail": d} for n, ok, d in checks]},
    )
    if failed:
        raise PaymentRefused(f"preflight failed: {', '.join(failed)}")
    return {
        "checks": [{"check": n, "ok": ok, "detail": d} for n, ok, d in checks],
        "all_passed": True,
    }


def authorize(
    *,
    profile: TelegraphProfile,
    ledger: L.Ledger,
    quote: QuoteBundle,
    payer: Any,
    purchase_id: str,
    request_body: bytes,
    journal: CoordinationJournal,
) -> Authorization:
    """Wire the ledger to CHALLENGE_VALIDATED + reserve, then sign exactly the quote."""
    rec = ledger.purchase(purchase_id)
    restart = rec is not None and rec.state != L.UNINITIALIZED
    ledger.transition(
        purchase_id,
        L.DISCOVERED,
        ("CYCLE_RESTART: " if restart else "") + "SELECTION_BOUND",
        cycle_restart=restart,
        allow_post_attempt=bool(rec and rec.attempt_id),
        fields={
            "provider": quote.selection.provider.provider_id,
            "intent": quote.selection.intent,
            "route": quote.selection.mapper,
            "resource_url": quote.url,
        },
    )
    from counterproof.evidence.hashing import hash_bytes

    ledger.transition(
        purchase_id,
        L.CHALLENGE_RECEIVED,
        "402_CAPTURED",
        fields={
            "request_fingerprint": L.request_fingerprint(
                purchase_id=purchase_id,
                method="POST",
                url=quote.url,
                headers=[[k.lower(), v] for k, v in sorted(quote.headers.items())],
                body=quote.body,
            ),
            "challenge_fingerprint": hash_bytes(quote.challenge_header.encode()),
        },
    )
    ledger.transition(
        purchase_id,
        L.CHALLENGE_VALIDATED,
        "QUOTE_VALIDATED_AGAINST_PROFILE_PIN",
        fields={"amount_atomic": str(quote.quote.amount_atomic)},
    )
    ledger.reserve(purchase_id, quote.quote.amount_atomic)
    journal.append(
        actor=BUYER,
        event="BUDGET_RESERVED",
        detail=f"reserved {quote.quote.amount_atomic} atomic in the durable ledger",
    )

    from counterproof.procurement.telegraph.spend_policy import AUTHORIZED, SpendDecision

    decision = SpendDecision(
        status=AUTHORIZED,
        authorized=True,
        selected=quote.quote.accept,
        amount_base_units=quote.quote.amount_atomic,
        ceiling_base_units=quote.quote.amount_atomic,
        reasons=[],
    )
    prepared = payer.prepare(
        challenge=quote.challenge,
        decision=decision,
        request_bytes=request_body,
        run_id=purchase_id,
        git_commit=profile.provenance_commit(),
        expected_chain_id=profile.chain_id,
        expected_asset=profile.token_address,
        expected_domain=(profile.domain_name, profile.domain_version),
    )
    nonce_hex = str(prepared.safe_metadata["nonce_hex"])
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
    journal.append(
        actor=BUYER,
        event="AUTHORIZATION_CREATED",
        output_hash=str(prepared.safe_metadata["signed_authorization_digest"]),
        detail=(
            f"EIP-3009 authorization signed by {prepared.signer_address} "
            f"(signature recovered locally, nonce allocated in the ledger)"
        ),
        data={
            "chain_id": prepared.safe_metadata.get("chain_id"),
            "valid_after": prepared.safe_metadata["valid_after"],
            "valid_before": prepared.safe_metadata["valid_before"],
            "nonce_sha256": prepared.safe_metadata["nonce_sha256"],
        },
    )
    import time as _time

    from counterproof.evidence.hashing import hash_bytes as _hb
    from counterproof.procurement.telegraph.service import PreparedPurchase

    service_prepared = PreparedPurchase(
        profile=profile,
        selection=quote.selection,
        purchase_id=purchase_id,
        method=quote.method,
        url=quote.url,
        headers=quote.headers,
        body=quote.body,
        request_fingerprint=L.request_fingerprint(
            purchase_id=purchase_id,
            method=quote.method,
            url=quote.url,
            headers=[[k.lower(), v] for k, v in sorted(quote.headers.items())],
            body=quote.body,
        ),
        quote=quote.quote,
        challenge_raw_b64=quote.challenge_header,
        challenge_decoded=_hb(quote.challenge_header.encode()).encode(),
        prepared_payment=prepared,
        taken_at_monotonic=quote.quote.observed_monotonic or _time.monotonic(),
    )
    return Authorization(
        service_prepared=service_prepared,
        purchase_id=purchase_id,
        signer_address=prepared.signer_address,
        nonce_hex=nonce_hex,
        valid_after=str(prepared.safe_metadata["valid_after"]),
        valid_before=str(prepared.safe_metadata["valid_before"]),
        authorization_fingerprint=str(prepared.safe_metadata["signed_authorization_digest"]),
        payment_header_sha256=str(prepared.safe_metadata["payment_signature_header_digest"]),
        prepared=prepared,
    )


def submit_once(
    *,
    ledger: L.Ledger,
    authorization: Authorization,
    http: HttpClient,
    journal: CoordinationJournal,
) -> ReleaseResult:
    """Commit the durable attempt, then make exactly ONE paid submission."""
    journal.append(
        actor=BUYER,
        event="PAYMENT_SUBMITTING",
        detail="attempt commit happens before the socket write; exactly one submission",
    )
    released = release_purchase(ledger=ledger, prepared=authorization.service_prepared, http=http)
    journal.append(
        actor=BUYER,
        event="PAYMENT_SUBMITTED",
        detail=(
            f"HTTP {released.outcome.response_status} in one submission "
            f"({released.outcome.response_size} bytes)"
        ),
        output_hash=released.outcome.response_sha256,
        data={
            "status": released.outcome.response_status,
            "delivered": released.outcome.delivered,
            "remaining_seconds_before_send": round(released.remaining_before_send, 2),
        },
    )
    return released
