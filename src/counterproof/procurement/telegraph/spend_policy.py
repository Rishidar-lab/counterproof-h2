"""HARD spend policy (Phase 2), enforced BEFORE any signer exists.

Default ``max_total_usdc = 0``: live paid execution requires an explicit nonzero
ceiling. The policy is a PURE function of the parsed challenge plus the intended
request; the at-most-once guard (a stateful concern) lives in the adapter.

All amounts are compared in integer base units to avoid float error.
``0.010001 USDC`` is ``10001`` base units and exceeds a ``0.01`` (``10000``) ceiling.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import ROUND_DOWN, Decimal
from typing import Any

from counterproof.procurement.telegraph.challenge import Accept, X402Challenge

AUTHORIZED = "AUTHORIZED"
PAYMENT_AUTHORIZATION_REQUIRED = "PAYMENT_AUTHORIZATION_REQUIRED"
REJECTED = "REJECTED"

SUPPORTED_SCHEMES = frozenset({"exact"})


@dataclass(frozen=True)
class SpendDecision:
    status: str
    authorized: bool
    selected: Accept | None
    amount_base_units: int | None
    ceiling_base_units: int
    reasons: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class SpendPolicy:
    selected_miner_id: str
    expected_network: str
    expected_asset: str
    expected_pay_to: str
    intended_resource_url: str
    max_total_usdc: Decimal = Decimal(0)
    usdc_decimals: int = 6

    def ceiling_base_units(self) -> int:
        scaled = (self.max_total_usdc * (10**self.usdc_decimals)).to_integral_value(
            rounding=ROUND_DOWN
        )
        return int(scaled)

    def authorize(
        self, challenge: X402Challenge, miner_id: str, resource_url: str
    ) -> SpendDecision:
        ceiling = self.ceiling_base_units()
        hard: list[str] = []  # failures that are REJECT regardless of ceiling

        if miner_id != self.selected_miner_id:
            hard.append(
                f"miner mismatch: got {miner_id!r}, policy pinned {self.selected_miner_id!r}"
            )

        # Prefer a supported exact accept that carries an asset; this ignores a
        # sibling unsupported accept (e.g. an asset-less `escrow` accept observed
        # on the Engine route) rather than letting it shadow the usable one.
        evm = challenge.accept_for_network(
            self.expected_network, scheme="exact", require_asset=True
        )
        if evm is None:
            # fall back to any accept on the network so the failure reason is specific
            evm = challenge.accept_for_network(self.expected_network)
        if evm is None:
            hard.append(f"no accept for expected network {self.expected_network!r}")
            return SpendDecision(REJECTED, False, None, None, ceiling, hard)

        if evm.network != self.expected_network:
            hard.append(f"wrong network: {evm.network!r} != {self.expected_network!r}")
        if evm.asset.lower() != self.expected_asset.lower():
            hard.append(f"wrong asset: {evm.asset!r} != {self.expected_asset!r}")
        if evm.scheme not in SUPPORTED_SCHEMES:
            hard.append(f"unsupported scheme: {evm.scheme!r}")
        if evm.pay_to.lower() != self.expected_pay_to.lower():
            hard.append(f"payTo changed: {evm.pay_to!r} != {self.expected_pay_to!r}")
        if (
            challenge.resource_url is not None
            and challenge.resource_url != self.intended_resource_url
        ):
            hard.append(
                f"resource mismatch: challenge {challenge.resource_url!r} != intended {self.intended_resource_url!r}"
            )

        try:
            amount = evm.amount_base_units()
        except Exception as exc:  # malformed amount
            hard.append(f"malformed amount: {exc}")
            return SpendDecision(REJECTED, False, evm, None, ceiling, hard)

        if hard:
            return SpendDecision(REJECTED, False, evm, amount, ceiling, hard)

        # Everything about the challenge is valid. Only the ceiling decides now.
        if ceiling <= 0:
            return SpendDecision(
                PAYMENT_AUTHORIZATION_REQUIRED,
                False,
                evm,
                amount,
                ceiling,
                [f"no spend authorized (max_total_usdc=0); {amount} base units would be required"],
            )
        if amount > ceiling:
            return SpendDecision(
                REJECTED,
                False,
                evm,
                amount,
                ceiling,
                [f"amount {amount} exceeds ceiling {ceiling} base units"],
            )
        return SpendDecision(AUTHORIZED, True, evm, amount, ceiling, [])

    def to_json(self) -> dict[str, Any]:
        return {
            "selected_miner_id": self.selected_miner_id,
            "expected_network": self.expected_network,
            "expected_asset": self.expected_asset,
            "expected_pay_to": self.expected_pay_to,
            "intended_resource_url": self.intended_resource_url,
            "max_total_usdc": str(self.max_total_usdc),
            "ceiling_base_units": self.ceiling_base_units(),
        }
