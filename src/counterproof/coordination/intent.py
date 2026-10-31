"""Machine-readable coordination intent + immutable bindings.

The intent is the machine-readable agreement this experiment is built around: what
is being bought, from whom, on which chain, for how much, under which policies.
It is hashed, and every later step is validated against that hash.

Nothing downstream may silently change chain, provider, intent, token, amount,
recipient, job or verification target — a change is a :class:`BindingViolation`
that fails closed before anything is signed.

This is the Counterproof-side analogue of a future ``AgreementIntent``.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from counterproof.evidence.hashing import hash_bytes, hash_json
from counterproof.identity.run import utc_now_iso

SCHEMA = "cp-coordination-intent-v1"

#: Purposes. A VALIDATION run is a real purchase used to de-risk the qualifying run.
QUALIFYING = "QUALIFYING"
VALIDATION = "VALIDATION"
DRY_RUN = "DRY_RUN"

VALID_AFTER = "valid_after"
VALID_BEFORE = "valid_before"


class BindingViolation(RuntimeError):
    """An immutable expectation was not met. Everything stops; nothing is signed."""


def _safe(value: Any) -> Any:
    """Project anything into a JSON-safe, secret-free form."""
    if isinstance(value, dict):
        return {str(k): _safe(v) for k, v in sorted(value.items())}
    if isinstance(value, list | tuple):
        return [_safe(v) for v in value]
    if isinstance(value, str | int | float | bool) or value is None:
        return value
    return str(value)


@dataclass
class CoordinationIntent:
    """The frozen agreement of a single coordination run."""

    coordination_id: str
    job_id: str
    purpose: str
    buyer: str
    provider: str
    mission: str
    intent: str
    network_namespace: str
    chain_id: int
    asset: str
    pay_to: str
    maximum_payment_atomic: int
    maximum_gas_wei: int
    valid_after_unix: int
    valid_before_unix: int
    expected_output: str
    verification_policy: str
    retry_policy: str
    finality_policy: str
    recovery_policy: str
    profile_name: str
    profile_hash: str
    epoch: str
    created_at: str = field(default_factory=utc_now_iso)
    registry_ref: str | None = None
    notes: list[str] = field(default_factory=list)

    # ------------------------------------------------------------------ shapes
    def as_dict(self) -> dict[str, Any]:
        return {
            "schema": SCHEMA,
            "coordination_id": self.coordination_id,
            "job_id": self.job_id,
            "purpose": self.purpose,
            "buyer": self.buyer.lower(),
            "provider": str(self.provider),
            "mission": self.mission,
            "intent": self.intent,
            "network": {"namespace": self.network_namespace, "chain_id": self.chain_id},
            "asset": self.asset.lower(),
            "recipient": self.pay_to.lower(),
            "maximum_payment": str(self.maximum_payment_atomic),
            "maximum_gas_budget": str(self.maximum_gas_wei),
            VALID_AFTER: str(self.valid_after_unix),
            VALID_BEFORE: str(self.valid_before_unix),
            "expected_output": self.expected_output,
            "verification_policy": self.verification_policy,
            "retry_policy": self.retry_policy,
            "finality_policy": self.finality_policy,
            "recovery_policy": self.recovery_policy,
            "profile": {"name": self.profile_name, "hash": self.profile_hash},
            "epoch": self.epoch,
            "registry_ref": self.registry_ref,
            "created_at": self.created_at,
            "notes": list(self.notes),
        }

    def intent_hash(self) -> str:
        """H("coordination-intent", …) over the JCS projection."""
        return hash_json({"kind": "coordination-intent", "schema": SCHEMA, "value": self.as_dict()})

    @staticmethod
    def deterministic_id(
        *, job_id: str, intent: str, provider: str, epoch: str, purpose: str = QUALIFYING
    ) -> str:
        if purpose == QUALIFYING:
            seed = f"{job_id}|{intent}|{provider}|{epoch}"
        else:
            seed = f"{job_id}|{intent}|{provider}|{epoch}|{purpose}"
        return "coord-" + hash_bytes(seed.encode()).split(":", 1)[1][:16]


# --------------------------------------------------------------------- bindings

#: The immutable expectations every later step is checked against.
BINDING_KEYS = (
    "coordination_id",
    "intent_hash",
    "job_id",
    "provider",
    "intent",
    "chain_id",
    "asset",
    "recipient",
    "maximum_payment_atomic",
    "valid_before_unix",
    "verification_target",
)


@dataclass(frozen=True)
class Bindings:
    coordination_id: str
    intent_hash: str
    job_id: str
    provider: str
    intent: str
    chain_id: int
    asset: str
    recipient: str
    maximum_payment_atomic: int
    valid_before_unix: int
    verification_target: str = "BASE_PINNED_REGISTRY"

    @classmethod
    def of(cls, intent: CoordinationIntent) -> Bindings:
        return cls(
            coordination_id=intent.coordination_id,
            intent_hash=intent.intent_hash(),
            job_id=intent.job_id,
            provider=str(intent.provider),
            intent=intent.intent,
            chain_id=intent.chain_id,
            asset=intent.asset.lower(),
            recipient=intent.pay_to.lower(),
            maximum_payment_atomic=intent.maximum_payment_atomic,
            valid_before_unix=intent.valid_before_unix,
            verification_target=intent.registry_ref or "BASE_PINNED_REGISTRY",
        )

    def as_dict(self) -> dict[str, Any]:
        return {k: _safe(getattr(self, k)) for k in BINDING_KEYS if hasattr(self, k)}

    # ------------------------------------------------------------------ checks
    def check(self, **observed: Any) -> list[str]:
        """Return findings for every violated binding (empty == all bound)."""
        findings: list[str] = []
        for key, value in sorted(observed.items()):
            if not hasattr(self, key):
                findings.append(f"unknown binding {key!r}")
                continue
            want = getattr(self, key)
            got = value
            if isinstance(want, str) and isinstance(got, str):
                if want.lower() != got.lower():
                    findings.append(f"{key}: {got!r} != bound {want!r}")
            elif want != got:
                findings.append(f"{key}: {got!r} != bound {want!r}")
        return findings

    def require(self, **observed: Any) -> None:
        findings = self.check(**observed)
        if findings:
            raise BindingViolation("; ".join(findings))

    def amount_within_ceiling(self, amount_atomic: int) -> None:
        if amount_atomic <= 0:
            raise BindingViolation(f"non-positive amount {amount_atomic}")
        if amount_atomic > self.maximum_payment_atomic:
            raise BindingViolation(
                f"amount {amount_atomic} exceeds the bound maximum {self.maximum_payment_atomic}"
            )

    def not_expired(self, now_unix: int) -> None:
        if now_unix >= self.valid_before_unix:
            raise BindingViolation(
                f"coordination expired: now {now_unix} >= valid_before {self.valid_before_unix}"
            )


def build_intent(
    *,
    job_id: str,
    purpose: str,
    buyer: str,
    provider: str,
    mission: str,
    intent: str,
    chain_id: int,
    asset: str,
    pay_to: str,
    maximum_payment_atomic: int,
    maximum_gas_wei: int,
    valid_after_unix: int,
    valid_before_unix: int,
    profile_name: str,
    profile_hash: str,
    epoch: str,
    registry_ref: str | None,
    expected_output: str = "ONE executable counterexample (fenced pytest) reproduced locally",
    verification_policy: str = "BASE_PINNED_REGISTRY_3x3_STRICT",
    retry_policy: str = "BOUNDED_NO_EXTRA_SPEND_AFTER_RELEASE",
    finality_policy: str = "CONFIRMED_UNDER_POLICY(finalized_tag+token_logs)",
    recovery_policy: str = "RECONCILE_FIRST_THEN_BOUNDED_RETRY",
    notes: list[str] | None = None,
) -> CoordinationIntent:
    return CoordinationIntent(
        coordination_id=CoordinationIntent.deterministic_id(
            job_id=job_id, intent=intent, provider=provider, epoch=epoch, purpose=purpose
        ),
        job_id=job_id,
        purpose=purpose,
        buyer=buyer,
        provider=provider,
        mission=mission,
        intent=intent,
        network_namespace="eip155",
        chain_id=chain_id,
        asset=asset,
        pay_to=pay_to,
        maximum_payment_atomic=maximum_payment_atomic,
        maximum_gas_wei=maximum_gas_wei,
        valid_after_unix=valid_after_unix,
        valid_before_unix=valid_before_unix,
        expected_output=expected_output,
        verification_policy=verification_policy,
        retry_policy=retry_policy,
        finality_policy=finality_policy,
        recovery_policy=recovery_policy,
        profile_name=profile_name,
        profile_hash=profile_hash,
        epoch=epoch,
        registry_ref=registry_ref,
        notes=list(notes or []),
    )
