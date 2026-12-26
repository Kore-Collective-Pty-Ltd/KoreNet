"""Tests for the Barclays and Deutsche Bank API-key rails.

The tests never call a bank endpoint: the shared HTTP transport is replaced and
credential resolution, payload selection, fail-closed auth and truthful status
mapping are asserted locally.
"""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from korenet_infrastructure.banking_rails import api_key_bank_connector
from korenet_infrastructure.banking_rails import base as rail_base
from korenet_infrastructure.banking_rails.barclays_connector import (
    BARCLAYS_DOMESTIC_PAYMENTS_PATH,
    BarclaysConnector,
)
from korenet_infrastructure.banking_rails.base import (
    BankingRailType,
    PaymentRequest,
    PaymentStatus,
)
from korenet_infrastructure.banking_rails.deutsche_bank_connector import (
    DEUTSCHE_PAYMENT_INITIATION_BASE,
    DeutscheBankConnector,
)


def _allow_dispatch(monkeypatch: pytest.MonkeyPatch) -> dict:
    state = {"outcomes": []}
    idem = SimpleNamespace(
        new_payment_guard=lambda: object(),
        claim_or_none=lambda guard, payment_id, instruction, *, channel: (
            SimpleNamespace(status="proceed", detail=""),
            None,
        ),
        finish_leg=lambda guard, payment_id, instruction, outcome, detail="": state[
            "outcomes"
        ].append(outcome),
        STATUS_REJECTED="rejected",
        STATUS_ACKNOWLEDGED="acknowledged",
        STATUS_INDETERMINATE="indeterminate",
    )
    monkeypatch.setattr(rail_base, "_connector_idempotency", lambda: idem)
    return state


def _request(**overrides) -> PaymentRequest:
    data = {
        "kore_id": "KORE-API-KEY-RAIL-001",
        "uetr": "8ac4a5dd-93d4-4b32-9f50-a8de6f2f6f91",
        "sender_name": "KoreNet Treasury",
        "sender_account": "12345678",
        "sender_bic": "BARCGB22",
        "sender_branch": "203003",
        "beneficiary_name": "Beneficiary Ltd",
        "beneficiary_account": "87654321",
        "beneficiary_bic": "LOYDGB2L",
        "beneficiary_branch": "309634",
        "amount": 1250.75,
        "currency": "GBP",
        "payment_reference": "INV-API-KEY-001",
        "remittance_info": "API rail test",
        "rail_type": BankingRailType.FPS,
    }
    data.update(overrides)
    return PaymentRequest(**data)


@pytest.fixture(autouse=True)
def clean_env(monkeypatch: pytest.MonkeyPatch):
    for name in (
        "BARCLAYS_API_KEY",
        "BARCLAYS_QUANTUM_API_KEY",
        "BARCLAYS_API_MODE",
        "BARCLAYS_API_BASE",
        "BARCLAYS_API_BASE_URL",
        "BARCLAYS_PAYMENTS_PATH",
        "BARCLAYS_PAYMENT_PATH",
        "BARCLAYS_QUANTUM_PAYMENTS_PATH",
        "BARCLAYS_INTERNATIONAL_PAYMENTS_PATH",
        "BARCLAYS_STATUS_PATH_TEMPLATE",
        "BARCLAYS_STATUS_PATH",
        "BARCLAYS_TOKEN_URL",
        "BARCLAYS_CLIENT_ID",
        "BARCLAYS_CLIENT_SECRET",
        "DEUTSCHEBANK_API_KEY",
        "DEUTSCHE_BANK_API_KEY",
        "DEUTSCHEBANK_API_BASE",
        "DEUTSCHEBANK_API_BASE_URL",
        "DEUTSCHE_BANK_API_BASE",
        "DEUTSCHE_BANK_API_BASE_URL",
        "DEUTSCHEBANK_TOKEN_URL",
        "DEUTSCHEBANK_CLIENT_ID",
        "DEUTSCHEBANK_CLIENT_SECRET",
        "BANK_API_KEYS",
        "KORENET_PRODUCTION",
    ):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("KORENET_PRODUCTION", "1")
    monkeypatch.setattr(
        api_key_bank_connector, "_event_bus_publish", lambda topic, event: True
    )


def test_barclays_connects_with_issued_api_key(monkeypatch):
    monkeypatch.setenv("BARCLAYS_API_KEY", "barclays-issued-key")
    connector = BarclaysConnector()

    assert connector.connect({}) is True
    assert connector.connected is True
    assert connector.connectivity_status == "CONNECTED_API_KEY"
    assert connector._api_key == "barclays-issued-key"
    assert connector._api_base_url == "https://api.barclays.com"


def test_deutsche_connects_from_bank_api_keys_bundle(monkeypatch):
    monkeypatch.setenv(
        "BANK_API_KEYS",
        json.dumps({"deutschebank": "db-issued-key", "barclays": "other-key"}),
    )
    monkeypatch.setenv("DEUTSCHEBANK_API_BASE_URL", "https://db-api.example.test/v2")
    connector = DeutscheBankConnector()

    assert connector.connect({}) is True
    assert connector._api_key == "db-issued-key"
    assert connector._api_base_url == "https://db-api.example.test/v2"


def test_missing_api_key_fails_closed(monkeypatch):
    connector = BarclaysConnector()
    with pytest.raises(ConnectionError, match="API credential missing"):
        connector.connect({})
    assert connector.connected is False
    assert connector.connectivity_status == "DISCONNECTED"


def test_barclays_dispatches_domestic_payment_with_api_key(monkeypatch):
    _allow_dispatch(monkeypatch)
    monkeypatch.setenv("BARCLAYS_API_KEY", "barclays-issued-key")
    connector = BarclaysConnector()
    connector.connect({})
    calls = []

    def fake_post(url, payload, token="", timeout=15, extra_headers=None):
        calls.append((url, payload, token, extra_headers))
        return {
            "status_code": 201,
            "ok": True,
            "body": json.dumps(
                {
                    "domesticPaymentId": "BARC-DOM-001",
                    "transactionStatus": "ACCP",
                    "confirmationNumber": "BARC-CONF-001",
                }
            ),
        }

    monkeypatch.setattr(connector, "_http_post", fake_post)
    response = connector.initiate_payment(_request())

    assert response.status == PaymentStatus.ACKNOWLEDGED
    assert response.rail_payment_id == "BARC-DOM-001"
    assert response.confirmation_number == "BARC-CONF-001"
    url, payload, _, headers = calls[0]
    assert url == "https://api.barclays.com" + BARCLAYS_DOMESTIC_PAYMENTS_PATH
    assert headers == {"x-api-key": "barclays-issued-key"}
    initiation = payload["Data"]["Initiation"]
    assert initiation["LocalInstrument"] == "UK.OBIE.FPS"
    assert initiation["EndToEndIdentification"] == _request().uetr


def test_barclays_quantum_mode_connects_with_bearer_key(monkeypatch):
    monkeypatch.setenv("BARCLAYS_API_MODE", "quantum")
    monkeypatch.setenv("BARCLAYS_QUANTUM_API_KEY", "quantum-bearer-key")
    monkeypatch.setenv("BARCLAYS_API_BASE_URL", "https://api.barclays.com/quantum/v1")
    connector = BarclaysConnector()

    assert connector.connect({}) is True
    assert connector._api_mode == "quantum"
    assert connector._payment_path == "/payments/quantum"
    assert connector._auth_headers() == {
        "Authorization": "Bearer quantum-bearer-key",
        "X-Quantum-Protocol": "FIDO3-Biometric",
    }


def test_barclays_quantum_dispatch_uses_signed_quantum_payload(monkeypatch):
    _allow_dispatch(monkeypatch)
    monkeypatch.setenv("BARCLAYS_API_MODE", "quantum")
    monkeypatch.setenv("BARCLAYS_QUANTUM_API_KEY", "quantum-bearer-key")
    monkeypatch.setenv("BARCLAYS_API_BASE_URL", "https://api.barclays.com/quantum/v1")
    connector = BarclaysConnector()
    connector.connect({})
    calls = []

    def fake_post(url, payload, token="", timeout=15, extra_headers=None):
        calls.append((url, payload, token, extra_headers))
        return {
            "status_code": 200,
            "ok": True,
            "body": json.dumps(
                {
                    "paymentReference": "BARC-QUANTUM-001",
                    "status": "COMPLETED",
                    "transactionHash": "0xabc123",
                }
            ),
        }

    monkeypatch.setattr(connector, "_http_post", fake_post)
    signatures = [
        {
            "signer": "Bryan",
            "signature": "sig-one",
            "quantum_proof": "proof-one",
            "biometric_hash": "bio-one",
        },
        {
            "signer": "General_Benjii",
            "signature": "sig-two",
            "quantum_proof": "proof-two",
            "biometric_hash": "bio-two",
        },
    ]
    request = _request(
        metadata={"vault_id": "VAULT-001", "quantum_signatures": signatures}
    )
    response = connector.initiate_payment(request)

    assert response.status == PaymentStatus.COMPLETED
    assert response.rail_payment_id == "BARC-QUANTUM-001"
    assert response.confirmation_number == "0xabc123"
    url, payload, _, headers = calls[0]
    assert url == "https://api.barclays.com/quantum/v1/payments/quantum"
    assert headers["Authorization"] == "Bearer quantum-bearer-key"
    assert payload["vault_id"] == "VAULT-001"
    assert payload["destination_account"] == request.beneficiary_account
    assert payload["payment_type"] == request.rail_type.value
    assert payload["quantum_signatures"][0]["signer"] == "Bryan"


def test_barclays_quantum_dispatch_rejects_missing_signatures(monkeypatch):
    _allow_dispatch(monkeypatch)
    monkeypatch.setenv("BARCLAYS_API_MODE", "quantum")
    monkeypatch.setenv("BARCLAYS_QUANTUM_API_KEY", "quantum-bearer-key")
    connector = BarclaysConnector()
    connector.connect({})
    monkeypatch.setattr(
        connector,
        "_http_post",
        lambda *args, **kwargs: pytest.fail("payment reached transport"),
    )

    response = connector.initiate_payment(_request(metadata={"vault_id": "VAULT-001"}))

    assert response.status == PaymentStatus.REJECTED
    assert response.error_code == "VALIDATION_ERROR"
    assert "at least two quantum_signatures" in response.error_message


def test_deutsche_dispatches_sepa_payment_with_api_key(monkeypatch):
    _allow_dispatch(monkeypatch)
    monkeypatch.setenv("DEUTSCHEBANK_API_KEY", "db-issued-key")
    connector = DeutscheBankConnector()
    connector.connect({"api_base_url": "https://db-api.example.test"})
    calls = []

    def fake_post(url, payload, token="", timeout=15, extra_headers=None):
        calls.append((url, payload, token, extra_headers))
        return {
            "status_code": 201,
            "ok": True,
            "body": json.dumps(
                {
                    "paymentId": "DB-PMT-001",
                    "status": "ACCP",
                    "reference": "DB-REF-001",
                }
            ),
        }

    monkeypatch.setattr(connector, "_http_post", fake_post)
    request = _request(
        uetr="2f861c1c-6464-4f38-938e-cd8dbbf95cf6",
        sender_bic="DEUTDEFF",
        sender_account="DE89370400440532013000",
        beneficiary_bic="COBADEFF",
        beneficiary_account="DE75512108001245126199",
        amount=2500.00,
        currency="EUR",
        rail_type=BankingRailType.SEPA_SCT,
    )
    response = connector.initiate_payment(request)

    assert response.status == PaymentStatus.ACKNOWLEDGED
    assert response.rail_payment_id == "DB-PMT-001"
    assert response.rail_reference == "DB-REF-001"
    url, payload, _, headers = calls[0]
    assert url == (
        "https://db-api.example.test"
        + DEUTSCHE_PAYMENT_INITIATION_BASE
        + "/sepa-credit-transfers"
    )
    assert headers == {"x-api-key": "db-issued-key"}
    assert payload["paymentProduct"] == "sepa-credit-transfers"
    assert payload["endToEndIdentification"] == request.uetr


def test_bank_api_rejection_is_returned_without_fabricated_reference(monkeypatch):
    state = _allow_dispatch(monkeypatch)
    monkeypatch.setenv("BARCLAYS_API_KEY", "barclays-issued-key")
    connector = BarclaysConnector()
    connector.connect({})
    monkeypatch.setattr(
        connector,
        "_http_post",
        lambda *args, **kwargs: {
            "status_code": 400,
            "ok": False,
            "body": json.dumps({"error": "invalid-account"}),
        },
    )

    response = connector.initiate_payment(
        _request(uetr="7a3f13d8-887f-45b0-8b4f-4031b050e8e0")
    )

    assert response.status == PaymentStatus.REJECTED
    assert response.error_code == "BANK_API_REJECTED"
    assert not response.rail_payment_id
    assert not response.confirmation_number
    assert not response.settlement_reference
    assert state["outcomes"] == ["rejected"]


def test_sepa_instant_limit_rejects_before_transport(monkeypatch):
    _allow_dispatch(monkeypatch)
    monkeypatch.setenv("DEUTSCHEBANK_API_KEY", "db-issued-key")
    connector = DeutscheBankConnector()
    connector.connect({})
    monkeypatch.setattr(
        connector,
        "_http_post",
        lambda *args, **kwargs: pytest.fail("payment reached transport"),
    )

    response = connector.initiate_payment(
        _request(
            uetr="0c3de34a-aa0f-4fc7-b27f-8ea1cb5f9ce9",
            sender_bic="DEUTDEFF",
            currency="EUR",
            amount=100_001,
            rail_type=BankingRailType.SEPA_INST,
        )
    )

    assert response.status == PaymentStatus.REJECTED
    assert response.error_code == "VALIDATION_ERROR"
    assert "100,000" in response.error_message


def test_supported_rails_are_bank_specific():
    assert BankingRailType.FPS in BarclaysConnector().get_supported_rails()
    assert BankingRailType.CHAPS in BarclaysConnector().get_supported_rails()
    assert BankingRailType.SEPA_SCT in DeutscheBankConnector().get_supported_rails()
    assert BankingRailType.TARGET2 in DeutscheBankConnector().get_supported_rails()
