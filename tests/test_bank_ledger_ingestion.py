"""Unit tests for global bank ledger & settlement event ingestion.

Pure logic with an injected publish capture — no event bus / Azure required.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from korenet_infrastructure.banking_rails.bank_ledger_ingestion import (
    BankLedgerIngestor,
    BankStatement,
    LedgerEntry,
    ingest_ledgers_parallel,
)


class _Capture:
    def __init__(self) -> None:
        self.events: list[dict] = []

    def __call__(self, topic: str, payload) -> None:
        self.events.append({"topic": topic, **dict(payload)})

    def of_type(self, event_type: str) -> list[dict]:
        return [e for e in self.events if e.get("eventType") == event_type]


def _entry(side: str, amount: str, ref: str) -> LedgerEntry:
    return LedgerEntry(
        entry_ref=ref, side=side, amount=amount, currency="ZAR", value_date="2026-06-21"
    )


def _balanced_statement() -> BankStatement:
    # opening 100 + credits 250 - debits 50 = closing 300
    return BankStatement(
        statement_id="ST-1",
        account="ZA-ACC-1",
        currency="ZAR",
        opening_balance="100.00",
        closing_balance="300.00",
        entries=[
            _entry("CREDIT", "200.00", "C1"),
            _entry("CREDIT", "50.00", "C2"),
            _entry("DEBIT", "50.00", "D1"),
        ],
    )


# --------------------------------------------------------------------------- #
# money / model validation
# --------------------------------------------------------------------------- #
def test_float_amount_rejected():
    with pytest.raises(TypeError):
        LedgerEntry(entry_ref="x", side="CREDIT", amount=10.5, currency="ZAR", value_date="d")


def test_over_precision_amount_rejected():
    with pytest.raises(ValueError):
        LedgerEntry(entry_ref="x", side="CREDIT", amount="10.005", currency="ZAR", value_date="d")


def test_bad_side_rejected():
    with pytest.raises(ValueError):
        LedgerEntry(entry_ref="x", side="SIDEWAYS", amount="1.00", currency="ZAR", value_date="d")


def test_balance_math_exact():
    stmt = _balanced_statement()
    assert stmt.credit_total() == Decimal("250.00")
    assert stmt.debit_total() == Decimal("50.00")
    assert stmt.expected_closing() == Decimal("300.00")
    assert stmt.is_balanced() is True


# --------------------------------------------------------------------------- #
# ingestion
# --------------------------------------------------------------------------- #
def test_balanced_statement_emits_all_events():
    cap = _Capture()
    result = BankLedgerIngestor(publish=cap).ingest(
        bank_name="First National Bank", bic="FIRNZAJJXXX", statement=_balanced_statement()
    )
    assert result.ok is True
    assert result.balanced is True
    assert result.credits == 2 and result.debits == 1
    assert len(cap.of_type("BankCreditObserved")) == 2
    assert len(cap.of_type("BankDebitObserved")) == 1
    assert len(cap.of_type("StatementIngested")) == 1
    summary = cap.of_type("StatementIngested")[0]
    assert summary["creditTotal"] == "250.00"
    assert summary["debitTotal"] == "50.00"
    assert summary["bic"] == "FIRNZAJJXXX"


def test_unbalanced_statement_fails_closed():
    cap = _Capture()
    bad = BankStatement(
        statement_id="ST-BAD",
        account="A",
        currency="ZAR",
        opening_balance="100.00",
        closing_balance="999.00",  # wrong
        entries=[_entry("CREDIT", "10.00", "C1")],
    )
    result = BankLedgerIngestor(publish=cap).ingest(bank_name="B", bic="BIC", statement=bad)
    assert result.ok is False
    assert result.balanced is False
    assert result.entries_ingested == 0
    # No credit/debit/statement events; exactly one mismatch.
    assert cap.of_type("BankCreditObserved") == []
    assert cap.of_type("StatementIngested") == []
    mm = cap.of_type("ReconciliationMismatch")
    assert len(mm) == 1
    assert mm[0]["reason"] == "STATEMENT_UNBALANCED"
    assert mm[0]["severity"] == "HIGH"


def test_publish_failure_is_fail_gated_not_raised():
    def boom(topic, payload):
        raise RuntimeError("bus down")

    # Should not raise; failure is logged/surfaced, ingestion result still returned.
    result = BankLedgerIngestor(publish=boom).ingest(
        bank_name="B", bic="BIC", statement=_balanced_statement()
    )
    assert result.ok is True  # balance ok; publish failures are fail-gated


# --------------------------------------------------------------------------- #
# parallel fan-out across all banks
# --------------------------------------------------------------------------- #
class _FakeConnector:
    def __init__(self, name, bic):
        self.bank_name = name
        self.bic = bic


def test_parallel_ingestion_all_banks():
    cap = _Capture()
    ingestor = BankLedgerIngestor(publish=cap)
    connectors = {
        "FIRNZAJJXXX": _FakeConnector("FNB", "FIRNZAJJXXX"),
        "ABSAZAJJXXX": _FakeConnector("ABSA", "ABSAZAJJXXX"),
        "BOFAUS3NXXX": _FakeConnector("Bank of America", "BOFAUS3NXXX"),
    }
    statements = {bic: _balanced_statement() for bic in connectors}
    results = ingest_ledgers_parallel(connectors, statements, ingestor=ingestor)
    assert len(results) == 3
    assert all(r.ok for r in results)
    assert {r.bic for r in results} == set(connectors)
    # 3 banks x (2 credits + 1 debit + 1 summary) = 12 events
    assert len(cap.events) == 12
    assert len(cap.of_type("StatementIngested")) == 3


def test_parallel_isolates_one_bad_bank():
    cap = _Capture()
    ingestor = BankLedgerIngestor(publish=cap)
    connectors = {
        "GOODBANK1XXX": _FakeConnector("Good", "GOODBANK1XXX"),
        "BADBANK01XXX": _FakeConnector("Bad", "BADBANK01XXX"),
    }
    statements = {
        "GOODBANK1XXX": _balanced_statement(),
        "BADBANK01XXX": BankStatement(
            statement_id="ST-BAD", account="A", currency="ZAR",
            opening_balance="0.00", closing_balance="5.00",
            entries=[_entry("CREDIT", "10.00", "C1")],  # unbalanced
        ),
    }
    results = ingest_ledgers_parallel(connectors, statements, ingestor=ingestor)
    by_bic = {r.bic: r for r in results}
    assert by_bic["GOODBANK1XXX"].ok is True
    assert by_bic["BADBANK01XXX"].ok is False


def test_empty_batch_returns_empty():
    assert ingest_ledgers_parallel({}, {}) == []


# --------------------------------------------------------------------------- #
# base connector fail-closed fetch_statement + dispatcher pull orchestration
# --------------------------------------------------------------------------- #
def test_base_fetch_statement_fails_closed():
    from korenet_infrastructure.banking_rails.base import (
        BankingRailConnector,
        BankingRailType,
    )

    class _MinimalConnector(BankingRailConnector):
        def connect(self, credentials):
            return True

        def initiate_payment(self, request):
            raise NotImplementedError

        def get_payment_status(self, rail_payment_id):
            raise NotImplementedError

        def capture_slip(self, rail_payment_id):
            raise NotImplementedError

        def validate_beneficiary(self, account, branch, account_type):
            return {}

    c = _MinimalConnector("Test Bank", "TESTZAJJ", BankingRailType.RTC)
    with pytest.raises(NotImplementedError):
        c.fetch_statement("ACC-1")


def test_pull_and_ingest_classifies_skip_error_and_pull():
    from korenet_infrastructure.banking_rails.rail_dispatcher import RailDispatcher

    class _Good:
        bank_name = "Good"
        bic = "GOODBANK1XXX"

        def fetch_statement(self, account, *, since=None, until=None):
            return _balanced_statement()

    class _NoImpl:
        bank_name = "NoImpl"
        bic = "NOIMPL001XXX"

        def fetch_statement(self, account, *, since=None, until=None):
            raise NotImplementedError("no retrieval")

    class _Err:
        bank_name = "Err"
        bic = "ERRBANK01XXX"

        def fetch_statement(self, account, *, since=None, until=None):
            raise RuntimeError("api down")

    d = RailDispatcher()
    d._connectors = {"GOODBANK1XXX": _Good(), "NOIMPL001XXX": _NoImpl(), "ERRBANK01XXX": _Err()}

    captured = {}

    def _fake_ingest(statements_by_bic, *, max_workers=16, correlation_id=None):
        captured["statements"] = dict(statements_by_bic)
        return []

    d.ingest_all_ledgers = _fake_ingest  # type: ignore[assignment]

    results, skipped, errors = d.pull_and_ingest_all(
        {"GOODBANK1XXX": "A1", "NOIMPL001XXX": "A2", "ERRBANK01XXX": "A3"}
    )
    assert "GOODBANK1XXX" in captured["statements"]
    assert "NOIMPL001XXX" not in captured["statements"]
    assert "ERRBANK01XXX" not in captured["statements"]
    assert skipped == ["NOIMPL001XXX"]
    assert "ERRBANK01XXX" in errors
    assert results == []
