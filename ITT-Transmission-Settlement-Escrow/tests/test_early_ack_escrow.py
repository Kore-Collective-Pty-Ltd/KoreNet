"""Early-ACK escrow-release gate tests.

Pins the escrow-side half of the early-acknowledgement design:

* a verified RTN_EARLY_ACK (correlated instructionId/uetr/digest) authorises
  the oracle release BEFORE bank posting evidence exists
* absent/mismatched/unverified ACKs fail closed — no release, no fabrication
* the pre-existing no-oracle path still fails closed
* a posting failure AFTER release marks the transaction DISPUTED and invokes
  the recovery hook — it is never treated as final settlement
"""

import importlib.util
import os

import pytest

_DIR = os.path.dirname(os.path.abspath(__file__))
_MOD_PATH = os.path.join(
    os.path.dirname(_DIR), "process-flow", "itt-process-flow.py"
)
_spec = importlib.util.spec_from_file_location("itt_process_flow", _MOD_PATH)
itt = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(itt)

KORE_ID = "kore-111"
SETTLEMENT_REF = "SETTLE-REF-9"


def _ack(**over):
    env = {
        "messageType": "RTN_EARLY_ACK",
        "rtnClass": "EARLY_ACK",
        "earlyAck": True,
        "instructionId": SETTLEMENT_REF,
        "endToEndId": "E2E-1",
        "uetr": "UETR-7",
        "koreId": KORE_ID,
        "upstreamDigest": "sha256:" + "ab" * 32,
        "correlationId": "cid-1",
    }
    env.update(over)
    return env


def _flow(**config):
    cfg = {"escrow_oracle": lambda kore_id, ref: {"released": True,
                                                "release_tx": "0xabc"}}
    cfg.update(config)
    return itt.ITTProcessFlow(cfg)


# ---- verify_early_ack ------------------------------------------------------

def test_valid_early_ack_verifies():
    assert _flow().verify_early_ack(KORE_ID, SETTLEMENT_REF, _ack()) is True


def test_wrong_message_type_rejected():
    assert _flow().verify_early_ack(
        KORE_ID, SETTLEMENT_REF, _ack(messageType="RTN_CREDIT_EVIDENCE")
    ) is False


def test_credit_evidence_not_an_early_ack():
    env = _ack(messageType="RTN_CREDIT_EVIDENCE", rtnClass="CREDIT_EVIDENCE",
               earlyAck=False)
    assert _flow().verify_early_ack(KORE_ID, SETTLEMENT_REF, env) is False


def test_missing_instruction_hash_rejected():
    assert _flow().verify_early_ack(
        KORE_ID, SETTLEMENT_REF, _ack(upstreamDigest="")
    ) is False


def test_wrong_kore_id_rejected():
    assert _flow().verify_early_ack(
        KORE_ID, SETTLEMENT_REF, _ack(koreId="kore-999")
    ) is False


def test_uncorrelated_ack_rejected():
    env = _ack(instructionId="OTHER", endToEndId="", uetr="", koreId="",
               providerReference="")
    assert _flow().verify_early_ack(KORE_ID, SETTLEMENT_REF, env) is False


def test_uetr_correlation_accepted():
    env = _ack(instructionId="", endToEndId="", uetr=SETTLEMENT_REF,
               koreId=KORE_ID)
    assert _flow().verify_early_ack(KORE_ID, SETTLEMENT_REF, env) is True


def test_external_verifier_rejection_propagates():
    flow = _flow(early_ack_verifier=lambda env: False)
    assert flow.verify_early_ack(KORE_ID, SETTLEMENT_REF, _ack()) is False


def test_non_dict_ack_rejected():
    assert _flow().verify_early_ack(KORE_ID, SETTLEMENT_REF, None) is False


# ---- trigger_escrow_release ------------------------------------------------

def test_release_without_require_flag_unchanged():
    flow = _flow()
    assert flow.trigger_escrow_release(KORE_ID, SETTLEMENT_REF) is True


def test_require_early_ack_blocks_unverified_release():
    flow = _flow(require_early_ack=True)
    assert flow.trigger_escrow_release(KORE_ID, SETTLEMENT_REF) is False
    assert flow.trigger_escrow_release(
        KORE_ID, SETTLEMENT_REF, _ack(koreId="kore-999")) is False


def test_require_early_ack_releases_on_verified_ack():
    flow = _flow(require_early_ack=True)
    assert flow.trigger_escrow_release(
        KORE_ID, SETTLEMENT_REF, _ack()) is True


def test_no_oracle_still_fails_closed_even_with_valid_ack():
    flow = itt.ITTProcessFlow({"require_early_ack": True})
    assert flow.trigger_escrow_release(
        KORE_ID, SETTLEMENT_REF, _ack()) is False


# ---- post-release posting failure ------------------------------------------

def _released_flow(**config):
    config.setdefault("require_early_ack", True)
    flow = _flow(**config)
    flow.active_transactions[KORE_ID] = {
        "status": itt.ProcessStatus.ESCROW_RELEASED.value,
    }
    return flow


def test_posting_failure_after_release_disputes_and_recovers():
    recovered = []
    flow = _released_flow(
        post_release_recovery=lambda kid, tx, ev: recovered.append(kid) or True
    )
    ok = flow.handle_post_release_posting_failure(
        KORE_ID, {"reason": "RJCT", "bank": "FIRNZAJJ"})
    assert ok is True
    tx = flow.active_transactions[KORE_ID]
    assert tx["status"] == itt.ProcessStatus.DISPUTED.value
    assert tx["posting_failure_evidence"]["reason"] == "RJCT"
    assert recovered == [KORE_ID]


def test_posting_failure_without_recovery_handler_still_disputes():
    flow = _released_flow()
    assert flow.handle_post_release_posting_failure(
        KORE_ID, {"reason": "RJCT"}) is True
    tx = flow.active_transactions[KORE_ID]
    assert tx["status"] == itt.ProcessStatus.DISPUTED.value
    assert tx["recovery_pending"] is True


def test_posting_failure_before_release_is_not_post_release_case():
    flow = _flow()
    flow.active_transactions[KORE_ID] = {
        "status": itt.ProcessStatus.SETTLED.value,
    }
    assert flow.handle_post_release_posting_failure(
        KORE_ID, {"reason": "RJCT"}) is False
    assert flow.active_transactions[KORE_ID]["status"] == (
        itt.ProcessStatus.SETTLED.value
    )


def test_posting_failure_unknown_kore_id_rejected():
    flow = _released_flow()
    assert flow.handle_post_release_posting_failure(
        "kore-unknown", {"reason": "RJCT"}) is False
