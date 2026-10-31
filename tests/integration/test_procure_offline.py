"""End-to-end procure over the frozen (offline) session — REAL sandbox, real ledger.

This is the integration contract of the delivered product:

    claim + repo + BASE/HEAD
      -> discovery -> selection -> 402 -> validation -> reservation -> signing
      -> durable attempt -> ONE submission -> purchased text -> constrained action
      -> sandbox BASE/HEAD reproduction -> verdict -> sealed, re-verifiable bundle

The transport is replayed; everything downstream of it is real.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from counterproof.procure import ProcureOptions, procure
from counterproof.procurement.telegraph.offline import OfflineSession, ReplayHttpClient

REPO_ROOT = Path(__file__).resolve().parents[2]
FIXTURES = REPO_ROOT / "fixtures" / "h2"
PROFILE = REPO_ROOT / "config" / "telegraph" / "sepolia.yaml"
CLAIM = "The _can_write refactor lets anonymous principals write documents."

#: A fixed, unfunded test key so two runs describe the SAME logical slot.
TEST_KEY = "0x" + "5f" * 32

pytestmark = [pytest.mark.sandbox]


@pytest.fixture(autouse=True)
def _enable_real_purchase(monkeypatch):
    """--live semantics without a real wallet: the replay transport is the wallet."""
    monkeypatch.setenv("COUNTERPROOF_ENABLE_REAL_PURCHASE", "true")
    monkeypatch.setenv("COUNTERPROOF_PAYER_KEY", TEST_KEY)


def _payer():
    from counterproof.procurement.telegraph.payer.exact_evm import ExactEvmPayer, KeyProvider

    return ExactEvmPayer(KeyProvider(runtime_key=TEST_KEY), allow_broadcast=True)


def run_case(name: str, repo: dict[str, str], tmp_path, *, epoch="e1", ledger=None):
    session = OfflineSession.load(FIXTURES / f"offline_{name}.json")
    opts = ProcureOptions(
        repo=repo["path"],
        base=repo["base"],
        head=repo["head"],
        claim=CLAIM,
        profile_path=str(PROFILE),
        out_root=str(tmp_path / name),
        live=True,
        sandbox="auto",
        ephemeral_signer=False,
        ledger_path=str(ledger or (tmp_path / f"{name}.sqlite3")),
        epoch=epoch,
        reconcile=False,  # replay has no RPC
        h2_label=True,
    )
    return procure(opts, http=ReplayHttpClient(session), payer=_payer())


def test_positive_provider_counterexample_is_confirmed_and_used(  # noqa: D103
    demo_repo, tmp_path, sandbox_backend
):
    res = run_case("positive", demo_repo, tmp_path)
    assert res.verdict == "CONFIRMED"
    assert res.patch_effect == "REJECT"

    manifest = json.loads((res.job_dir / "manifest.json").read_text())
    paths = {a["path"] for a in manifest["artifacts"]}
    # the purchased intelligence must have influenced execution, provably
    assert "verification/result.json" in paths
    result = json.loads((res.job_dir / "verification/result.json").read_text())
    assert result["disposition"] == "REPRODUCED_CONTRADICTION"
    assert result["differential"] == {
        "base_all_pass": True,
        "head_all_fail": True,
        "consistent": True,
        "reproduced": True,
    }
    assert result["candidate_effect"] == "CONTRIBUTES_REJECT"
    # the exact bytes the provider proposed are in the bundle
    action = json.loads((res.job_dir / "verification/action.json").read_text())
    assert action["kind"] == "RUN_PYTEST_FILE"
    assert action["pytest_sha256"].startswith("sha256:")
    # raw stream evidence for all six executions
    assert len([p for p in paths if p.startswith("verification/purchased/")]) == 6
    assert (res.job_dir / "H2_RUN.md").is_file()


def test_negative_provider_claim_is_rejected_not_forwarded(demo_repo, tmp_path, sandbox_backend):
    res = run_case("negative", demo_repo, tmp_path)
    assert res.verdict == "REJECTED"
    assert res.patch_effect == "NO_EFFECT"
    result = json.loads((res.job_dir / "verification/result.json").read_text())
    assert result["disposition"] in ("UNREPRODUCED_CLAIM", "IRRELEVANT_CLAIM")
    assert result["can_reject_patch"] is False


def test_bundle_reverifies_offline_and_recomputes_the_verdict(demo_repo, tmp_path, sandbox_backend):
    from counterproof.evidence.jobbundle import verify_job_bundle

    res = run_case("positive", demo_repo, tmp_path)
    rep = verify_job_bundle(res.job_dir)
    assert rep.ok, rep.findings
    assert rep.stored_verdict == rep.recomputed_verdict == "CONFIRMED"

    # tamper one artifact -> detected, verdict no longer recomputes
    p = res.job_dir / "verification" / "result.json"
    p.write_text(json.dumps({"ran": True, "disposition": "MALFORMED_CLAIM"}))
    bad = verify_job_bundle(res.job_dir)
    assert not bad.ok
    assert any("hash mismatch" in f for f in bad.findings)


def test_secrets_never_appear_in_the_bundle(demo_repo, tmp_path, sandbox_backend):
    res = run_case("positive", demo_repo, tmp_path)
    payment = json.loads((res.job_dir / "telegraph/payment.safe.json").read_text())
    # the usable signature is deliberately NOT stored; only digests and public fields
    assert payment["nonce_hex"].startswith("0x")
    assert payment["signer_address"].startswith("0x")
    assert "signature" not in payment
    for required in (
        "challenge_digest",
        "signed_authorization_digest",
        "payment_signature_header_digest",
    ):
        assert payment[required].startswith("sha256:")


def test_second_run_on_the_same_slot_does_not_submit_again(demo_repo, tmp_path, sandbox_backend):
    ledger = tmp_path / "shared.sqlite3"
    first = run_case("positive", demo_repo, tmp_path, ledger=ledger)
    assert first.verdict == "CONFIRMED"

    second = run_case("positive", demo_repo, tmp_path, ledger=ledger)
    assert second.verdict == "INCONCLUSIVE"
    assert "SLOT_ALREADY_ATTEMPTED" in second.reasons[0] or any(
        "attempt" in r for r in second.reasons
    )
    # one reservation, consumed once, and exactly one attempt event in the ledger
    from counterproof.procurement.telegraph.ledger import Ledger

    led = Ledger(ledger)
    events = led.events(first.purchase_id)
    attempts = [e for e in events if e["to_state"] == "BROADCAST_ATTEMPTED"]
    assert len(attempts) == 1
    assert led.verify_event_chain() == []
    led.close()


def test_a_new_epoch_is_a_new_slot(demo_repo, tmp_path, sandbox_backend):
    ledger = tmp_path / "shared.sqlite3"
    a = run_case("positive", demo_repo, tmp_path, epoch="e1", ledger=ledger)
    b = run_case("positive", demo_repo, tmp_path, epoch="e2", ledger=ledger)
    assert a.purchase_id != b.purchase_id
    assert b.verdict == "CONFIRMED"  # a deliberate repurchase sends again


def test_ceiling_refusal_is_inconclusive_and_sends_nothing(demo_repo, tmp_path, sandbox_backend):
    """The quote is fine, the ceiling is not: refuse BEFORE any submission."""
    session = OfflineSession.load(FIXTURES / "offline_positive.json")
    client = ReplayHttpClient(session)
    opts = ProcureOptions(
        repo=demo_repo["path"],
        base=demo_repo["base"],
        head=demo_repo["head"],
        claim=CLAIM,
        profile_path=str(PROFILE),
        out_root=str(tmp_path / "cap"),
        live=True,
        max_usdc="0.001",  # the fixture quotes 0.01
        ledger_path=str(tmp_path / "cap.sqlite3"),
        epoch="cap",
        reconcile=False,
    )
    res = procure(opts, http=client, payer=_payer())
    assert res.verdict == "INCONCLUSIVE"
    assert "PROCURE_REFUSED" in res.reasons
    assert res.patch_effect == "NO_EFFECT"
    # only the unsigned 402 request happened; the paid retry never did
    assert [c[2] for c in client.calls] == [False, False]  # discovery + unsigned ask
    assert (res.job_dir / "verification/result.json").is_file()
    assert (res.job_dir / "manifest.json").is_file()


class BrokenClient:
    """Transport that fails after the slot exists."""

    def __init__(self):
        self.calls = 0

    def request(self, method, url, *, headers=None, body=None, timeout=20.0):
        self.calls += 1
        raise TimeoutError("simulated network stall")


def test_transport_failure_seals_an_error_bundle(demo_repo, tmp_path, sandbox_backend):
    opts = ProcureOptions(
        repo=demo_repo["path"],
        base=demo_repo["base"],
        head=demo_repo["head"],
        claim=CLAIM,
        profile_path=str(PROFILE),
        out_root=str(tmp_path / "down"),
        live=True,
        ledger_path=str(tmp_path / "down.sqlite3"),
        epoch="down",
    )
    res = procure(opts, http=BrokenClient(), payer=_payer())
    assert res.verdict == "ERROR"
    assert res.state == "FAILED"
    verdict = json.loads((res.job_dir / "verdict.json").read_text())
    assert verdict["verdict"] == "ERROR"
    # the durable slot records the abort, and no attempt was ever committed
    from counterproof.procurement.telegraph.ledger import Ledger

    led = Ledger(tmp_path / "down.sqlite3")
    events = led.events()
    assert events[-1]["to_state"] == "FAILED_FINAL"
    assert not any(e["to_state"] == "BROADCAST_ATTEMPTED" for e in events)
    led.close()
