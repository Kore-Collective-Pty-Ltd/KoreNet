"""Tests for the live bank connectivity adapter wiring (#5 live).

Uses a deterministic fake connector so the connector<->reconciliation-registry
mapping is verified without any live bank credentials.
"""

from decimal import Decimal

import pytest

from korenet_infrastructure.banking_rails.base import (
    BankingRailType,
    PaymentRequest,
    PaymentResponse,
    PaymentStatus,
)
from korenet_infrastructure.treasury_clearing.adapters import (
    BankAdapterError,
    BankAdapterRegistry,
    PaymentInstruction,
)
from korenet_infrastructure.treasury_clearing.live_bank_adapters import (
    LiveBankConnectorAdapter,
    register_live_bank_adapter,
    wire_live_bank_adapters,
)
from korenet_infrastructure.treasury_clearing.money import Money


class FakeConnector:
    bank_name = "Fake Bank"
    bic = "FAKEZAJJ"

    def __init__(self, *, balance=None, currency="ZAR", connect_ok=True, txns=None):
        self._balance = balance
        self._currency = currency
        self._connect_ok = connect_ok
        self._txns = txns or []
        self.last_request = None

    def connect(self, credentials):
        assert credentials.get("fail_gated_no_fallback") is True
        return self._connect_ok

    def get_account_balance(self, account_id):
        return {
            "account_id": account_id,
            "currency": self._currency,
            "available_balance": self._balance,
            "booked_balance": self._balance,
            "http_status": 200,
            "status": "CONNECTED",
        }

    def initiate_payment(self, request: PaymentRequest) -> PaymentResponse:
        self.last_request = request
        return PaymentResponse(
            kore_id=request.kore_id,
            uetr=request.uetr,
            rail_payment_id="SB-PMT-123",
            status=PaymentStatus.SETTLED,
            settlement_reference="SETTLE-9",
        )

    def get_account_transactions(self, account_id, *, since=None, currency="ZAR"):
        return {
            "account_id": account_id,
            "currency": currency,
            "transactions": self._txns,
        }


def _instruction(minor=150000, currency="ZAR", rail="RTGS"):
    return PaymentInstruction(
        source_account_ref="ACC-SRC",
        beneficiary_ref="ACC-BEN",
        amount=Money(minor, currency),
        rail=rail,
        uetr="11111111-1111-4111-8111-111111111111",
    )


def test_get_balance_parses_money():
    adapter = LiveBankConnectorAdapter(FakeConnector(balance="1500.00"))
    bal = adapter.get_balance("ACC-1", "ZAR")
    assert bal == Money.of(Decimal("1500.00"), "ZAR")
    assert bal.minor == 150000


def test_get_balance_fail_closed_when_absent():
    adapter = LiveBankConnectorAdapter(FakeConnector(balance=None))
    with pytest.raises(BankAdapterError):
        adapter.get_balance("ACC-1", "ZAR")


def test_get_balance_currency_mismatch_fails():
    adapter = LiveBankConnectorAdapter(FakeConnector(balance="10.00", currency="USD"))
    with pytest.raises(BankAdapterError):
        adapter.get_balance("ACC-1", "ZAR")


def test_get_balance_nested_amount_shape():
    conn = FakeConnector()
    conn.get_account_balance = lambda account_id: {
        "currency": "ZAR",
        "available_balance": {"amount": "42.50", "currency": "ZAR"},
    }
    adapter = LiveBankConnectorAdapter(conn)
    assert adapter.get_balance("ACC-1", "ZAR").minor == 4250


def test_initiate_payment_accepted_mapping():
    conn = FakeConnector()
    adapter = LiveBankConnectorAdapter(conn)
    result = adapter.initiate_payment(_instruction())
    assert result.accepted is True
    assert result.status == "ACSC"
    assert result.provider_ref == "SB-PMT-123"
    # amount mapped to major units on the outgoing request
    assert conn.last_request.amount == pytest.approx(1500.0)
    assert conn.last_request.rail_type == BankingRailType.SAMOS_RTGS


def test_initiate_payment_rejected_mapping():
    conn = FakeConnector()
    conn.initiate_payment = lambda request: PaymentResponse(
        uetr=request.uetr,
        status=PaymentStatus.REJECTED,
        error_message="insufficient funds",
    )
    adapter = LiveBankConnectorAdapter(conn)
    result = adapter.initiate_payment(_instruction())
    assert result.accepted is False
    assert result.status == "RJCT"
    assert "insufficient" in result.reason


def test_initiate_payment_connector_exception_is_indeterminate():
    # A connector exception means the outcome is UNKNOWN: the payment may or
    # may not have reached the rail. Reporting RJCT would fabricate a rejection
    # the bank never issued; the honest ISO 20022 state is PDNG (payment-truth
    # wave-10, idempotency leg lands INDETERMINATE for operator review).
    conn = FakeConnector()

    def _boom(request):
        raise RuntimeError("network down")

    conn.initiate_payment = _boom
    adapter = LiveBankConnectorAdapter(conn)
    result = adapter.initiate_payment(_instruction())
    assert result.accepted is False and result.status == "PDNG"
    assert "network down" in result.reason


def test_fetch_statement_maps_entries():
    txns = [
        {
            "amount": "100.00",
            "currency": "ZAR",
            "creditDebitIndicator": "CRDT",
            "reference": "r1",
        },
        {"amount": "40.00", "currency": "ZAR", "type": "DEBIT", "id": "r2"},
        {
            "amount": "9.99",
            "currency": "USD",
            "creditDebitIndicator": "CRDT",
        },  # filtered
    ]
    adapter = LiveBankConnectorAdapter(FakeConnector(txns=txns))
    entries = adapter.fetch_statement("ACC-1", "ZAR")
    assert len(entries) == 2
    assert entries[0].credit_debit == "CRDT" and entries[0].amount.minor == 10000
    assert entries[1].credit_debit == "DBIT" and entries[1].amount.minor == 4000


def test_fetch_statement_unsupported_connector_fails_closed():
    class NoStatements:
        bank_name = "X"
        bic = "XBIC"

    adapter = LiveBankConnectorAdapter(NoStatements())
    with pytest.raises(BankAdapterError):
        adapter.fetch_statement("ACC-1", "ZAR")
    assert adapter.capabilities()["statement_ingestion"] is False


def test_register_live_adapter_gated_on_connect():
    registry = BankAdapterRegistry(strict_production=True)
    ok = register_live_bank_adapter(registry, FakeConnector(connect_ok=True))
    assert ok is not None and ok.is_production_safe is True
    assert registry.get("FAKEZAJJ").bank_id == "FAKEZAJJ"


def test_register_live_adapter_refuses_when_not_connected():
    registry = BankAdapterRegistry()
    assert (
        register_live_bank_adapter(
            registry, FakeConnector(connect_ok=False), strict=False
        )
        is None
    )
    with pytest.raises(BankAdapterError):
        register_live_bank_adapter(
            registry, FakeConnector(connect_ok=False), strict=True
        )


def test_wire_live_bank_adapters_returns_registered_ids():
    registry = BankAdapterRegistry()
    ids = wire_live_bank_adapters(
        registry, connectors={"FAKE": FakeConnector(connect_ok=True)}, strict=False
    )
    assert ids == ["FAKEZAJJ"]
    # a bank without creds is skipped, not registered
    ids2 = wire_live_bank_adapters(
        registry, connectors={"DOWN": FakeConnector(connect_ok=False)}, strict=False
    )
    assert ids2 == []
