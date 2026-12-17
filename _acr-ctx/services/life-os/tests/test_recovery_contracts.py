"""Offline evidence of information required by explicit LIFE recovery adapters."""

import importlib.util
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
import sys

import pytest


ROOT = Path(__file__).resolve().parents[1]
WHEN = datetime(2026, 10, 12, tzinfo=timezone.utc)
CORRELATION = "e6d7a352-4977-4d63-a8c3-260f42e6600e"


@pytest.fixture
def life(monkeypatch):
    monkeypatch.syspath_prepend(str(ROOT.parent / "shared"))
    specification = importlib.util.spec_from_file_location(
        "_life_recovery_contract_tests", ROOT / "app.py"
    )
    module = importlib.util.module_from_spec(specification)
    monkeypatch.setitem(sys.modules, specification.name, module)
    specification.loader.exec_module(module)
    return module


def account(life, name):
    return life.koreid.mint("ACC", "LEDGER", {"holder": name}, when=WHEN)


def ledger(life, events):
    return life.ml.MonetaryLedger(
        "LIFE", 1_000_000_000, clock=lambda: WHEN,
        event_sink=lambda subject, body: events.append((subject, body)),
    )


def test_conditional_events_cannot_distinguish_release_predicates(life):
    captured = []
    engines = []
    payments = []
    payer, payee = account(life, "payer"), account(life, "payee")
    for expected in ("accepted", "rejected"):
        events = []
        book = ledger(life, events)
        book.mint(payer, "10.01", CORRELATION)
        engine = life.pgm.ConditionalPaymentEngine(
            book, clock=lambda: WHEN,
            event_sink=lambda subject, body: events.append((subject, body)),
        )
        predicate = lambda context, expected=expected: context.get("delivery") == expected
        payment = engine.create(payer, payee, "1.01", predicate, CORRELATION)
        captured.append(list(events))
        engines.append(engine)
        payments.append(payment)
    assert captured[0] == captured[1]
    assert payments[0].as_dict() == payments[1].as_dict()
    assert engines[0].try_release(payments[0].id, {"delivery": "accepted"}).status == "RELEASED"
    with pytest.raises(life.pgm.ProgrammableMoneyError, match="condition not met"):
        engines[1].try_release(payments[1].id, {"delivery": "accepted"})


def test_failed_wallet_transfer_changes_cap_without_transfer_event(life):
    events = []
    book = ledger(life, events)
    wallets = life.wt.WalletService(
        book, clock=lambda: WHEN,
        event_sink=lambda subject, body: events.append((subject, body)),
    )
    source, destination = account(life, "source"), account(life, "destination")
    wallet = wallets.create(source, daily_cap="10.00")
    wallets.create(destination)
    before = list(events)
    with pytest.raises(life.ml.LedgerError, match="insufficient balance"):
        wallets.transfer(source, destination, "1.01", CORRELATION)
    assert wallet._spent_today == Decimal("1.01")
    assert wallet._window_start == WHEN
    assert "window_start" not in wallets.view(source)
    assert events == before
    assert book.journal() == []


def test_credit_events_omit_required_recovery_fields(life):
    events = []
    book = ledger(life, events)
    borrower, pool = account(life, "borrower"), account(life, "pool")
    book.mint(borrower, "100.00", CORRELATION)
    book.mint(pool, "100.00", CORRELATION)
    engine = life.cc.CreditEngine(
        book, pool, clock=lambda: WHEN,
        event_sink=lambda subject, body: events.append((subject, body)),
    )
    loan = engine.open(borrower, "10.00", "1.01", CORRELATION)
    event = next(body for subject, body in events if subject == "credit.opened")
    assert event == loan.as_dict()
    for field in ("opened_at", "last_accrued_at", "collateral_account",
                  "rate_bps_per_day", "correlation_id"):
        assert hasattr(loan, field)
        assert field not in event


def test_new_composition_does_not_recover_mutated_state(life):
    original = life.LifeState()
    holder = account(life, "restart-holder")
    original.ledger.mint(holder, "1.01", CORRELATION)
    original.revocation.revoke("test-credential", "offline-contract-check")
    assert original.limiter.allow("restart-bucket")
    restarted = life.LifeState()
    assert original.ledger.balance(holder) == Decimal("1.01")
    assert restarted.ledger.balance(holder) == Decimal(0)
    assert original.revocation.is_revoked("test-credential")
    assert not restarted.revocation.is_revoked("test-credential")
    assert "restart-bucket" in original.limiter._buckets
    assert "restart-bucket" not in restarted.limiter._buckets
    assert original.ledger.validate() and restarted.ledger.validate()