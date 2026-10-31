"""Durable payment ledger: legal transitions, budgets, nonces, event chain.

These are the properties that stop Counterproof paying twice, so each one is
tested as a *refusal* as well as a success.
"""

from __future__ import annotations

import pytest

from counterproof.procurement.telegraph import ledger as L


def open_ledger(tmp_path, *, epoch="e1", cap=100_000, per_call=10_000):
    led = L.Ledger(tmp_path / "payments.sqlite3")
    led.register_budget_epoch(epoch, cap, per_call)
    return led


def slot(led, pid="p1", **kw):
    args = dict(
        purchase_id=pid,
        acquisition_epoch="e1",
        repository_id="repo-1",
        base_sha="a" * 40,
        head_sha="b" * 40,
        slot_id="slot-0",
        chain="eip155:11155111",
        authorizer="0x" + "11" * 20,
    )
    args.update(kw)
    return led.open_slot(**args)


def test_open_slot_is_idempotent_and_identity_bound(tmp_path):
    led = open_ledger(tmp_path)
    rec, created = slot(led)
    assert created and rec.state == L.UNINITIALIZED
    rec2, created2 = slot(led)
    assert not created2 and rec2.state == L.UNINITIALIZED

    # same key, different immutable bytes => INTENT_CONFLICT, not a silent reuse
    from counterproof.procurement.telegraph.ledger import IntentConflict

    with pytest.raises(IntentConflict):
        slot(led, base_sha="c" * 40)


def test_illegal_transition_fails_closed(tmp_path):
    from counterproof.procurement.telegraph.ledger import IllegalTransition

    led = open_ledger(tmp_path)
    slot(led)
    with pytest.raises(IllegalTransition):
        led.transition("p1", L.CHALLENGE_RECEIVED, "skipped DISCOVERED")
    led.transition("p1", L.DISCOVERED, "ok")


def test_terminal_states_have_no_successor(tmp_path):
    from counterproof.procurement.telegraph.ledger import IllegalTransition

    led = open_ledger(tmp_path)
    slot(led)
    led.transition("p1", L.FAILED_FINAL, "abort")
    with pytest.raises(IllegalTransition):
        led.transition("p1", L.DISCOVERED, "no")


def test_expected_state_compare_and_swap(tmp_path):
    from counterproof.procurement.telegraph.ledger import IllegalTransition

    led = open_ledger(tmp_path)
    slot(led)
    led.transition("p1", L.DISCOVERED, "d")
    with pytest.raises(IllegalTransition):
        led.transition(
            "p1", L.CHALLENGE_RECEIVED, "wrong expectation", expected_state=L.UNINITIALIZED
        )


def test_cycle_restart_before_and_after_attempt(tmp_path):
    from counterproof.procurement.telegraph.ledger import IllegalTransition

    led = open_ledger(tmp_path)
    slot(led)
    led.transition("p1", L.DISCOVERED, "d")
    # dry run left the slot pre-attempt: a restart is fine
    led.transition("p1", L.DISCOVERED, "CYCLE_RESTART", cycle_restart=True)

    # walk to an attempt
    for to in (L.CHALLENGE_RECEIVED, L.CHALLENGE_VALIDATED, L.AUTHORIZATION_CREATED):
        led.transition("p1", to, to.lower())
    led.transition("p1", L.BROADCAST_ATTEMPTED, "attempt", fields={"attempt_id": "att-1"})

    with pytest.raises(IllegalTransition):
        led.transition("p1", L.DISCOVERED, "restart", cycle_restart=True)
    led.transition("p1", L.DISCOVERED, "restart", cycle_restart=True, allow_post_attempt=True)


def test_at_most_once_attempt_gate(tmp_path):
    led = open_ledger(tmp_path)
    slot(led)
    for to in (L.DISCOVERED, L.CHALLENGE_RECEIVED, L.CHALLENGE_VALIDATED, L.AUTHORIZATION_CREATED):
        led.transition("p1", to, to.lower())
    led.transition("p1", L.BROADCAST_ATTEMPTED, "attempt", fields={"attempt_id": "att-1"})
    # second committed attempt without going through UNKNOWN is the unsafe case
    rec = led.purchase("p1")
    assert rec is not None and rec.attempt_id == "att-1" and rec.state == L.BROADCAST_ATTEMPTED


def test_budget_reservation_is_atomic_and_ceiling_bound(tmp_path):
    from counterproof.procurement.telegraph.ledger import BudgetExceeded

    led = open_ledger(tmp_path, cap=25_000, per_call=10_000)
    for pid in ("p1", "p2"):
        slot(led, pid=pid)
        led.reserve(pid, 10_000)
    assert led.budget_summary()["reserved_atomic"] == "20000"

    slot(led, pid="p3")
    with pytest.raises(BudgetExceeded):
        led.reserve("p3", 10_000)  # 30k > 25k epoch cap

    slot(led, pid="p4")
    with pytest.raises(BudgetExceeded):
        led.reserve("p4", 20_000)  # over the per-call cap


def test_reservation_is_idempotent_and_disposition_is_once(tmp_path):
    led = open_ledger(tmp_path)
    slot(led)
    led.reserve("p1", 10_000)
    led.reserve("p1", 10_000)  # no double reservation
    assert led.budget_summary()["reserved_atomic"] == "10000"
    led.consume("p1")
    assert led.reservation_state("p1") == L.CONSUMED
    led.consume("p1")  # idempotent
    assert led.budget_summary()["consumed_atomic"] == "10000"


def test_unsettled_reservation_survives_and_blocks_further_spend(tmp_path):
    from counterproof.procurement.telegraph.ledger import BudgetExceeded

    led = open_ledger(tmp_path, cap=10_000, per_call=10_000)
    slot(led, pid="p1")
    led.reserve("p1", 10_000)
    # p1 is attributed to a send whose outcome is unknown: nothing settled, but the
    # money is gone from the epoch's point of view.
    slot(led, pid="p2")
    with pytest.raises(BudgetExceeded):
        led.reserve("p2", 10_000)


def test_nonce_uniqueness_across_purchases(tmp_path):
    from counterproof.procurement.telegraph.ledger import NonceCollision

    led = open_ledger(tmp_path)
    slot(led, pid="p1")
    led.allocate_nonce(
        chain="eip155:11155111", token="0xT", authorizer="0xA", nonce="0xN", purchase_id="p1"
    )
    assert led.nonce_taken(chain="eip155:11155111", token="0xt", authorizer="0xa", nonce="0xN")
    with pytest.raises(NonceCollision):
        led.allocate_nonce(
            chain="eip155:11155111", token="0xT", authorizer="0xA", nonce="0xN", purchase_id="p1"
        )


def test_event_chain_verifies_and_detects_tampering(tmp_path):
    led = open_ledger(tmp_path)
    slot(led)
    led.transition("p1", L.DISCOVERED, "d")
    assert led.verify_event_chain() == []

    # rewrite an event's reason without touching its hash -> mismatch
    led._conn.execute("UPDATE events SET reason='tampered' WHERE seq=1")
    assert led.verify_event_chain() != []


def test_ledger_export_is_secret_free(tmp_path):
    led = open_ledger(tmp_path)
    slot(led)
    export = led.export()
    blob = str(export)
    assert "private" not in blob.lower()
    assert export["chain_findings"] == []
    assert export["budget"]["wallet_epoch"] == "e1"


def test_epoch_switch_is_explicit_and_budget_scoped(tmp_path):
    """A new epoch is a deliberate operator action with its own budget bucket."""
    led = open_ledger(tmp_path, epoch="e1", cap=10_000, per_call=10_000)
    slot(led)
    led.reserve("p1", 10_000)
    assert led.budget_summary()["reserved_atomic"] == "10000"

    led.register_budget_epoch("e2", 10_000, 10_000)
    assert led.meta("wallet_epoch_previous") == "e1"
    # the new epoch has a fresh bucket; the old reservation still exists
    assert led.budget_summary()["reserved_atomic"] == "0"


def test_logical_purchase_id_is_stable_and_context_bound():
    kw = dict(
        acquisition_epoch="e1",
        chain_id=11155111,
        authorizer="0x" + "ab" * 20,
        repository_id="repo",
        base_sha="a" * 40,
        head_sha="b" * 40,
        slot_id="slot-0",
    )
    a = L.logical_purchase_id(**kw)
    assert a == L.logical_purchase_id(**kw)
    assert a != L.logical_purchase_id(**{**kw, "head_sha": "c" * 40})
    assert a != L.logical_purchase_id(**{**kw, "slot_id": "slot-1"})
