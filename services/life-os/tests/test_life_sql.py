import importlib.util
import hashlib
import json
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from life_sql import LifeSqlStore, checkpoint, restore, canonical


def state(monkeypatch):
    monkeypatch.setenv("LIFE_PERSISTENCE_TEST_MODE", "true")
    spec = importlib.util.spec_from_file_location("life_sql_test_app", ROOT / "app.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_composition_checkpoint_replays_exact_ledger_and_relationships(monkeypatch):
    module = state(monkeypatch)
    document = checkpoint(module.STATE)
    recovered = restore(document, module.LifeState())
    assert recovered.ledger.journal() == module.STATE.ledger.journal()
    assert recovered.ledger.accounts() == module.STATE.ledger.accounts()
    assert recovered.wallets._ledger is recovered.ledger
    assert recovered.escrow._ledger is recovered.ledger
    assert recovered.ledger.validate()
    assert "dev-life-vc-signing-key" not in canonical(document)


def test_unapproved_checkpoint_class_fails_closed(monkeypatch):
    module = state(monkeypatch)
    document = checkpoint(module.STATE)
    document["nodes"][1]["type"] = "os:system"
    with pytest.raises(ValueError, match="Unapproved"):
        restore(document, module.LifeState())


@pytest.mark.parametrize("duration", [
    timedelta(days=7), timedelta(microseconds=-1),
    timedelta(days=2, seconds=3, microseconds=7),
])
def test_checkpoint_preserves_exact_duration(monkeypatch, duration):
    module = state(monkeypatch)
    module.STATE.recovery_duration = duration
    recovered = restore(checkpoint(module.STATE), module.LifeState())
    assert recovered.recovery_duration == duration


def test_checkpoint_rejects_nonrecoverable_payment_predicate(monkeypatch):
    module = state(monkeypatch)
    payer = module.koreid.mint("ACC", "LEDGER", {"holder": "synthetic-payer"})
    payee = module.koreid.mint("ACC", "LEDGER", {"holder": "synthetic-payee"})
    module.STATE.ledger.mint(payer, "2.02", "01b262aa-cb69-44e9-a114-efcc6412c47b")
    engine = module.pgm.ConditionalPaymentEngine(module.STATE.ledger)
    engine.create(payer, payee, "1.01", lambda context: context.get("approved") is True,
                  "01b262aa-cb69-44e9-a114-efcc6412c47b")
    module.STATE.recovery_payment_engine = engine
    with pytest.raises(TypeError, match="Unsupported LIFE checkpoint type: function"):
        checkpoint(module.STATE)


def test_nonempty_declarative_recovery_preserves_decisions_and_credit(monkeypatch):
    module = state(monkeypatch)
    original = module.STATE
    when = datetime(2026, 10, 12, 1, 2, 3, 456789, tzinfo=timezone.utc)
    correlation = "6b3430c7-14bf-413e-a1b6-d13a148d2a9a"
    payer = module.koreid.mint("ACC", "LEDGER", {"holder": "recovery-payer"})
    payee = module.koreid.mint("ACC", "LEDGER", {"holder": "recovery-payee"})
    original.conditional._clock = lambda: when
    original.wallets._clock = lambda: when
    original.credit._clock = lambda: when
    original.ledger.mint(payer, "100.01", correlation)
    wallet = original.wallets.create(payer, daily_cap="30.01")
    original.wallets.create(payee)
    original.wallets.transfer(payer, payee, "1.01", correlation)
    loan = original.credit.open(payer, "20.01", "5.01", correlation)
    payment = original.conditional.create(
        payer, payee, "2.01", module.pgm.ContextEquals("delivery", {"accepted": True}),
        correlation, ttl=timedelta(days=2, microseconds=7),
    )
    document = checkpoint(original)
    template = module.LifeState()
    template.conditional._clock = lambda: when
    template.wallets._clock = lambda: when
    template.credit._clock = lambda: when
    recovered = restore(document, template)
    assert recovered.ledger.accounts() == original.ledger.accounts()
    assert recovered.ledger.journal() == original.ledger.journal()
    assert recovered.wallets._wallets[payer]._spent_today == wallet._spent_today
    assert recovered.wallets._wallets[payer]._window_start == when
    assert vars(recovered.credit.get(loan.id)) == vars(loan)
    assert recovered.credit._ledger is recovered.ledger
    assert recovered.conditional._ledger is recovered.ledger
    assert recovered.ledger._kernel is recovered.kernel
    assert recovered.conditional.get(payment.id).expires_at == when + timedelta(days=2, microseconds=7)
    assert recovered.conditional.get(payment.id).amount == Decimal("2.01")
    for composition in (original, recovered):
        with pytest.raises(module.pgm.ProgrammableMoneyError, match="condition not met"):
            composition.conditional.try_release(payment.id, {"delivery": {"accepted": False}})
        assert composition.conditional.get(payment.id).status == "LOCKED"
        assert composition.conditional.try_release(
            payment.id, {"delivery": {"accepted": True}}
        ).status == "RELEASED"
    assert recovered.ledger.accounts() == original.ledger.accounts()
    assert recovered.ledger.validate()
    assert "dev-life-vc-signing-key" not in canonical(document)


@pytest.mark.parametrize("expected,context,permitted", [
    (None, {}, True), (True, {"value": 1}, True),
    ("accepted", {}, False), (1.25, {"value": 1.25}, True),
    ([1, {"accepted": True}], {"value": [1, {"accepted": True}]}, True),
    ({"accepted": True}, {"value": {"accepted": False}}, False),
])
def test_declarative_condition_matches_http_equality(monkeypatch, expected, context, permitted):
    module = state(monkeypatch)
    condition = module.pgm.ContextEquals("value", expected)
    assert condition.evaluate(context) is permitted
    assert condition.evaluate(context) == (context.get("value") == expected)


@pytest.mark.parametrize("expected", [float("nan"), float("inf"), Decimal("1.01"),
                                     {1: "not-a-json-key"}, lambda context: True])
def test_declarative_condition_rejects_non_data(monkeypatch, expected):
    module = state(monkeypatch)
    with pytest.raises(module.pgm.ProgrammableMoneyError, match="finite JSON"):
        module.pgm.ContextEquals("value", expected)


def test_declarative_condition_does_not_retain_mutable_input(monkeypatch):
    module = state(monkeypatch)
    expected = {"accepted": [True]}
    condition = module.pgm.ContextEquals("delivery", expected)
    expected["accepted"][0] = False
    assert condition.evaluate({"delivery": {"accepted": [True]}})
    assert not condition.evaluate({"delivery": expected})


def test_life_http_condition_is_checkpointable(monkeypatch):
    module = state(monkeypatch)
    payer = module.koreid.mint("ACC", "LEDGER", {"holder": "http-payer"})
    payee = module.koreid.mint("ACC", "LEDGER", {"holder": "http-payee"})
    correlation = "6b3430c7-14bf-413e-a1b6-d13a148d2a9a"
    module.STATE.ledger.mint(payer, "2.02", correlation)
    response = module.conditional_create(module.ConditionalCreateRequest(
        payer=payer, payee=payee, amount="1.01", conditionKey="approved",
        conditionEquals=True, correlationId=correlation,
    ))
    recovered = restore(checkpoint(module.STATE), module.LifeState())
    payment_id = response["payment"]["id"]
    assert type(recovered.conditional._conditions[payment_id]) is module.pgm.ContextEquals
    assert recovered.conditional.try_release(payment_id, {"approved": True}).status == "RELEASED"


def test_recovery_preserves_expiry_refund_boundary(monkeypatch):
    module = state(monkeypatch)
    when = datetime(2026, 10, 12, tzinfo=timezone.utc)
    payer = module.koreid.mint("ACC", "LEDGER", {"holder": "expiry-payer"})
    payee = module.koreid.mint("ACC", "LEDGER", {"holder": "expiry-payee"})
    module.STATE.conditional._clock = lambda: when
    module.STATE.ledger.mint(payer, "2.02", "6b3430c7-14bf-413e-a1b6-d13a148d2a9a")
    payment = module.STATE.conditional.create(
        payer, payee, "1.01", module.pgm.ContextEquals("approved", True),
        "6b3430c7-14bf-413e-a1b6-d13a148d2a9a", ttl=timedelta(microseconds=7),
    )
    recovered = restore(checkpoint(module.STATE), module.LifeState())
    recovered.conditional._clock = lambda: payment.expires_at - timedelta(microseconds=1)
    assert recovered.conditional.refund_if_expired(payment.id).status == "LOCKED"
    recovered.conditional._clock = lambda: payment.expires_at
    assert recovered.conditional.refund_if_expired(payment.id).status == "REFUNDED"
    assert recovered.ledger.balance(payer) == Decimal("2.02")
    assert recovered.ledger.balance(payment.account) == Decimal(0)
    assert recovered.ledger.validate()


def test_restore_rejects_missing_payment_policy(monkeypatch):
    module = state(monkeypatch)
    payer = module.koreid.mint("ACC", "LEDGER", {"holder": "policy-payer"})
    payee = module.koreid.mint("ACC", "LEDGER", {"holder": "policy-payee"})
    module.STATE.ledger.mint(payer, "2.02", "6b3430c7-14bf-413e-a1b6-d13a148d2a9a")
    module.STATE.conditional.create(
        payer, payee, "1.01", module.pgm.ContextEquals("approved", True),
        "6b3430c7-14bf-413e-a1b6-d13a148d2a9a",
    )
    document = checkpoint(module.STATE)
    engine = next(node for node in document["nodes"]
                  if node["type"] == "programmable_money:ConditionalPaymentEngine")
    engine["fields"]["_conditions"] = {"dict": []}
    with pytest.raises(ValueError, match="Nonrecoverable LIFE payment conditions"):
        restore(document, module.LifeState())


class CheckpointConnection:
    def __init__(self, database):
        self.autocommit = False
        self.database = database
        self.pending = None
        self.history = []
        self.rowcount = 1
        self.committed = False
        self.rolled_back = False
        self.closed = False

    def cursor(self):
        return self

    def execute(self, sql, *parameters):
        if sql.startswith("UPDATE"):
            self.pending = (parameters[0], parameters[1], parameters[2])
        elif sql.startswith("INSERT"):
            self.history.append(parameters)
        return self

    def fetchone(self):
        return self.database["row"]

    def commit(self):
        self.database["row"] = self.pending
        self.database["history"].extend(self.history)
        self.committed = True

    def rollback(self):
        self.rolled_back = True

    def close(self):
        self.closed = True


def test_sql_unit_of_work_recovers_after_failed_http_request(monkeypatch):
    module = state(monkeypatch)
    payer = module.koreid.mint("ACC", "LEDGER", {"holder": "failed-payer"})
    payee = module.koreid.mint("ACC", "LEDGER", {"holder": "failed-payee"})
    module.STATE.wallets.create(payer, daily_cap="10.01")
    module.STATE.wallets.create(payee)
    body = canonical(checkpoint(module.STATE))
    database = {"row": (4, body, hashlib.sha256(body.encode()).hexdigest()), "history": []}
    connections = []

    def connect():
        connection = CheckpointConnection(database)
        connections.append(connection)
        return connection

    store = LifeSqlStore(connect, "offline-test-tenant")
    correlation = "6b3430c7-14bf-413e-a1b6-d13a148d2a9a"
    with pytest.raises(module.HTTPException):
        with store.transaction(module.LifeState(), "wallet-transfer", correlation) as working:
            monkeypatch.setattr(module, "STATE", working)
            module.wallet_transfer(module.TransferRequest(
                src=payer, dst=payee, amount="1.01", correlationId=correlation,
            ))
    assert working.wallets._wallets[payer]._spent_today == Decimal("1.01")
    assert connections[0].rolled_back and connections[0].closed
    assert not connections[0].committed
    assert database["row"][0] == 4
    assert database["history"] == []
    with store.transaction(module.LifeState(), "recovery-check", correlation) as recovered:
        assert recovered.wallets._wallets[payer]._spent_today == Decimal(0)
        assert recovered.wallets._wallets[payer]._window_start is None
        assert recovered.ledger.accounts() == restore(json.loads(body), module.LifeState()).ledger.accounts()
        assert recovered.ledger.validate()
    assert connections[1].committed and connections[1].closed
    assert database["row"][0] == 5
    assert len(database["history"]) == 1