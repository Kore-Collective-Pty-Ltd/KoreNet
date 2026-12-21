"""KoreBank core ledger + ISO20022 payments hub — test suite (no stubs).

Run:
    cd services/korebank-ledger
    PYTHONPATH="$PWD" pytest -v
"""

from __future__ import annotations

import os
import sys
from decimal import Decimal

import pytest
from unittest.mock import MagicMock

sys.path.insert(0, os.path.dirname(__file__))

import iso20022  # noqa: E402
from domain import JournalLeg, Ledger, LedgerError, PaymentOrder, PaymentState  # noqa: E402
from money import Money, MoneyError  # noqa: E402
from store import EventStore, ConcurrencyError, decode_event


def test_production_store_requires_database(monkeypatch):
    monkeypatch.delenv("KORENET_SQL_CONNECTION_STRING", raising=False)
    with pytest.raises(RuntimeError, match="SQL Server configuration is required"):
        EventStore()


def test_persisted_event_round_trip():
    ledger = Ledger.create(aggregate_id="roundtrip")
    event = ledger.open_account(account_id="cash", account_type="asset", currency="USD",
                                holder_kore_id="verified-owner", correlation_id="correlation")
    restored = decode_event(event.envelope())
    assert restored == event
    assert Ledger.rehydrate("roundtrip", [restored]).snapshot() == ledger.snapshot()


def test_sql_restart_loads_persisted_stream(monkeypatch):
    import pyodbc
    import json
    monkeypatch.setenv("KORENET_SQL_CONNECTION_STRING", "nonsecret-test-setting")
    connection = MagicMock()
    connection.__enter__.return_value = connection
    monkeypatch.setattr(pyodbc, "connect", lambda *args, **kwargs: connection)
    ledger = Ledger.create(aggregate_id="restart")
    event = ledger.open_account(account_id="cash", account_type="asset", holder_kore_id="test-owner",
                                currency="USD", correlation_id="correlation")
    connection.execute.return_value.fetchall.return_value = [(1, json.dumps(event.envelope()))]
    restored = EventStore().load("restart")
    assert restored == [event]
    assert any("ORDER BY version" in call.args[0] for call in connection.execute.call_args_list)


@pytest.mark.parametrize("failure", ["stale", "commit"])
def test_sql_failures_never_publish_memory_success(monkeypatch, failure):
    import pyodbc
    monkeypatch.setenv("KORENET_SQL_CONNECTION_STRING", "nonsecret-test-setting")
    connection = MagicMock()
    connection.__enter__.return_value = connection
    monkeypatch.setattr(pyodbc, "connect", lambda *args, **kwargs: connection)
    store = EventStore()
    connection.execute.reset_mock()
    connection.execute.return_value.fetchone.return_value = (1, 1) if failure == "stale" else (0, 0)
    if failure == "commit":
        connection.__exit__.side_effect = RuntimeError("lost commit response")
    event = Ledger.create(aggregate_id="failure").open_account(account_id="cash", account_type="asset",
        holder_kore_id="test-owner", currency="USD", correlation_id="correlation")
    with pytest.raises(ConcurrencyError if failure == "stale" else RuntimeError):
        store.append("failure", 0, [event])
    assert store._streams == {}
    statements = [call.args[0] for call in connection.execute.call_args_list]
    assert "SERIALIZABLE" in statements[0]
    assert "UPDLOCK,HOLDLOCK" in statements[1]
    if failure == "stale":
        assert not any(statement.startswith("INSERT") for statement in statements)


# --------------------------------------------------------------------------- money

def test_money_exact_decimal_and_scale():
    m = Money.of("100.00", "USD")
    assert m.amount == Decimal("100.00")
    assert m.to_string() == "100.00"
    assert Money.of("100", "JPY").to_string() == "100"


def test_money_rejects_float_and_bad_scale():
    with pytest.raises(MoneyError):
        Money.of(100.5, "USD")          # float refused
    with pytest.raises(MoneyError):
        Money(Decimal("1.999"), "USD")  # sub-cent dust on a 2-dp currency
    with pytest.raises(MoneyError):
        Money.of("1", "XYZ")            # unsupported currency


def test_money_arithmetic_currency_checked():
    assert (Money.of("10.00", "USD") + Money.of("5.25", "USD")).to_string() == "15.25"
    with pytest.raises(MoneyError):
        Money.of("10.00", "USD") + Money.of("5.00", "EUR")


# --------------------------------------------------------------------------- iso20022

def test_iban_mod97_real():
    assert iso20022.validate_iban("GB82 WEST 1234 5698 7654 32") is True   # canonical valid
    assert iso20022.validate_iban("DE89370400440532013000") is True
    assert iso20022.validate_iban("GB82WEST12345698765433") is False       # bad check


def test_bic_validation():
    assert iso20022.validate_bic("DEUTDEFF") is True       # 8-char
    assert iso20022.validate_bic("DEUTDEFF500") is True    # 11-char w/ branch
    assert iso20022.validate_bic("DEUT") is False


def test_uetr_is_uuid4():
    import uuid
    assert uuid.UUID(iso20022.generate_uetr()).version == 4


def test_build_pacs008_valid_and_invalid():
    uetr = iso20022.generate_uetr()
    xml = iso20022.build_pacs008(
        msg_id="MSG1", uetr=uetr, amount=Money.of("1000.00", "EUR"),
        debtor_name="Alice", debtor_iban="DE89370400440532013000",
        debtor_agent_bic="DEUTDEFF", creditor_name="Bob",
        creditor_iban="GB82WEST12345698765432", creditor_agent_bic="NWBKGB2L",
        remittance_info="Invoice 42")
    assert "<UETR>" + uetr in xml
    assert 'Ccy="EUR"' in xml and "1000.00" in xml
    assert "urn:iso:std:iso:20022:tech:xsd:pacs.008" in xml
    with pytest.raises(iso20022.Iso20022Error):
        iso20022.build_pacs008(
            msg_id="M", uetr=uetr, amount=Money.of("1.00", "EUR"),
            debtor_name="A", debtor_iban="BADIBAN", debtor_agent_bic="DEUTDEFF",
            creditor_name="B", creditor_iban="GB82WEST12345698765432",
            creditor_agent_bic="NWBKGB2L")


def test_build_pacs002_status():
    uetr = iso20022.generate_uetr()
    xml = iso20022.build_pacs002(msg_id="S1", original_msg_id="MSG1", uetr=uetr, status="ACSP")
    assert "<TxSts>ACSP</TxSts>" in xml
    with pytest.raises(iso20022.Iso20022Error):
        iso20022.build_pacs002(msg_id="S1", original_msg_id="M", uetr=uetr, status="NOPE")


# --------------------------------------------------------------------------- double-entry ledger

def _funded_ledger() -> Ledger:
    led = Ledger.create(aggregate_id="L1")
    led.open_account(account_id="cash", account_type="asset", currency="USD",
                     holder_kore_id="k", correlation_id="c")
    led.open_account(account_id="equity", account_type="equity", currency="USD",
                     holder_kore_id="k", correlation_id="c")
    led.open_account(account_id="customer", account_type="liability", currency="USD",
                     holder_kore_id="k", correlation_id="c")
    return led


def test_balanced_journal_updates_balances():
    led = _funded_ledger()
    # capital injection: debit cash 1000, credit equity 1000
    led.post_journal(journal_id="j1", narrative="capital",
                     legs=[JournalLeg("cash", "debit", Money.of("1000.00", "USD")),
                           JournalLeg("equity", "credit", Money.of("1000.00", "USD"))],
                     correlation_id="c")
    assert led.balance_of("cash").to_string() == "1000.00"      # asset debit-normal +
    assert led.balance_of("equity").to_string() == "1000.00"    # equity credit-normal +


def test_unbalanced_journal_rejected():
    led = _funded_ledger()
    with pytest.raises(LedgerError):
        led.post_journal(journal_id="j", narrative="bad",
                         legs=[JournalLeg("cash", "debit", Money.of("100.00", "USD")),
                               JournalLeg("equity", "credit", Money.of("99.00", "USD"))],
                         correlation_id="c")


def test_overdraft_beyond_limit_rejected():
    led = _funded_ledger()
    # try to move 500 out of cash (currently 0, no overdraft) -> debit customer, credit cash
    with pytest.raises(LedgerError):
        led.post_journal(journal_id="j", narrative="overdraw",
                         legs=[JournalLeg("customer", "debit", Money.of("500.00", "USD")),
                               JournalLeg("cash", "credit", Money.of("500.00", "USD"))],
                         correlation_id="c")


def test_frozen_account_blocks_posting():
    led = _funded_ledger()
    led.freeze_account(account_id="cash", reason="hold", correlation_id="c")
    with pytest.raises(LedgerError):
        led.post_journal(journal_id="j", narrative="x",
                         legs=[JournalLeg("cash", "debit", Money.of("1.00", "USD")),
                               JournalLeg("equity", "credit", Money.of("1.00", "USD"))],
                         correlation_id="c")


def test_ledger_rehydration_matches():
    led = _funded_ledger()
    events = []
    led2 = Ledger.create(aggregate_id="L2")
    e1 = led2.open_account(account_id="a", account_type="asset", currency="USD",
                           holder_kore_id="k", correlation_id="c")
    e2 = led2.open_account(account_id="b", account_type="equity", currency="USD",
                           holder_kore_id="k", correlation_id="c")
    e3 = led2.post_journal(journal_id="j", narrative="n",
                           legs=[JournalLeg("a", "debit", Money.of("50.00", "USD")),
                                 JournalLeg("b", "credit", Money.of("50.00", "USD"))],
                           correlation_id="c")
    rebuilt = Ledger.rehydrate("L2", [e1, e2, e3])
    assert rebuilt.snapshot() == led2.snapshot()


# --------------------------------------------------------------------------- payment (propose-only)

def test_payment_lifecycle_is_propose_only():
    po, _ = PaymentOrder.draft(
        amount=Money.of("2500.00", "EUR"), debtor_iban="DE89370400440532013000",
        debtor_agent_bic="DEUTDEFF", creditor_name="Bob",
        creditor_iban="GB82WEST12345698765432", creditor_agent_bic="NWBKGB2L",
        remittance_info="salary", correlation_id="c")
    assert po.state == PaymentState.DRAFT
    assert len(po.uetr) == 36  # UETR minted
    po.validate(correlation_id="c")
    assert po.state == PaymentState.VALIDATED
    po.propose(pacs008="<xml/>", runbook_id="RB-PAYMENT-EXECUTE-001", correlation_id="c")
    assert po.state == PaymentState.PROPOSED
    assert po.runbook_id == "RB-PAYMENT-EXECUTE-001"
    # PROPOSED is terminal — there is NO execute() method / transition
    assert not hasattr(po, "execute")


def test_payment_cannot_propose_before_validate():
    po, _ = PaymentOrder.draft(
        amount=Money.of("1.00", "EUR"), debtor_iban="DE89370400440532013000",
        debtor_agent_bic="DEUTDEFF", creditor_name="B",
        creditor_iban="GB82WEST12345698765432", creditor_agent_bic="NWBKGB2L",
        remittance_info="", correlation_id="c")
    with pytest.raises(LedgerError):
        po.propose(pacs008="<xml/>", runbook_id="RB", correlation_id="c")


def test_payment_rejects_bad_iban():
    with pytest.raises(LedgerError):
        PaymentOrder.draft(
            amount=Money.of("1.00", "EUR"), debtor_iban="NOTANIBAN",
            debtor_agent_bic="DEUTDEFF", creditor_name="B",
            creditor_iban="GB82WEST12345698765432", creditor_agent_bic="NWBKGB2L",
            remittance_info="", correlation_id="c")
