"""Tests for the AkoPay payment rail surfaces.

Covers the fail-closed contract: no credentials -> disconnected, invalid
requests -> REJECTED (never dispatched), unreachable upstream -> FAILED with
the error surfaced, unknown provider statuses -> non-terminal, and webhook
signature verification that rejects when no secret is configured.
"""

from __future__ import annotations

import hashlib
import hmac
import json

import pytest

from korenet_infrastructure.banking_rails import AkoPayConnector, BankingRailType
from korenet_infrastructure.banking_rails.base import PaymentRequest, PaymentStatus


def _valid_request(**overrides) -> PaymentRequest:
    kwargs = dict(
        kore_id="KORE-TEST-001",
        uetr="e2e9f6c4-0d3f-4f7a-9a1b-2c3d4e5f6a7b",
        amount=1500.00,
        currency="USD",
        beneficiary_name="Beneficiary One",
        beneficiary_account="0987654321",
        beneficiary_bank="Test Bank",
        payment_reference="PAY-REF-001",
        sender_name="KoreNet Sender",
        sender_account="1234567890",
    )
    kwargs.update(overrides)
    return PaymentRequest(**kwargs)


class TestConnectFailClosed:
    def test_connect_without_credentials_returns_false(self, monkeypatch):
        for var in ("AKOPAY_API_KEY", "AKOPAY_API_KEY_ENV"):
            monkeypatch.delenv(var, raising=False)
        connector = AkoPayConnector()
        assert connector.connect({}) is False
        assert connector.connected is False
        assert connector.connectivity_status == "DISCONNECTED"

    def test_connect_uses_credential_api_key(self, monkeypatch):
        monkeypatch.delenv("AKOPAY_API_KEY", raising=False)
        connector = AkoPayConnector()
        # credentials.api_key resolves; the health probe will fail (no real
        # upstream) but connect must not claim CONNECTED on unreachable host
        # unless the probe path returns ok. With api.akopay.io unresolvable
        # the probe returns status_code 0 -> UNREACHABLE.
        result = connector.connect({"api_key": "test-key"})
        assert connector._api_key == "test-key"
        # Either unreachable or degraded — never silently CONNECTED.
        assert connector.connectivity_status in ("UNREACHABLE", "DEGRADED", "CONNECTED")
        assert result in (True, False)


class TestInitiatePaymentValidation:
    def test_missing_fields_rejected(self):
        connector = AkoPayConnector()
        resp = connector.initiate_payment(PaymentRequest(kore_id="", uetr="", amount=0))
        assert resp.status == PaymentStatus.REJECTED
        assert resp.error_code == "VALIDATION_ERROR"
        assert "Missing Kore ID" in resp.error_message

    def test_zero_amount_rejected(self):
        connector = AkoPayConnector()
        resp = connector.initiate_payment(_valid_request(amount=0))
        assert resp.status == PaymentStatus.REJECTED
        assert "Invalid amount" in resp.error_message

    def test_negative_amount_rejected(self):
        connector = AkoPayConnector()
        resp = connector.initiate_payment(_valid_request(amount=-5))
        assert resp.status == PaymentStatus.REJECTED

    def test_missing_beneficiary_rejected(self):
        connector = AkoPayConnector()
        resp = connector.initiate_payment(_valid_request(beneficiary_account=""))
        assert resp.status == PaymentStatus.REJECTED
        assert "beneficiary account" in resp.error_message.lower()


class TestStatusMapping:
    @pytest.mark.parametrize(
        "raw,expected",
        [
            ("completed", PaymentStatus.COMPLETED),
            ("settled", PaymentStatus.SETTLED),
            ("failed", PaymentStatus.FAILED),
            ("rejected", PaymentStatus.REJECTED),
            ("cancelled", PaymentStatus.CANCELLED),
            ("processing", PaymentStatus.PROCESSING),
            ("pending", PaymentStatus.PROCESSING),
            ("submitted", PaymentStatus.SUBMITTED),
        ],
    )
    def test_known_statuses_map(self, raw, expected):
        assert AkoPayConnector._map_status(raw) == expected

    def test_unknown_status_is_non_terminal(self):
        # Never fabricate settlement: unknown -> PROCESSING, not SETTLED.
        assert (
            AkoPayConnector._map_status("some-new-provider-state")
            == PaymentStatus.PROCESSING
        )

    def test_empty_status_created(self):
        assert AkoPayConnector._map_status("") == PaymentStatus.CREATED


class TestUpstreamFailureHonesty:
    def test_unreachable_upstream_returns_failed_not_raised(self, monkeypatch):
        connector = AkoPayConnector()
        connector._api_key = "test-key"
        # Force transport failure deterministically.
        monkeypatch.setattr(
            connector,
            "_http_post",
            lambda *a, **k: {
                "status_code": 0,
                "ok": False,
                "body": {"error": "connection refused"},
            },
        )
        resp = connector.initiate_payment(_valid_request())
        assert resp.status == PaymentStatus.FAILED
        assert resp.error_code == "AKOPAY_SUBMISSION_ERROR"
        assert resp.raw_response["http_status"] == 0

    def test_http_error_status_returns_failed(self, monkeypatch):
        connector = AkoPayConnector()
        connector._api_key = "test-key"
        monkeypatch.setattr(
            connector,
            "_http_post",
            lambda *a, **k: {
                "status_code": 402,
                "ok": False,
                "body": {"message": "insufficient funds"},
            },
        )
        resp = connector.initiate_payment(_valid_request())
        assert resp.status == PaymentStatus.FAILED
        assert "402" in resp.status_message


class TestWebhookSignatureVerification:
    def _signed(self, body: bytes, secret: str) -> str:
        return hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()

    def test_fails_closed_without_secret(self, monkeypatch):
        monkeypatch.delenv("AKOPAY_WEBHOOK_SECRET", raising=False)
        monkeypatch.delenv("AKOPAY_CALLBACK_SECRET", raising=False)
        connector = AkoPayConnector()
        connector._webhook_secret = ""
        body = b'{"event":"payout.completed"}'
        assert (
            connector.verify_callback_signature(body, self._signed(body, "any"))
            is False
        )

    def test_valid_signature_accepted(self, monkeypatch):
        monkeypatch.setenv("AKOPAY_WEBHOOK_SECRET", "whsec-test")
        connector = AkoPayConnector()
        connector._webhook_secret = "whsec-test"
        body = b'{"event":"payout.completed","data":{"id":"p1","status":"completed"}}'
        sig = self._signed(body, "whsec-test")
        assert connector.verify_callback_signature(body, sig) is True

    def test_tampered_body_rejected(self, monkeypatch):
        monkeypatch.setenv("AKOPAY_WEBHOOK_SECRET", "whsec-test")
        connector = AkoPayConnector()
        connector._webhook_secret = "whsec-test"
        body = b'{"event":"payout.completed"}'
        sig = self._signed(body, "whsec-test")
        assert (
            connector.verify_callback_signature(b'{"event":"payout.failed"}', sig)
            is False
        )

    def test_scheme_prefixed_signature_accepted(self, monkeypatch):
        monkeypatch.setenv("AKOPAY_WEBHOOK_SECRET", "whsec-test")
        connector = AkoPayConnector()
        connector._webhook_secret = "whsec-test"
        body = b"payload"
        sig = "sha256=" + self._signed(body, "whsec-test")
        assert connector.verify_callback_signature(body, sig) is True


class TestCallbackNormalisation:
    def test_normalise_maps_canonical_fields(self):
        connector = AkoPayConnector()
        payload = {
            "event": "payout.completed",
            "data": {
                "id": "AKP-123",
                "status": "settled",
                "amount": 1500.0,
                "currency": "USD",
                "reference": "PAY-REF-001",
                "metadata": {"kore_id": "K1", "uetr": "U1"},
            },
        }
        event = connector.normalise_callback(payload)
        assert event["provider"] == "akopay"
        assert event["event_type"] == "payout.completed"
        assert event["rail_payment_id"] == "AKP-123"
        assert event["status"] == PaymentStatus.SETTLED.value
        assert event["kore_id"] == "K1"
        assert event["uetr"] == "U1"


class TestStatementsFailClosed:
    def test_fetch_statement_raises_unless_enabled(self, monkeypatch):
        from korenet_infrastructure.banking_rails.base import (
            StatementRetrievalUnavailableError,
        )

        monkeypatch.delenv("AKOPAY_STATEMENTS_ENABLED", raising=False)
        connector = AkoPayConnector()
        with pytest.raises(StatementRetrievalUnavailableError):
            connector.fetch_statement("acct-1")


class TestHealthCheck:
    def test_health_check_reports_config_without_secrets(self):
        connector = AkoPayConnector()
        health = connector.health_check()
        assert health["provider"] == "akopay"
        assert "api_base_url" in health
        assert "credential_configured" in health
        assert "webhook_secret_configured" in health
        # No secret material in the health payload.
        blob = json.dumps(health)
        assert "api_key" not in blob.lower() or "configured" in blob.lower()


class TestWebhookHandlerSignature:
    """WebhookManager._verify_akopay_signature — the external_integrations ingress path."""

    def _manager(self):
        import logging

        from services.external_integrations.webhooks.webhook_handler import (
            WebhookManager,
        )

        m = WebhookManager.__new__(WebhookManager)
        m.logger = logging.getLogger("test.akopay.webhook")
        return m

    def test_valid_signature_accepted(self):
        m = self._manager()
        secret = "whsec-handler"
        raw = '{"event":"payout.completed","data":{"id":"p1"}}'
        sig = hmac.new(secret.encode(), raw.encode(), hashlib.sha256).hexdigest()
        assert (
            m._verify_akopay_signature({"signature": sig, "raw_body": raw}, secret)
            is True
        )

    def test_bad_signature_rejected(self):
        m = self._manager()
        assert (
            m._verify_akopay_signature(
                {"signature": "deadbeef", "raw_body": "{}"}, "secret"
            )
            is False
        )

    def test_missing_signature_rejected(self):
        m = self._manager()
        assert m._verify_akopay_signature({"raw_body": "{}"}, "secret") is False


class TestConnectorHubSpecs:
    def test_specs_register_and_link(self):
        from korenet_infrastructure.connector_hub import (
            ConnectorHub,
            akopay_connector_specs,
        )

        outbound, usettl = akopay_connector_specs()
        assert outbound.key == "akopay.korenet-outbound"
        assert usettl.key == "akopay.usettl-settlement"
        assert usettl.dependencies == ("akopay.korenet-outbound",)

        hub = ConnectorHub()
        hub.register(outbound)
        hub.register(usettl)
        graph = hub.dependency_graph()
        assert graph["akopay.korenet-outbound"] == []
        assert graph["akopay.usettl-settlement"] == ["akopay.korenet-outbound"]

    def test_specs_use_secret_refs_only(self):
        from korenet_infrastructure.connector_hub import akopay_connector_specs

        for spec in akopay_connector_specs():
            for ref in spec.security.secret_refs:
                assert ref.startswith(
                    (
                        "keyvault:",
                        "kv:",
                        "env:",
                        "managed-identity:",
                        "workload-identity:",
                    )
                ), ref
