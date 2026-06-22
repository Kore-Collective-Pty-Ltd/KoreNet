"""Tests for the statement mapper, BIC resolution, and statement connectors."""

from __future__ import annotations

import json

import pytest

from korenet_infrastructure.banking_rails.bank_ledger_ingestion import (
    statement_from_api,
)
from korenet_infrastructure.banking_rails.rail_dispatcher import RailDispatcher


def test_statement_mapper_basic_balanced():
    body = {
        "currency": "ZAR",
        "openingBalance": "1000.00",
        "closingBalance": "1150.00",
        "transactions": [
            {"reference": "T1", "creditDebitIndicator": "CRDT", "amount": "200.00",
             "valueDate": "2026-06-21", "counterparty": "ACME"},
            {"reference": "T2", "CdtDbtInd": "DBIT", "amount": 50,
             "valueDate": "2026-06-21"},
        ],
    }
    s = statement_from_api("63143136273", json.dumps(body))
    assert len(s.entries) == 2
    assert s.is_balanced()
    assert str(s.opening_balance) == "1000.00"
    assert str(s.closing_balance) == "1150.00"
    assert s.credit_total() == s.debit_total() + (s.closing_balance - s.opening_balance)


def test_statement_mapper_camt_balances_array():
    body = {
        "currency": "USD",
        "balances": [
            {"type": "OPBD", "amount": "500.00"},
            {"type": "CLBD", "amount": "500.00"},
        ],
        "Ntry": [],
    }
    s = statement_from_api("ACC1", body)  # dict input (not str)
    assert str(s.opening_balance) == "500.00"
    assert str(s.closing_balance) == "500.00"
    assert s.is_balanced()
    assert len(s.entries) == 0


def test_statement_mapper_rejects_missing_balances():
    with pytest.raises(ValueError):
        statement_from_api("ACC1", {"currency": "ZAR", "transactions": []})


def test_statement_mapper_rejects_bad_json():
    with pytest.raises(ValueError):
        statement_from_api("ACC1", "{not-json")


def test_statement_mapper_nested_amount_object():
    body = {
        "openingBalance": {"amount": "10.00", "currency": "EUR"},
        "closingBalance": {"amount": "30.00", "currency": "EUR"},
        "currency": "EUR",
        "entries": [
            {"id": "E1", "direction": "INFLOW",
             "amount": {"amount": "20.00", "currency": "EUR"}, "date": "2026-06-20"},
        ],
    }
    s = statement_from_api("EURACC", body)
    assert s.currency == "EUR"
    assert len(s.entries) == 1
    assert s.entries[0].is_credit
    assert s.is_balanced()


def test_bic_resolution_8_and_11_char():
    d = RailDispatcher()
    registered = d.ensure_statement_connectors()
    assert "FIRNZAJJXXX" in registered
    assert "CABLZAJJ" in registered
    # 8-char institution root resolves to the 11-char connector.
    assert d._resolve_connector("FIRNZAJJ").bic == "FIRNZAJJXXX"
    assert d._resolve_connector("FIRNZAJJXXX").bic == "FIRNZAJJXXX"
    assert d._resolve_connector("CABLZAJJ").bic == "CABLZAJJ"
    assert d._resolve_connector("") is None
    assert d._resolve_connector("ZZZZZZZZ") is None


def test_pull_without_creds_skips_not_errors(monkeypatch):
    for k in ("FNB_CLIENT_ID", "FNB_CLIENT_SECRET", "CAPITEC_CLIENT_ID", "CAPITEC_CLIENT_SECRET"):
        monkeypatch.delenv(k, raising=False)
    d = RailDispatcher()
    d.ensure_statement_connectors()
    results, skipped, errors = d.pull_and_ingest_accounts(
        [("FIRNZAJJ", "63143136273", "maiden-fnb-bw"),
         ("CABLZAJJ", "4700051203134905", "kore-collective")],
        since="2026-06-21", until="2026-06-22",
    )
    assert results == []
    assert set(skipped) == {"maiden-fnb-bw", "kore-collective"}
    assert errors == {}
