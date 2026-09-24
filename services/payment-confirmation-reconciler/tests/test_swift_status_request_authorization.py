from __future__ import annotations

import base64
import dataclasses
import hashlib
import hmac
import json

import pytest
from pcr import transmit
from pcr.config import Settings
from pcr.security import lick_sign_timestamped


def test_timestamped_lick_signature_matches_common_fabric_contract() -> None:
    raw_key = b"status-request-test-key"
    encoded_key = base64.b64encode(raw_key).decode("ascii")
    payload = {
        "uetr": "9de5c8a5-d815-4b4c-a5db-dfc6bc5076a7",
        "correlationId": "cid-123",
        "purpose": "PAYMENT_STATUS_REQUEST",
    }

    signature, timestamp = lick_sign_timestamped(
        payload, key=encoded_key, timestamp=1_700_000_000
    )

    canonical = json.dumps(payload, separators=(",", ":"), sort_keys=True)
    expected = hmac.new(
        raw_key, f"{canonical}\n{timestamp}".encode("utf-8"), hashlib.sha256
    ).hexdigest()
    assert signature == expected
    assert timestamp == 1_700_000_000


def test_timestamped_lick_signature_fails_closed_without_key() -> None:
    signature, timestamp = lick_sign_timestamped(
        {"uetr": "uetr"}, key=None, timestamp=1_700_000_000
    )

    assert signature is None
    assert timestamp == 1_700_000_000


@pytest.mark.asyncio
async def test_pacs028_request_includes_timestamped_lick_authorization(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    captured: dict[str, object] = {}

    async def fake_post_and_confirm(request_body, **kwargs):
        captured.update(request_body)
        return {"messageId": "network-message-id", "status": "TRANSMITTED"}

    monkeypatch.setattr(transmit, "_post_and_confirm", fake_post_and_confirm)
    settings = dataclasses.replace(
        Settings(),
        swift_gateway_url="http://swift-gateway.local/api/swiftnet/status-request",
        sender_bic="KORENETJJXXX",
    )

    await transmit.transmit_pacs028_status_request(
        receiver_bic="DEUTDEFFXXX",
        uetr="9de5c8a5-d815-4b4c-a5db-dfc6bc5076a7",
        correlation_id="cid-123",
        payload={"purpose": "PAYMENT_STATUS_REQUEST"},
        lick_signature="valid-signature",
        lick_timestamp=1_700_000_000,
        settings=settings,
    )

    assert captured["messageType"] == "pacs.028.001.03"
    assert captured["purpose"] == "PAYMENT_STATUS_REQUEST"
    assert captured["lickSignature"] == "valid-signature"
    assert captured["lickTimestamp"] == 1_700_000_000
    assert "amount" not in captured
