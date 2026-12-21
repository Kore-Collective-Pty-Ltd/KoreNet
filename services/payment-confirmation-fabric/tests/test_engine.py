"""Engine tests — the core invariant: no dimension confirms without evidence."""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from pcf.engine import evaluate


def test_unknown_payment():
    r = evaluate({}, {})
    assert r.overall_state == "UNKNOWN"
    assert r.source_state == "UNKNOWN"


def test_instruction_recorded_is_not_confirmed():
    """An internal instruction record proves nothing external."""
    r = evaluate(
        {
            "id": 1,
            "kore_id": "CSRB-ALLOC-193",
            "uetr": "4e16f4e5-dd90-59e3-a990-a5fee01f07ba",
            "finality_state": "INSTRUCTION_RECORDED",
            "rail_sync_state": "NOT_SYNCED",
        },
        {},
    )
    assert r.overall_state == "INSTRUCTION_RECORDED"
    assert r.beneficiary_state == "UNKNOWN"
    assert not r.dimensions["beneficiary"].evidence


def test_bank_ack_proves_rail_and_destination_not_beneficiary():
    ev = {
        "bank_acks": [
            {
                "id": 9,
                "ack_status": "ACCEPTED",
                "ack_ref": "SBZA-REF-1",
                "ack_at": "2026-09-30",
            }
        ]
    }
    r = evaluate({"id": 1, "uetr": "u", "finality_state": "INSTRUCTION_RECORDED"}, ev)
    assert r.settlement_state == "RAIL_ACCEPTED"
    assert r.destination_state == "DESTINATION_BANK_RECEIVED"
    assert r.beneficiary_state == "UNKNOWN"  # ack ≠ credit
    assert r.overall_state == "PARTIALLY_CONFIRMED"


def test_statement_credit_confirms_beneficiary():
    ev = {
        "statement_entries": [
            {"id": 5, "credit_debit": "C", "account": "10277185279"}
        ]
    }
    r = evaluate(
        {
            "id": 1,
            "uetr": "u",
            "nostro_posted": True,
            "payee_account": "10277185279",
        },
        ev,
    )
    assert r.beneficiary_state == "BENEFICIARY_CREDIT_CONFIRMED"


def test_statement_credit_to_other_account_never_confirms_beneficiary():
    ev = {"statement_entries": [{"id": 5, "credit_debit": "C", "account": "TREASURY-1"}]}
    r = evaluate(
        {"id": 1, "uetr": "u", "nostro_posted": True, "payee_account": "10277185279"},
        ev,
    )
    assert r.beneficiary_state == "UNKNOWN"


def test_rejected_ack_fails_settlement():
    ev = {"bank_acks": [{"id": 1, "ack_status": "REJECTED"}]}
    r = evaluate({"id": 1, "uetr": "u"}, ev)
    assert r.settlement_state == "SETTLEMENT_FAILED"
    assert any("rejected" in e for e in r.exceptions)


def test_break_marks_recon_break():
    ev = {"breaks": [{"id": 3}]}
    r = evaluate({"id": 1, "uetr": "u"}, ev)
    assert r.nostro_state == "NOSTRO_BREAK"
    assert r.reconciliation_state == "BREAK"


def test_internal_ledger_never_confirms():
    """Spec §81 — vault_forced_credits rows are not evidence of anything external."""
    r = evaluate({"id": 1, "uetr": "u", "finality_state": "SETTLED"}, {})
    assert r.beneficiary_state == "UNKNOWN"
    assert r.overall_state != "END_TO_END_RECONCILED"
