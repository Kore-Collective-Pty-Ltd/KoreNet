"""Tests for the statement mapper, BIC resolution, and statement connectors."""

from __future__ import annotations

import json

import pytest

from korenet_infrastructure.banking_rails.bank_ledger_ingestion import (
    BankStatement,
    statement_from_api,
)
from korenet_infrastructure.banking_rails.rail_dispatcher import RailDispatcher


@pytest.fixture
def captured_errors(monkeypatch):
    from korenet_infrastructure.banking_rails import (
        bank_ledger_ingestion,
        rail_dispatcher,
    )

    events = []
    monkeypatch.setattr(
        bank_ledger_ingestion,
        "_default_publish",
        lambda topic, payload: events.append((topic, payload)),
    )
    monkeypatch.setattr(rail_dispatcher, "_STATEMENT_FAIL_EMIT", {})
    return events


def test_statement_mapper_basic_balanced():
    body = {
        "currency": "ZAR",
        "openingBalance": "1000.00",
        "closingBalance": "1150.00",
        "transactions": [
            {
                "reference": "T1",
                "creditDebitIndicator": "CRDT",
                "amount": "200.00",
                "valueDate": "2026-06-21",
                "counterparty": "ACME",
            },
            {
                "reference": "T2",
                "CdtDbtInd": "DBIT",
                "amount": 50,
                "valueDate": "2026-06-21",
            },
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
            {
                "id": "E1",
                "direction": "INFLOW",
                "amount": {"amount": "20.00", "currency": "EUR"},
                "date": "2026-06-20",
            },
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
    assert d.get_connector("FIRNZAJJ").bic == "FIRNZAJJXXX"
    assert d.get_connector("FIRNZAJJXXX").bic == "FIRNZAJJXXX"
    assert d.get_connector("CABLZAJJ").bic == "CABLZAJJ"
    assert d.get_connector("") is None
    assert d.get_connector("ZZZZZZZZ") is None


def test_pull_without_creds_skips_not_errors(monkeypatch):
    for k in (
        "FNB_CLIENT_ID",
        "FNB_CLIENT_SECRET",
        "CAPITEC_CLIENT_ID",
        "CAPITEC_CLIENT_SECRET",
    ):
        monkeypatch.delenv(k, raising=False)
    d = RailDispatcher()
    d.ensure_statement_connectors()
    results, skipped, errors = d.pull_and_ingest_accounts(
        [
            ("FIRNZAJJ", "63143136273", "maiden-fnb-bw"),
            ("CABLZAJJ", "4700051203134905", "kore-collective"),
        ],
        since="2026-06-21",
        until="2026-06-22",
    )
    assert results == []
    assert set(skipped) == {"maiden-fnb-bw", "kore-collective"}
    assert errors == {}


def test_statement_registration_does_not_connect_or_replace_existing(monkeypatch):
    from types import SimpleNamespace

    from korenet_infrastructure.banking_rails import rail_dispatcher as module

    created = []

    def connector(bic):
        def create():
            created.append(bic)
            return SimpleNamespace(bic=bic)

        return create

    monkeypatch.setattr(module, "FNBConnector", connector("FIRNZAJJXXX"))
    monkeypatch.setattr(module, "CapitecConnector", connector("CABLZAJJ"))
    dispatcher = RailDispatcher()
    existing = SimpleNamespace(bic="FIRNZAJJXXX")
    dispatcher._connectors[existing.bic] = existing
    dispatcher.ensure_statement_connectors()
    dispatcher.ensure_statement_connectors()
    assert created == ["CABLZAJJ"]
    assert dispatcher.get_connector("FIRNZAJJ") is existing


def test_multiple_accounts_same_bank_are_not_overwritten(monkeypatch):
    from types import SimpleNamespace

    statements = []
    requests = []
    correlations = []

    def fetch(account, **kwargs):
        requests.append((account, kwargs))
        return BankStatement(account, account, "ZAR", "0.00", "0.00", [])

    dispatcher = RailDispatcher()
    dispatcher._connectors["FIRNZAJJXXX"] = SimpleNamespace(fetch_statement=fetch)

    def ingest(reports, **kwargs):
        statements.extend(reports.values())
        correlations.append(kwargs["correlation_id"])
        return list(reports.values())

    monkeypatch.setattr(dispatcher, "ingest_all_ledgers", ingest)
    results, skipped, errors = dispatcher.pull_and_ingest_accounts(
        [
            ("FIRNZAJJ", "test-account-one", "one"),
            ("FIRNZAJJ", "test-account-two", "two"),
        ],
        since="2026-01-01",
        until="2026-01-02",
        correlation_id="test-correlation",
    )
    assert [item.account for item in results] == [
        "test-account-one",
        "test-account-two",
    ]
    assert results == statements
    assert all(
        item[1] == {"since": "2026-01-01", "until": "2026-01-02"} for item in requests
    )
    assert correlations == ["test-correlation", "test-correlation"]
    assert skipped == []
    assert errors == {}
    with pytest.raises(ValueError, match="unique"):
        dispatcher.pull_and_ingest_accounts(
            [("FIRNZAJJ", "one", "duplicate"), ("FIRNZAJJ", "two", "duplicate")]
        )
    assert len(statements) == 2
    assert len(requests) == 2


@pytest.mark.parametrize(
    "statement",
    [None, {}, BankStatement("test-id", "other-account", "ZAR", "0.00", "0.00", [])],
)
def test_statement_account_mismatch_is_not_ingested(
    monkeypatch, caplog, statement, captured_errors
):
    from types import SimpleNamespace

    dispatcher = RailDispatcher()
    dispatcher._connectors["FIRNZAJJXXX"] = SimpleNamespace(
        fetch_statement=lambda *args, **kwargs: statement
    )
    captured = []
    monkeypatch.setattr(
        dispatcher,
        "ingest_all_ledgers",
        lambda reports, **kwargs: captured.append(reports) or [],
    )
    results, skipped, errors = dispatcher.pull_and_ingest_all(
        {"FIRNZAJJ": "requested-account"}
    )
    assert results == skipped == []
    assert errors == {"FIRNZAJJ": "ValueError"}
    assert captured == [{}]
    assert "other-account" not in caplog.text
    assert "requested-account" not in caplog.text
    assert captured_errors[0][0] == "korenet-infrastructure-errors"
    assert captured_errors[0][1]["exceptionType"] == "ValueError"


def test_statement_retrieval_error_is_redacted_and_not_ingested(
    monkeypatch, captured_errors
):
    from types import SimpleNamespace

    def fail(*args, **kwargs):
        raise RuntimeError("private-provider-data")

    dispatcher = RailDispatcher()
    dispatcher._connectors["FIRNZAJJXXX"] = SimpleNamespace(fetch_statement=fail)
    captured = []
    monkeypatch.setattr(
        dispatcher,
        "ingest_all_ledgers",
        lambda reports, **kwargs: captured.append(reports) or [],
    )
    results, skipped, errors = dispatcher.pull_and_ingest_accounts(
        [("FIRNZAJJ", "test-account", "test-label")], correlation_id="test-correlation"
    )
    assert results == skipped == []
    assert errors == {"test-label": "RuntimeError"}
    assert captured == [{}]
    assert captured_errors[0][0] == "korenet-infrastructure-errors"
    payload = captured_errors[0][1]
    assert payload["correlationId"] == payload["causationId"] == "test-correlation"
    assert payload["exceptionType"] == "RuntimeError"
    assert "private-provider-data" not in json.dumps(payload)
    assert "test-account" not in json.dumps(payload)


def test_statement_error_routing_outage_is_reported_not_fatal(monkeypatch, caplog):
    # Since b72518a080 a Service Bus outage on the error-routing publish is
    # reported (logger.error + errors map), not fatal to the whole pull. The
    # failure must still be visible and the statement must not be ingested.
    from types import SimpleNamespace

    from korenet_infrastructure.banking_rails import (
        bank_ledger_ingestion,
        rail_dispatcher,
    )

    attempts = []

    def fail(*args, **kwargs):
        attempts.append(args)
        raise RuntimeError("audit unavailable")

    dispatcher = RailDispatcher()
    dispatcher._connectors["FIRNZAJJXXX"] = SimpleNamespace(
        fetch_statement=lambda *args, **kwargs: None
    )
    monkeypatch.setattr(bank_ledger_ingestion, "_default_publish", fail)
    monkeypatch.setattr(rail_dispatcher, "_STATEMENT_FAIL_EMIT", {})
    ingested = []
    monkeypatch.setattr(
        dispatcher,
        "ingest_all_ledgers",
        lambda statements, **kwargs: ingested.append(statements) or [],
    )
    with caplog.at_level("ERROR"):
        results, skipped, errors = dispatcher.pull_and_ingest_all(
            {"FIRNZAJJ": "test-account"}
        )
    assert results == skipped == []
    assert errors == {"FIRNZAJJ": "ValueError"}
    assert ingested == [{}]
    assert attempts and attempts[0][0] == "korenet-infrastructure-errors"
    assert "BankStatementRetrievalFailed" in caplog.text
    assert "error-routing publish failed" in caplog.text
    assert "audit unavailable" in caplog.text
