"""End-to-end exercise of CitibankConnector against the mock CitiConnect.

Boots the mock over real HTTPS / mTLS, points the unmodified
``CitibankConnector`` at it, and walks the connector through the same
sequence a production deployment would: ``connect`` (OAuth2) →
``initiate_payment`` (PACS.008) → ``get_payment_status`` (poll). No
production code paths are modified.
"""

from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

import pytest

from korenet_infrastructure.banking_rails.base import (
    BankingRailType,
    PaymentRequest,
    PaymentStatus,
)
from korenet_infrastructure.banking_rails.citibank_connector import (
    CITI_BIC,
    CitibankConnector,
)


@pytest.fixture
def citibank_connector_against_mock(
    configured_citibank_env,
) -> CitibankConnector:
    """Build a connector wired to the mock and return it pre-connected.

    The ``configured_citibank_env`` fixture sets
    ``CITIBANK_MTLS_CLIENT_CERT_PATH`` / ``CITIBANK_MTLS_CLIENT_KEY_PATH``
    / ``CITIBANK_TLS_CA_BUNDLE`` so the connector negotiates mTLS
    natively through its own ``_tls_request_kwargs()`` path — no shim on
    ``requests``.
    """
    base = configured_citibank_env.base_url
    bundle = configured_citibank_env.bundle
    connector = CitibankConnector()
    connector._api_base_url = f"{base}/api/v2"
    connector._auth_url = f"{base}/oauth2/token"
    assert connector.connect(
        {
            "citibank_client_id": "mock-client-id",
            "citibank_client_secret": "mock-client-secret",
            "citibank_api_key": "mock-api-key",
            "operator_approval_secret": "mock-approval-secret",
            "api_base_url": f"{base}/api/v2",
            "auth_url": f"{base}/oauth2/token",
            "citibank_mtls_client_cert_path": str(bundle.client_cert),
            "citibank_mtls_client_key_path": str(bundle.client_key),
            "citibank_tls_ca_bundle": str(bundle.ca_cert),
        }
    ), "connect() should succeed against the mock"
    return connector


def _build_approved_payment_request(connector: CitibankConnector) -> PaymentRequest:
    approval_expires_at = (
        datetime.now(timezone.utc) + timedelta(minutes=5)
    ).isoformat()
    request = PaymentRequest(
        kore_id="KID-MOCK-CITI-E2E",
        uetr=str(uuid.uuid4()),
        sender_name="Kore Collective Pty Ltd",
        sender_bic=CITI_BIC,
        sender_account="233832985000",
        beneficiary_name="Mock Beneficiary Pty Ltd",
        beneficiary_account="123456789",
        beneficiary_bic="CHASUS33XXX",
        amount=1_000.00,
        currency="USD",
        rail_type=BankingRailType.SWIFT_PACS008,
        idempotency_key=f"IDEMP-{uuid.uuid4().hex[:12]}",
        metadata={
            "operator_approval_actor": "bryan@korenet.cloud",
            "operator_approval_id": "APR-MOCK-001",
            "operator_approval_scope": "MOCK_CITICONNECT_E2E",
            "operator_approval_expires_at": approval_expires_at,
        },
    )
    request.metadata["operator_approval_signature"] = (
        connector.create_operator_approval_signature(
            request,
            actor="bryan@korenet.cloud",
            approval_id="APR-MOCK-001",
            scope="MOCK_CITICONNECT_E2E",
            expires_at=approval_expires_at,
        )
    )
    return request


class TestCitiConnectorEndToEndAgainstMock:
    """End-to-end: real HTTPS + real mTLS against the in-process mock."""

    def test_connect_initiate_and_poll_status(
        self,
        citibank_connector_against_mock: CitibankConnector,
    ) -> None:
        connector = citibank_connector_against_mock
        assert connector.connected is True
        assert connector._oauth_token.startswith("mock-citi-"), (
            "OAuth2 client_credentials should have returned a "
            "mock-citi-* bearer token"
        )

        request = _build_approved_payment_request(connector)
        response = connector.initiate_payment(request)

        assert response.status == PaymentStatus.DISPATCHED, (
            f"expected DISPATCHED, got {response.status.value} / "
            f"{response.status_message!r} / {response.error_message!r}"
        )
        assert response.rail_payment_id.startswith("MOCK-CITI-")
        assert response.rail_reference.startswith("MOCK-CITI-REF-")
        assert response.confirmation_number.startswith("MOCK-CITI-CNF-")

        # First status poll should still be ACSP / DISPATCHED.
        first_poll = connector.get_payment_status(response.rail_payment_id)
        assert first_poll.status == PaymentStatus.DISPATCHED
        assert first_poll.rail_status.upper() in {"ACSP", "ACCEPTED", "PENDING"}

        # Second status poll should flip to SETTLED.
        second_poll = connector.get_payment_status(response.rail_payment_id)
        assert second_poll.status == PaymentStatus.SETTLED
        assert second_poll.rail_status.upper() in {"SETTLED", "ACSC"}

    def test_status_for_unknown_payment_returns_failure(
        self,
        citibank_connector_against_mock: CitibankConnector,
    ) -> None:
        connector = citibank_connector_against_mock
        unknown = "MOCK-CITI-DOES-NOT-EXIST"
        response = connector.get_payment_status(unknown)
        # The mock returns 404; the connector treats !ok as
        # CITIBANK_STATUS_API_FAILED — both encode the right thing.
        assert response.status == PaymentStatus.FAILED
        assert response.error_code in {
            "CITIBANK_STATUS_API_FAILED",
            "NOT_FOUND",
        }
