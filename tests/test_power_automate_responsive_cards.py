"""Tests for the fleet-wide Power Automate Teams Approvals tool."""

from __future__ import annotations

import base64
import hashlib
import json
import uuid

import pytest
import requests
from fastapi.testclient import TestClient


@pytest.fixture(autouse=True)
def agent_auth_key(monkeypatch: pytest.MonkeyPatch):
    """Pin the plugin credential independently of the host environment."""
    monkeypatch.setenv("KORENET_AGENT_AUTH_KEY", "plugin-key")


@pytest.fixture(scope="module")
def client() -> TestClient:
    from korenet_infrastructure.api.app import app

    return TestClient(app, headers={"Authorization": "Bearer plugin-key"})


def _payload() -> dict:
    return {
        "agentId": "kore-ops-01",
        "recipient": "approvals@korenet.cloud",
        "title": "Review request",
        "details": "Review the linked evidence and record a decision.",
        "correlationId": str(uuid.uuid4()),
    }


def test_responsive_card_fails_closed_without_config(client: TestClient, monkeypatch):
    monkeypatch.delenv("KORENET_POWER_AUTOMATE_APPROVAL_FLOW_URL", raising=False)

    response = client.post("/api/v1/power-automate/approvals", json=_payload())

    assert response.status_code == 503


@pytest.mark.parametrize(
    ("field", "value", "detail"),
    [
        ("agentId", "", "agentId is required"),
        ("recipient", "", "recipient is required"),
        ("title", "", "title is required"),
        ("details", "", "details are required"),
        ("correlationId", "not-a-uuid", "correlationId must be a UUID"),
    ],
)
def test_responsive_card_rejects_invalid_payload(
    client: TestClient, field: str, value: object, detail: str
):
    payload = _payload()
    payload[field] = value

    response = client.post("/api/v1/power-automate/approvals", json=payload)

    assert response.status_code == 400
    assert response.json()["detail"] == detail


def test_responsive_card_returns_flow_response(client: TestClient, monkeypatch):
    payload = _payload()

    class FlowResponse:
        content = (
            b'{"flowRunId":"run-123","approvalId":"approval-123","outcome":"Approve"}'
        )

        @staticmethod
        def raise_for_status() -> None:
            return None

        @staticmethod
        def json() -> dict:
            return {
                "flowRunId": "run-123",
                "approvalId": "approval-123",
                "outcome": "Approve",
                "comments": "Reviewed",
                "responder": "approver@korenet.cloud",
                "approvalEnvelope": {
                    "envelopeId": "env-123",
                    "correlationId": payload["correlationId"],
                    "decision": "Approve",
                },
            }

    captured: dict = {}

    def post(url: str, **kwargs):
        captured.update(url=url, **kwargs)
        return FlowResponse()

    monkeypatch.setenv(
        "KORENET_POWER_AUTOMATE_APPROVAL_FLOW_URL",
        "https://prod-01.westeurope.logic.azure.com/workflows/test/triggers/manual/paths/invoke",
    )
    monkeypatch.setattr(requests, "post", post)

    response = client.post("/api/v1/power-automate/approvals", json=payload)

    assert response.status_code == 200, response.text
    assert response.json()["flowRunId"] == "run-123"
    assert response.json()["approvalId"] == "approval-123"
    assert response.json()["outcome"] == "Approve"
    assert response.json()["approvalEnvelope"]["envelopeId"] == "env-123"
    assert captured["json"]["correlationId"] == payload["correlationId"]
    assert captured["headers"]["X-Correlation-Id"] == payload["correlationId"]
    assert captured["timeout"] == 30


def test_responsive_card_routes_sanitized_error_event(client: TestClient, monkeypatch):
    from korenet_infrastructure.api import app as app_module

    events: list[tuple[str, dict]] = []

    def fail_post(*args, **kwargs):
        raise requests.ConnectionError("signed-url-must-not-be-logged")

    monkeypatch.setenv(
        "KORENET_POWER_AUTOMATE_APPROVAL_FLOW_URL",
        "https://prod-01.westeurope.logic.azure.com/workflows/test?sig=secret",
    )
    monkeypatch.setattr(requests, "post", fail_post)
    monkeypatch.setattr(
        app_module,
        "_service_bus_publish",
        lambda topic, event: events.append((topic, event)) or (True, "test"),
    )

    response = client.post("/api/v1/power-automate/approvals", json=_payload())

    assert response.status_code == 502
    assert events[0][0] == "korenet-infrastructure-errors"
    assert events[0][1]["errorCode"] == "POWER_AUTOMATE_APPROVAL_FAILED"
    assert "secret" not in events[0][1]["message"]
    assert "signed-url" not in events[0][1]["message"]


def _board_roster() -> dict[str, str]:
    return {
        "Millicent": "board-millicent",
        "Brett": "board-brett",
        "Bryan": "board-bryan",
        "Guy": "board-guy",
        "Zaheer": "board-zaheer",
        "Buddy": "board-buddy",
        "Francis": "board-francis",
    }


def test_board_quorum_is_independently_computed_as_three_of_seven(
    client: TestClient, monkeypatch
):
    payload = _payload()
    payload.pop("recipient")
    roster = _board_roster()

    class FlowResponse:
        content = b"{}"

        @staticmethod
        def raise_for_status() -> None:
            return None

        @staticmethod
        def json() -> dict:
            return {
                "decisionId": "decision-123",
                "responses": [
                    {"approverId": roster[name], "outcome": "Approve"}
                    for name in ("Millicent", "Bryan", "Guy")
                ],
                "approvalEnvelope": {
                    "envelopeId": "quorum-env-123",
                    "correlationId": payload["correlationId"],
                    "quorumSize": 3,
                },
            }

    monkeypatch.setenv("KORENET_BOARD_APPROVERS_JSON", json.dumps(roster))
    monkeypatch.setenv(
        "KORENET_POWER_AUTOMATE_BOARD_QUORUM_FLOW_URL",
        "https://prod-01.westeurope.logic.azure.com/workflows/board",
    )
    monkeypatch.setattr(requests, "post", lambda *args, **kwargs: FlowResponse())

    response = client.post(
        "/api/v1/power-automate/board-quorum-approvals", json=payload
    )

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["quorumSize"] == 3
    assert body["boardSize"] == 7
    assert body["approvedCount"] == 3
    assert body["quorumMet"] is True
    assert body["approvalEnvelope"]["envelopeId"] == "quorum-env-123"


def test_board_quorum_rejects_duplicate_approver(client: TestClient, monkeypatch):
    from korenet_infrastructure.api import app as app_module

    payload = _payload()
    payload.pop("recipient")
    roster = _board_roster()

    class FlowResponse:
        content = b"{}"

        @staticmethod
        def raise_for_status() -> None:
            return None

        @staticmethod
        def json() -> dict:
            return {
                "responses": [
                    {"approverId": roster["Bryan"], "outcome": "Approve"},
                    {"approverId": roster["Bryan"], "outcome": "Approve"},
                    {"approverId": roster["Guy"], "outcome": "Approve"},
                ],
                "approvalEnvelope": {
                    "envelopeId": "invalid-env",
                    "correlationId": payload["correlationId"],
                    "quorumSize": 3,
                },
            }

    monkeypatch.setenv("KORENET_BOARD_APPROVERS_JSON", json.dumps(roster))
    monkeypatch.setenv(
        "KORENET_POWER_AUTOMATE_BOARD_QUORUM_FLOW_URL",
        "https://prod-01.westeurope.logic.azure.com/workflows/board",
    )
    monkeypatch.setattr(requests, "post", lambda *args, **kwargs: FlowResponse())
    monkeypatch.setattr(
        app_module,
        "_service_bus_publish",
        lambda topic, event: (True, "test"),
    )

    response = client.post(
        "/api/v1/power-automate/board-quorum-approvals", json=payload
    )

    assert response.status_code == 502


@pytest.mark.parametrize("signature_type", ["HMAC", "ES"])
def test_sovereign_signature_binds_type_hash_and_envelope(
    client: TestClient, monkeypatch, signature_type: str
):
    payload = {
        "agentId": "kore-ops-01",
        "title": "Sign board resolution",
        "details": "Review and sign the hash-bound resolution.",
        "documentName": "resolution.pdf",
        "documentSha256": "a" * 64,
        "signatureType": signature_type,
        "correlationId": str(uuid.uuid4()),
    }
    signer_id = "bryan-entra-id"

    class FlowResponse:
        content = b"{}"

        @staticmethod
        def raise_for_status() -> None:
            return None

        @staticmethod
        def json() -> dict:
            return {
                "status": "signed",
                "signerId": signer_id,
                "documentSha256": payload["documentSha256"],
                "signatureType": signature_type,
                "signatureRef": "kv://signature/ref",
                "auditCertificateId": "audit-cert-123",
                "approvalEnvelope": {
                    "envelopeId": "signature-env-123",
                    "correlationId": payload["correlationId"],
                    "documentSha256": payload["documentSha256"],
                    "signatureType": signature_type,
                },
            }

    monkeypatch.setenv("KORENET_SOVEREIGN_SIGNER_ID", signer_id)
    monkeypatch.setenv(
        "KORENET_POWER_AUTOMATE_SOVEREIGN_SIGNATURE_FLOW_URL",
        "https://prod-01.westeurope.logic.azure.com/workflows/sign",
    )
    monkeypatch.setattr(requests, "post", lambda *args, **kwargs: FlowResponse())

    response = client.post("/api/v1/power-automate/sovereign-signatures", json=payload)

    assert response.status_code == 200, response.text
    body = response.json()
    assert body["signatureType"] == signature_type
    assert body["documentSha256"] == payload["documentSha256"]
    assert body["approvalEnvelope"]["envelopeId"] == "signature-env-123"


def test_sovereign_signature_rejects_unknown_type(client: TestClient):
    response = client.post(
        "/api/v1/power-automate/sovereign-signatures",
        json={
            "agentId": "kore-ops-01",
            "title": "Sign",
            "details": "Sign",
            "documentName": "document.pdf",
            "documentSha256": "a" * 64,
            "signatureType": "RSA",
            "correlationId": str(uuid.uuid4()),
        },
    )

    assert response.status_code == 400
    assert response.json()["detail"] == "signatureType must be HMAC or ES"


def _sharepoint_payload(mode: str = "create") -> dict:
    content = b"governed document content"
    payload = {
        "agentId": "the-scribe",
        "filename": "approval-envelope.json",
        "documentType": "approval",
        "mode": mode,
        "contentBase64": base64.b64encode(content).decode("ascii"),
        "contentSha256": hashlib.sha256(content).hexdigest(),
        "correlationId": str(uuid.uuid4()),
    }
    if mode == "update":
        payload["expectedETag"] = '"etag-1"'
    return payload


@pytest.mark.parametrize("mode", ["create", "update"])
def test_sharepoint_document_write_is_site_pinned_and_version_bound(
    client: TestClient, monkeypatch, mode: str
):
    captured: dict = {}

    class SharePointService:
        def upload_bytes(self, content, document_type, filename, **kwargs):
            captured.update(
                content=content,
                document_type=document_type,
                filename=filename,
                **kwargs,
            )
            return {
                "success": True,
                "spUrl": "https://docs.korenet.cloud/document",
                "spItemId": "item-1",
                "eTag": '"etag-2"',
                "folder": "11 - Transactions/Approvals",
                "filename": filename,
                "bytes": len(content),
                "correlationId": kwargs["correlation_id"],
                "uploadedAt": "2026-08-02T00:00:00Z",
            }

    import korenet_infrastructure.services.sharepoint_document_service as sp_module

    monkeypatch.setattr(
        sp_module, "get_sharepoint_service", lambda: SharePointService()
    )
    payload = _sharepoint_payload(mode)

    response = client.put("/api/v1/sharepoint/documents", json=payload)

    assert response.status_code == 200, response.text
    assert response.json()["site"] == "https://docs.korenet.cloud"
    assert response.json()["status"] == ("created" if mode == "create" else "updated")
    assert captured["create_only"] is (mode == "create")
    assert captured["expected_etag"] == (payload.get("expectedETag") or None)


def test_sharepoint_update_requires_etag(client: TestClient):
    payload = _sharepoint_payload("update")
    payload.pop("expectedETag")

    response = client.put("/api/v1/sharepoint/documents", json=payload)

    assert response.status_code == 400
    assert response.json()["detail"] == "expectedETag is required for update"


def test_sharepoint_write_rejects_hash_mismatch(client: TestClient):
    payload = _sharepoint_payload()
    payload["contentSha256"] = "0" * 64

    response = client.put("/api/v1/sharepoint/documents", json=payload)

    assert response.status_code == 400
    assert response.json()["detail"] == "contentSha256 mismatch"


def test_sharepoint_adapter_sets_concurrency_header(monkeypatch):
    from korenet_infrastructure.services.sharepoint_document_service import (
        SharePointDocumentService,
    )

    captured: list[dict] = []

    class Response:
        status_code = 200

        @staticmethod
        def raise_for_status() -> None:
            return None

        @staticmethod
        def json() -> dict:
            return {
                "id": "item-1",
                "eTag": '"etag-2"',
                "webUrl": "https://docs.korenet.cloud/document",
            }

    def put(url, **kwargs):
        captured.append(kwargs["headers"])
        return Response()

    service = SharePointDocumentService()
    monkeypatch.setattr(service, "_headers", lambda: {"Authorization": "Bearer test"})
    monkeypatch.setattr(requests, "put", put)

    service.upload_bytes(b"new", "approval", "new.json", create_only=True)
    service.upload_bytes(
        b"updated",
        "approval",
        "existing.json",
        expected_etag='"etag-1"',
    )

    assert captured[0]["If-None-Match"] == "*"
    assert captured[1]["If-Match"] == '"etag-1"'
