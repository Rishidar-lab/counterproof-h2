"""Phase 2.5 Part E — payment state machine: mutual exclusivity + no silent retry."""

from __future__ import annotations

import pytest

from counterproof.procurement.telegraph.payment_machine import (
    ALL_STATES,
    PAYMENT_ATTEMPTED,
    PAYMENT_AUTHORIZATION_REQUIRED,
    PAYMENT_FAILED_NO_RETRY,
    PAYMENT_NOT_AUTHORIZED,
    PAYMENT_OUTCOME_AMBIGUOUS,
    PAYMENT_SETTLED,
    SIGNED_PAYMENT_READY_BUT_BROADCAST_DISABLED,
    PaymentMachine,
    PaymentMachineError,
)


def machine(tmp_path):
    return PaymentMachine.load_or_init("run-1", tmp_path / "payment_state.json")


def test_all_seven_states_exist():
    assert ALL_STATES == {
        PAYMENT_NOT_AUTHORIZED,
        PAYMENT_AUTHORIZATION_REQUIRED,
        SIGNED_PAYMENT_READY_BUT_BROADCAST_DISABLED,
        PAYMENT_ATTEMPTED,
        PAYMENT_SETTLED,
        PAYMENT_FAILED_NO_RETRY,
        PAYMENT_OUTCOME_AMBIGUOUS,
    }


def test_state_is_a_single_value_mutually_exclusive(tmp_path):
    m = machine(tmp_path)
    assert m.state == PAYMENT_NOT_AUTHORIZED
    m.record_authorization_required()
    assert m.state == PAYMENT_AUTHORIZATION_REQUIRED
    m.record_signed_broadcast_disabled()
    assert m.state == SIGNED_PAYMENT_READY_BUT_BROADCAST_DISABLED


def test_can_attempt_only_when_signed_and_ready(tmp_path):
    m = machine(tmp_path)
    assert m.can_attempt_payment() is False
    m.record_signed_broadcast_disabled()
    assert m.can_attempt_payment() is True
    m.begin_attempt()
    assert m.can_attempt_payment() is False  # attempting again is blocked


def test_persisted_across_restart(tmp_path):
    m = machine(tmp_path)
    m.record_signed_broadcast_disabled()
    reloaded = PaymentMachine.load_or_init("run-1", tmp_path / "payment_state.json")
    assert reloaded.state == SIGNED_PAYMENT_READY_BUT_BROADCAST_DISABLED
    assert reloaded.can_attempt_payment() is True


def test_restart_after_attempt_does_not_silently_retry(tmp_path):
    m = machine(tmp_path)
    m.record_signed_broadcast_disabled()
    m.begin_attempt()  # persists ATTEMPTED before any (hypothetical) network send

    reloaded = PaymentMachine.load_or_init("run-1", tmp_path / "payment_state.json")
    assert reloaded.state == PAYMENT_ATTEMPTED
    assert reloaded.can_attempt_payment() is False
    assert reloaded.requires_human_review() is True
    with pytest.raises(PaymentMachineError, match="no automatic retry"):
        reloaded.begin_attempt()


def test_ambiguous_outcome_requires_human_review_and_blocks_retry(tmp_path):
    m = machine(tmp_path)
    m.record_signed_broadcast_disabled()
    m.begin_attempt()
    m.record_ambiguous()
    assert m.state == PAYMENT_OUTCOME_AMBIGUOUS
    assert m.requires_human_review() is True
    reloaded = PaymentMachine.load_or_init("run-1", tmp_path / "payment_state.json")
    with pytest.raises(PaymentMachineError):
        reloaded.begin_attempt()


def test_terminal_transitions(tmp_path):
    for terminal, recorder in (
        (PAYMENT_SETTLED, "record_settled"),
        (PAYMENT_FAILED_NO_RETRY, "record_failed_no_retry"),
        (PAYMENT_OUTCOME_AMBIGUOUS, "record_ambiguous"),
    ):
        m = PaymentMachine.load_or_init("r", tmp_path / f"{terminal}.json")
        m.record_signed_broadcast_disabled()
        m.begin_attempt()
        getattr(m, recorder)()
        assert m.state == terminal
        with pytest.raises(PaymentMachineError):
            m.begin_attempt()  # never re-attempt from a terminal state


def test_cannot_settle_without_attempt(tmp_path):
    m = machine(tmp_path)
    m.record_signed_broadcast_disabled()
    with pytest.raises(PaymentMachineError):
        m.record_settled()


def test_state_file_contains_no_secret(tmp_path):
    m = machine(tmp_path)
    m.record_signed_broadcast_disabled()
    text = (tmp_path / "payment_state.json").read_text()
    assert "state" in text and "run_id" in text
    for forbidden in ("0x", "private", "key", "signature"):
        assert forbidden not in text.lower()
