"""Tests for GFO-36 transaction party/reference schema helpers."""
from __future__ import annotations

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
sys.path.insert(0, str(REPO / "Scripts"))

from gfo36_transaction_parties import (  # noqa: E402
    GFO36_PAYMENTS,
    payment_reference_row,
    settlement_party_row,
    transaction_column_values,
)
from korenet_infrastructure.persistence.sync_ledger_schema import (  # noqa: E402
    TRANSACTIONS_PARTY_REFERENCE_ALTER,
    TRANSACTIONS_PARTY_REFERENCE_MIGRATION_ID,
)


def test_party_reference_migration_constants():
    assert TRANSACTIONS_PARTY_REFERENCE_MIGRATION_ID == "20260617_transaction_party_references"
    assert "transaction_settlement_parties" in TRANSACTIONS_PARTY_REFERENCE_ALTER
    assert "transaction_payment_references" in TRANSACTIONS_PARTY_REFERENCE_ALTER
    assert "sender_bank" in TRANSACTIONS_PARTY_REFERENCE_ALTER
    assert "reference_line" in TRANSACTIONS_PARTY_REFERENCE_ALTER


def test_gfo36_column_mapping_has_references():
    payment = GFO36_PAYMENTS[0]
    cols = transaction_column_values(payment["key"], payment)
    assert cols["sender_bank"] == "Morgan Stanley & Co. LLC"
    assert cols["receiver_bank"] == "Citibank, N.A."
    assert cols["transaction_reference"] == "TXN-GFO36-PAPPAS-MS-1B"
    assert cols["runbook_id"] == "RB-CITI-PAPPAS-1B-USD-GFO36-T0"
    assert cols["reference_line"].startswith("Kore Collective")


def test_gfo36_normalized_rows():
    payment = GFO36_PAYMENTS[2]
    party = settlement_party_row(payment["key"], payment)
    refs = payment_reference_row(payment["key"], payment)
    assert party["beneficiary_bank"] == "Bank of America, N.A."
    assert party["amount"] == 10_000_000.0
    assert refs["payment_key"] == "mlg_bofa_10m"
    assert refs["transaction_reference"].startswith("TXN-10M-MLG-BOFA")
