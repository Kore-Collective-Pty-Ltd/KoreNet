import asyncio
import importlib.util
import json
import socket
from pathlib import Path

import httpx
import pytest

spec = importlib.util.spec_from_file_location(
    "gateway_truth_app", Path(__file__).parents[1] / "gateway" / "app.py"
)
gateway = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gateway)


@pytest.fixture(autouse=True)
def isolated_gateway(monkeypatch):
    def deny_network(*args, **kwargs):
        raise AssertionError("Network access is forbidden in synthetic gateway tests")

    loop = asyncio.new_event_loop()
    monkeypatch.setattr(asyncio, "run", loop.run_until_complete)
    monkeypatch.setattr(socket.socket, "connect", deny_network)
    monkeypatch.setattr(socket, "create_connection", deny_network)
    monkeypatch.setattr(
        gateway,
        "_INSTITUTIONS",
        {
            "synthetic": {
                "tenantVaultId": "TEST-TENANT",
                "accounts": {
                    "TEST-ACCOUNT": {"vaultId": "TEST-VAULT", "currency": "ZAR"}
                },
            }
        },
    )
    monkeypatch.setenv(
        gateway.LICK_KEY_ENV, "synthetic-test-key-not-a-production-secret"
    )
    yield
    loop.close()


def decoded(response):
    return json.loads(response.body) if hasattr(response, "body") else response


@pytest.mark.parametrize(
    "status,body,healthy",
    [
        (200, "Healthy", True),
        (200, "Unhealthy", False),
        (202, "Healthy", False),
        (500, "Unhealthy", False),
    ],
)
def test_connector_health_is_non_mutating_and_checks_backend(
    monkeypatch, status, body, healthy
):
    calls = []

    def transport(request):
        calls.append((request.method, request.url.path))
        assert request.method == "GET"
        return httpx.Response(status, text=body)

    original_client = httpx.AsyncClient
    monkeypatch.setattr(
        gateway.httpx,
        "AsyncClient",
        lambda **kwargs: original_client(
            transport=httpx.MockTransport(transport), **kwargs
        ),
    )
    response = asyncio.run(gateway.connector_health("synthetic"))

    assert decoded(response)["healthy"] is healthy
    assert calls == [("GET", "/health")]


@pytest.mark.parametrize(
    "code,body,expected",
    [
        (
            200,
            {
                "success": True,
                "postingId": "TEST-POST",
                "transactionId": "TEST-TX",
                "vaultId": "TEST-VAULT",
            },
            "POSTED",
        ),
        (202, {"success": True, "postingId": "TEST-POST"}, "PENDING"),
        (200, {}, "UNKNOWN"),
    ],
)
def test_http_success_is_not_automatically_a_posting(monkeypatch, code, body, expected):
    async def apply(payload):
        assert payload["transactionId"] == "TEST-TX"
        return code, body

    monkeypatch.setattr(gateway, "_verify_lick", lambda request: (True, ""))
    monkeypatch.setattr(gateway, "_posting_apply", apply)
    response = asyncio.run(
        gateway.execute_posting(
            "synthetic",
            gateway._FakeRequest(
                {
                    "accountId": "TEST-ACCOUNT",
                    "postingType": "DEBIT",
                    "amount": "12.34",
                    "currency": "ZAR",
                    "bookingInstructionId": "TEST-TX",
                    "reference": "TEST-REF",
                }
            ),
        )
    )

    result = decoded(response)
    assert result["postingState"] == expected
    assert result["bankConfirmed"] is False
    assert result["settlementClass"] == "CONNECTOR_LEDGER_ONLY"


def test_posting_status_preserves_internal_provenance(monkeypatch):
    async def history(vault_id, epoch=None):
        return [
            {
                "transactionId": "TEST-TX",
                "postingId": "TEST-POST",
                "amount": "12.34",
                "currency": "ZAR",
            }
        ]

    monkeypatch.setattr(gateway, "_posting_history", history)
    result = asyncio.run(
        gateway.posting_status(
            "synthetic", gateway._FakeRequest({"transactionId": "TEST-TX"})
        )
    )

    assert result["postingState"] == "POSTED"
    assert result["bankConfirmed"] is False
    assert result["settlementClass"] == "CONNECTOR_LEDGER_ONLY"


@pytest.mark.parametrize(
    "signature_fields,reason",
    [
        ({}, "MISSING_LICK_SIGNATURE"),
        (
            {"lickSignature": "invalid", "lickTimestamp": "bad"},
            "INVALID_LICK_TIMESTAMP",
        ),
        ({"lickSignature": "invalid", "lickTimestamp": 0}, "LICK_TIMESTAMP_EXPIRED"),
        ({"lickSignature": "invalid", "lickTimestamp": 1234}, "INVALID_LICK_SIGNATURE"),
    ],
)
def test_invalid_authorization_never_calls_posting(
    monkeypatch, signature_fields, reason
):
    monkeypatch.setattr(gateway.time, "time", lambda: 1234)

    async def apply(payload):
        raise AssertionError("Invalid authorization must not reach posting")

    monkeypatch.setattr(gateway, "_posting_apply", apply)
    response = asyncio.run(
        gateway.execute_posting(
            "synthetic",
            gateway._FakeRequest(
                {
                    "accountId": "TEST-ACCOUNT",
                    "amount": "12.34",
                    "currency": "ZAR",
                    "postingType": "DEBIT",
                    **signature_fields,
                }
            ),
        )
    )

    assert response.status_code == 400
    assert decoded(response)["rejectReason"] == reason


def test_history_failure_is_not_an_empty_success(monkeypatch):
    def transport(request):
        return httpx.Response(503, json={"error": "synthetic unavailable"})

    original_client = httpx.AsyncClient
    monkeypatch.setattr(
        gateway.httpx,
        "AsyncClient",
        lambda **kwargs: original_client(
            transport=httpx.MockTransport(transport), **kwargs
        ),
    )
    with pytest.raises(httpx.HTTPStatusError):
        asyncio.run(gateway._posting_history("TEST-VAULT"))
