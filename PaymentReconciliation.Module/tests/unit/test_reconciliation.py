"""
Unit tests for reconciliation service
Tests exact match, partial payment, and overpayment scenarios
"""

import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "src"))
os.environ.setdefault("DATABASE_URL", "sqlite:///test_reconciliation.db")

from models.reconciliation_models import (
    LedgerEntry,
    LedgerStatus,
    Settlement,
    get_session,
    init_db,
)
from services.reconciliation_service import attempt_match


@pytest.fixture(scope="module")
def setup_db():
    """Initialize test database"""
    os.environ["DATABASE_URL"] = "sqlite:///test_reconciliation.db"
    init_db()
    yield
    if os.path.exists("test_reconciliation.db"):
        os.remove("test_reconciliation.db")


@pytest.fixture
def session(setup_db):
    """Get database session"""
    sess = get_session()
    yield sess
    sess.query(LedgerEntry).delete()
    sess.query(Settlement).delete()
    sess.commit()
    sess.close()


def test_exact_match(session):
    """Test exact match between settlement and ledger entry"""
    ledger = LedgerEntry(
        customer_ref="INV-001",
        account_number="12345",
        provider="fnb",
        amount=1000.0,
        currency="ZAR",
        status=LedgerStatus.PENDING,
    )
    session.add(ledger)
    session.commit()

    settlement = Settlement(
        provider="fnb",
        provider_transaction_id="TX-001",
        account_number="12345",
        amount=1000.0,
        currency="ZAR",
        status="SUCCESS",
    )
    session.add(settlement)
    session.commit()

    matched = attempt_match(session, settlement)

    assert matched is True
    assert settlement.matched is True
    assert settlement.ledger_entry_id == ledger.id

    session.refresh(ledger)
    assert ledger.status == LedgerStatus.SETTLED
    assert ledger.settled_amount == 1000.0


def test_partial_payment(session):
    """Test partial payment scenario"""
    ledger = LedgerEntry(
        customer_ref="INV-002",
        account_number="12345",
        provider="capitec",
        amount=1000.0,
        currency="ZAR",
        status=LedgerStatus.PENDING,
    )
    session.add(ledger)
    session.commit()

    settlement = Settlement(
        provider="capitec",
        provider_transaction_id="TX-002",
        account_number="12345",
        amount=500.0,
        currency="ZAR",
        status="SUCCESS",
    )
    session.add(settlement)
    session.commit()

    matched = attempt_match(session, settlement)

    assert matched is True
    assert settlement.matched is True

    session.refresh(ledger)
    assert ledger.status == LedgerStatus.PARTIAL
    assert ledger.settled_amount == 500.0


def test_overpayment(session):
    """Test overpayment scenario"""
    ledger = LedgerEntry(
        customer_ref="INV-003",
        account_number="12345",
        provider="absa",
        amount=1000.0,
        currency="ZAR",
        status=LedgerStatus.PENDING,
    )
    session.add(ledger)
    session.commit()

    settlement = Settlement(
        provider="absa",
        provider_transaction_id="TX-003",
        account_number="12345",
        amount=1500.0,
        currency="ZAR",
        status="SUCCESS",
    )
    session.add(settlement)
    session.commit()

    matched = attempt_match(session, settlement)

    assert matched is True
    assert settlement.matched is True

    session.refresh(ledger)
    assert ledger.status == LedgerStatus.SETTLED
    assert ledger.settled_amount == 1000.0


def test_no_match(session):
    """Test settlement with no matching ledger entry"""
    settlement = Settlement(
        provider="standardbank",
        provider_transaction_id="TX-004",
        account_number="99999",
        amount=1000.0,
        currency="ZAR",
        status="SUCCESS",
    )
    session.add(settlement)
    session.commit()

    matched = attempt_match(session, settlement)

    assert matched is False
    assert settlement.matched is False
    assert settlement.ledger_entry_id is None


def test_multi_provider(session):
    """Test that providers are isolated"""
    ledger_fnb = LedgerEntry(
        customer_ref="INV-005",
        account_number="12345",
        provider="fnb",
        amount=1000.0,
        currency="ZAR",
        status=LedgerStatus.PENDING,
    )
    session.add(ledger_fnb)
    session.commit()

    settlement_capitec = Settlement(
        provider="capitec",
        provider_transaction_id="TX-005",
        account_number="12345",
        amount=1000.0,
        currency="ZAR",
        status="SUCCESS",
    )
    session.add(settlement_capitec)
    session.commit()

    matched = attempt_match(session, settlement_capitec)

    assert matched is False
    assert settlement_capitec.matched is False
