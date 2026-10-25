"""Payment state machine (Phase 2.5 Part E).

Mutually-exclusive states, persisted as non-secret JSON so the process fails
CLOSED across restarts. The cardinal rule: once a payment has been ATTEMPTED, a
restart must NOT silently retry it; an unknown outcome becomes
PAYMENT_OUTCOME_AMBIGUOUS and requires human review. There is never an automatic
repayment.

No secret (private key, signature) is ever written here.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from counterproof.identity.run import utc_now_iso

PAYMENT_NOT_AUTHORIZED = "PAYMENT_NOT_AUTHORIZED"
PAYMENT_AUTHORIZATION_REQUIRED = "PAYMENT_AUTHORIZATION_REQUIRED"
SIGNED_PAYMENT_READY_BUT_BROADCAST_DISABLED = "SIGNED_PAYMENT_READY_BUT_BROADCAST_DISABLED"
PAYMENT_ATTEMPTED = "PAYMENT_ATTEMPTED"
PAYMENT_SETTLED = "PAYMENT_SETTLED"
PAYMENT_FAILED_NO_RETRY = "PAYMENT_FAILED_NO_RETRY"
PAYMENT_OUTCOME_AMBIGUOUS = "PAYMENT_OUTCOME_AMBIGUOUS"

ALL_STATES = frozenset(
    {
        PAYMENT_NOT_AUTHORIZED,
        PAYMENT_AUTHORIZATION_REQUIRED,
        SIGNED_PAYMENT_READY_BUT_BROADCAST_DISABLED,
        PAYMENT_ATTEMPTED,
        PAYMENT_SETTLED,
        PAYMENT_FAILED_NO_RETRY,
        PAYMENT_OUTCOME_AMBIGUOUS,
    }
)

# Once in any of these, no further payment attempt is permitted this run.
_TERMINAL_OR_INFLIGHT = frozenset(
    {
        PAYMENT_ATTEMPTED,
        PAYMENT_SETTLED,
        PAYMENT_FAILED_NO_RETRY,
        PAYMENT_OUTCOME_AMBIGUOUS,
    }
)


class PaymentMachineError(RuntimeError):
    pass


@dataclass
class PaymentMachine:
    run_id: str
    state_path: Path
    state: str = PAYMENT_NOT_AUTHORIZED

    @classmethod
    def load_or_init(cls, run_id: str, state_path: str | Path) -> PaymentMachine:
        p = Path(state_path)
        if p.is_file():
            data = json.loads(p.read_text(encoding="utf-8"))
            st = data.get("state", PAYMENT_NOT_AUTHORIZED)
            if st not in ALL_STATES:
                raise PaymentMachineError(f"persisted state is not a known state: {st!r}")
            return cls(run_id=str(data.get("run_id", run_id)), state_path=p, state=st)
        m = cls(run_id=run_id, state_path=p)
        m._persist()
        return m

    def _persist(self) -> None:
        self.state_path.parent.mkdir(parents=True, exist_ok=True)
        self.state_path.write_text(
            json.dumps(
                {"state": self.state, "run_id": self.run_id, "updated_at": utc_now_iso()},
                indent=2,
                sort_keys=True,
            ),
            encoding="utf-8",
        )

    def _set(self, state: str) -> None:
        if state not in ALL_STATES:
            raise PaymentMachineError(f"unknown state {state!r}")
        self.state = state
        self._persist()

    # ---- pre-broadcast transitions
    def record_not_authorized(self) -> None:
        self._set(PAYMENT_NOT_AUTHORIZED)

    def record_authorization_required(self) -> None:
        self._set(PAYMENT_AUTHORIZATION_REQUIRED)

    def record_signed_broadcast_disabled(self) -> None:
        self._set(SIGNED_PAYMENT_READY_BUT_BROADCAST_DISABLED)

    def can_attempt_payment(self) -> bool:
        """True only if we are signed-and-ready AND have never attempted before."""
        return self.state == SIGNED_PAYMENT_READY_BUT_BROADCAST_DISABLED

    # ---- broadcast transitions (not exercised in Phase 2.5; present + proven)
    def begin_attempt(self) -> None:
        """Persist ATTEMPTED BEFORE any network send, so a crash cannot look un-sent."""
        if self.state in _TERMINAL_OR_INFLIGHT:
            raise PaymentMachineError(
                f"refusing to attempt payment from state {self.state}: no automatic retry"
            )
        if self.state != SIGNED_PAYMENT_READY_BUT_BROADCAST_DISABLED:
            raise PaymentMachineError(f"cannot attempt payment from state {self.state}")
        self._set(PAYMENT_ATTEMPTED)

    def record_settled(self) -> None:
        if self.state != PAYMENT_ATTEMPTED:
            raise PaymentMachineError(f"cannot settle from state {self.state}")
        self._set(PAYMENT_SETTLED)

    def record_failed_no_retry(self) -> None:
        if self.state != PAYMENT_ATTEMPTED:
            raise PaymentMachineError(f"cannot fail from state {self.state}")
        self._set(PAYMENT_FAILED_NO_RETRY)

    def record_ambiguous(self) -> None:
        if self.state != PAYMENT_ATTEMPTED:
            raise PaymentMachineError(f"cannot mark ambiguous from state {self.state}")
        self._set(PAYMENT_OUTCOME_AMBIGUOUS)

    def requires_human_review(self) -> bool:
        return self.state in (PAYMENT_OUTCOME_AMBIGUOUS, PAYMENT_ATTEMPTED)
