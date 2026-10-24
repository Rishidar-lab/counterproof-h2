"""Mock fixture procurement — TEST MACHINERY ONLY (spec §8).

This adapter reads candidate fixtures from disk. It performs no network calls, no
payment, and produces no receipt. Every provenance record it emits is marked
``adapter: "mock"``, ``live: false``, ``synthetic: true``, ``receipt: null`` so a
bundle built this way can never be mistaken for evidence of live procurement.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Any

from counterproof.candidates.extract import extract_from_fixture
from counterproof.procurement.base import ProcurementOutcome

MOCK_WARNING = (
    "MOCK FIXTURE — NOT A PURCHASE. This record is Counterproof test machinery. It is not "
    "evidence of live Telegraph/x402 usage, no payment occurred, and no receipt exists."
)
RECEIPT_UNSUPPORTED = (
    "No receipt exists for a fixture candidate. Live call-to-payment binding (U3) is unresolved, "
    "so receipt verification is unimplemented and fails closed rather than being simulated."
)
NOT_LIVE_README = (
    "THIS DIRECTORY CONTAINS NO PURCHASES.\n\n"
    "Every record here was produced by Counterproof's mock fixture adapter\n"
    "(telegraph_adapter = mock). No external provider was contacted, no USDC was\n"
    "spent, and no x402 receipt exists or was verified.\n\n"
    "A bundle containing this directory is classified LOCAL_TEST and must never be\n"
    "presented as evidence that Telegraph integration works or that external miners\n"
    "found anything.\n"
)


class MockFixtureProcurement:
    name = "mock"

    def __init__(self, fixture_paths: Sequence[str | Path]) -> None:
        self.fixture_paths = [Path(p) for p in fixture_paths]

    def procure(self) -> ProcurementOutcome:
        outcome = ProcurementOutcome(live=False, adapter="mock")
        for fp in self.fixture_paths:
            candidate = extract_from_fixture(fp)
            outcome.candidates.append(candidate)
            outcome.provenance.append((candidate.candidate_id, self._record(candidate, fp)))
        return outcome

    @staticmethod
    def _record(candidate: Any, fixture_path: Path) -> dict[str, Any]:
        return {
            "adapter": "mock",
            "live": False,
            "synthetic": True,
            "purchase_id": candidate.source["purchase_id"],
            "attempt_id": candidate.source["attempt_id"],
            "provider_label": candidate.source["provider_label"],
            "provider_diverse": candidate.source["provider_diverse"],
            "candidate_id": candidate.candidate_id,
            "payload_hash": candidate.payload_meta["bytes_hash"],
            "receipt": None,
            "receipt_unsupported_reason": RECEIPT_UNSUPPORTED,
            "source_fixture": str(fixture_path),
            "warning": MOCK_WARNING,
        }
