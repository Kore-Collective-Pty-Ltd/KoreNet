from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from korenet_infrastructure.banking_rails.base import PaymentRequest, PaymentStatus
from korenet_infrastructure.banking_rails.euroclear_connector import EuroclearConnector


def _credentials(tmp_path):
    certificate = tmp_path / "client.crt"
    private_key = tmp_path / "client.key"
    certificate.write_text("test-certificate", encoding="utf-8")
    private_key.write_text("test-private-key", encoding="utf-8")
    return {
        "euroclear_client_id": "client-id",
        "euroclear_client_secret": "client-secret",
        "euroclear_auth_url": "https://sandbox.euroclear.example/oauth2/token",
        "euroclear_api_base": "https://sandbox.euroclear.example/settlement/v1",
        "euroclear_client_cert_path": str(certificate),
        "euroclear_client_key_path": str(private_key),
    }


def _request() -> PaymentRequest:
    return PaymentRequest(
        kore_id="KORE-EUROCLEAR-001",
        uetr="11111111-1111-4111-8111-111111111111",
        idempotency_key="idem-euroclear-001",
        sender_account="DEBTOR-001",
        beneficiary_account="CREDITOR-001",
        beneficiary_bic="MGTCBEBEECL",
        amount=0.1,
        currency="EUR",
        payment_reference="NCD-DVP-001",
        metadata={"settlement_date": "2026-08-20"},
    )


def test_missing_configuration_fails_closed(monkeypatch) -> None:
    for name in (
        "EUROCLEAR_CLIENT_ID",
        "EUROCLEAR_CLIENT_SECRET",
        "EUROCLEAR_AUTH_URL",
        "EUROCLEAR_API_BASE",
        "EUROCLEAR_CLIENT_CERT_PATH",
        "EUROCLEAR_CLIENT_KEY_PATH",
    ):
        monkeypatch.delenv(name, raising=False)
    connector = EuroclearConnector()

    assert connector.connect({}) is False
    assert connector.connected is False
    # Unprovisioned credentials report UNPROVISIONED (never-onboarded) — a
    # fail-closed state distinct from BLOCKED_AUTH_OR_TRANSPORT (provisioned
    # but actively refused).
    assert connector.connectivity_status == "UNPROVISIONED"


def test_connect_requires_real_oauth_token_and_mtls(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("KORE_LICK_HMAC_KEY", "test-lick-key")
    connector = EuroclearConnector()
    monkeypatch.setattr(
        connector,
        "_http_post_form",
        lambda *args, **kwargs: {
            "ok": True,
            "status_code": 200,
            "body": {"access_token": "provider-token", "expires_in": 300},
        },
    )

    assert connector.connect(_credentials(tmp_path)) is True
    assert connector.connected is True
    assert connector.connectivity_status == "CONNECTED"


def test_submission_rejects_2xx_without_provider_instruction_id(
    tmp_path, monkeypatch
) -> None:
    monkeypatch.setenv("KORE_LICK_HMAC_KEY", "test-lick-key")
    connector = EuroclearConnector()
    connector._connected = True
    connector._oauth_token = "provider-token"
    connector._token_expiry = datetime.now(timezone.utc) + timedelta(minutes=5)
    for key, value in _credentials(tmp_path).items():
        setattr(connector, "_" + key.removeprefix("euroclear_"), value)
    captured = {}

    def post(url, payload, token="", timeout=15):
        captured.update(payload)
        return {"ok": True, "status_code": 202, "body": {"status": "RECEIVED"}}

    monkeypatch.setattr(connector, "_http_post", post)
    result = connector.initiate_payment(_request())

    assert captured["amount"] == "0.1"
    assert result.status == PaymentStatus.FAILED
    assert result.rail_payment_id == ""
    assert result.error_code == "EUROCLEAR_PROVIDER_ID_MISSING"


def test_submission_accepts_only_provider_instruction_id(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("KORE_LICK_HMAC_KEY", "test-lick-key")
    connector = EuroclearConnector()
    connector._connected = True
    connector._oauth_token = "provider-token"
    connector._token_expiry = datetime.now(timezone.utc) + timedelta(minutes=5)
    for key, value in _credentials(tmp_path).items():
        setattr(connector, "_" + key.removeprefix("euroclear_"), value)
    monkeypatch.setattr(
        connector,
        "_http_post",
        lambda *args, **kwargs: {
            "ok": True,
            "status_code": 202,
            "body": {"instructionId": "EUROCLEAR-ISSUED-42", "reference": "REF-42"},
        },
    )

    result = connector.initiate_payment(_request())

    assert result.status == PaymentStatus.SUBMITTED
    assert result.rail_payment_id == "EUROCLEAR-ISSUED-42"
    assert result.rail_reference == "REF-42"


def test_confirmation_without_provider_reference_is_rejected(
    tmp_path, monkeypatch
) -> None:
    monkeypatch.setenv("KORE_LICK_HMAC_KEY", "test-lick-key")
    connector = EuroclearConnector()
    connector._oauth_token = "provider-token"
    connector._token_expiry = datetime.now(timezone.utc) + timedelta(minutes=5)
    for key, value in _credentials(tmp_path).items():
        setattr(connector, "_" + key.removeprefix("euroclear_"), value)
    monkeypatch.setattr(
        connector,
        "_http_get",
        lambda *args, **kwargs: {"ok": True, "status_code": 200, "body": {}},
    )

    with pytest.raises(RuntimeError, match="confirmation reference missing"):
        connector.capture_slip("EUROCLEAR-ISSUED-42")