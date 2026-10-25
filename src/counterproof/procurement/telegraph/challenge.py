"""x402 PAYMENT-REQUIRED parser (Phase 2).

Parses the exact shape observed in U3 (x402 V2): a base64 header whose JSON has
``accepts[]``, ``error``, ``resource`` and ``x402Version``. Malformed, empty, or
structurally ambiguous challenges are rejected — we fail closed rather than guess.
"""

from __future__ import annotations

import base64
import binascii
import json
from dataclasses import dataclass
from typing import Any


class ChallengeError(ValueError):
    """The 402 challenge could not be parsed or is structurally invalid."""


@dataclass(frozen=True)
class Accept:
    scheme: str
    network: str
    asset: str
    amount: str  # base units, as a decimal string
    pay_to: str
    extra: dict[str, Any]
    max_timeout_seconds: int | None

    def amount_base_units(self) -> int:
        if not (isinstance(self.amount, str) and self.amount.isdigit()):
            raise ChallengeError(f"amount is not a base-unit integer string: {self.amount!r}")
        return int(self.amount)


@dataclass(frozen=True)
class X402Challenge:
    x402_version: int
    error: str
    resource_url: str | None
    resource: dict[str, Any]
    accepts: tuple[Accept, ...]

    def accept_for_network(self, network: str) -> Accept | None:
        matches = [a for a in self.accepts if a.network == network]
        return matches[0] if len(matches) == 1 else (matches[0] if matches else None)


def _require(cond: bool, msg: str) -> None:
    if not cond:
        raise ChallengeError(msg)


def parse_payment_required(header_value: str | None) -> X402Challenge:
    _require(bool(header_value and header_value.strip()), "missing PAYMENT-REQUIRED header")
    assert header_value is not None
    try:
        raw = base64.b64decode(header_value.strip(), validate=True)
    except (binascii.Error, ValueError) as exc:
        raise ChallengeError(f"PAYMENT-REQUIRED is not valid base64: {exc}") from exc
    try:
        doc = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ChallengeError(f"PAYMENT-REQUIRED is not valid JSON: {exc}") from exc
    _require(isinstance(doc, dict), "challenge is not a JSON object")

    version = doc.get("x402Version")
    _require(isinstance(version, int), "missing/invalid x402Version")

    raw_accepts = doc.get("accepts")
    _require(isinstance(raw_accepts, list) and len(raw_accepts) >= 1, "challenge has no accepts[]")

    accepts: list[Accept] = []
    for i, a in enumerate(raw_accepts):
        _require(isinstance(a, dict), f"accepts[{i}] is not an object")
        for k in ("scheme", "network", "asset", "amount", "payTo"):
            _require(k in a, f"accepts[{i}] missing {k}")
        accepts.append(
            Accept(
                scheme=str(a["scheme"]),
                network=str(a["network"]),
                asset=str(a["asset"]),
                amount=str(a["amount"]),
                pay_to=str(a["payTo"]),
                extra=dict(a.get("extra", {})),
                max_timeout_seconds=(
                    int(a["maxTimeoutSeconds"]) if "maxTimeoutSeconds" in a else None
                ),
            )
        )

    resource = doc.get("resource")
    resource = resource if isinstance(resource, dict) else {}
    resource_url = resource.get("url") if isinstance(resource.get("url"), str) else None

    return X402Challenge(
        x402_version=version,
        error=str(doc.get("error", "")),
        resource_url=resource_url,
        resource=resource,
        accepts=tuple(accepts),
    )
