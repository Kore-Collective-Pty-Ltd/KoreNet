"""Postman RTN early-ACK contract tests.

Postman reports ONLY postbox delivery (STATUS_UPDATE/DELIVERED_TO_POSTBOX) —
it never originates bank acceptance. The early-ACK surface exists purely to
forward a real accepted-for-settlement status when the upstream envelope
already carries one; a bare postbox write must never emit an early ACK.
"""

from __future__ import annotations

import sys
import types
from pathlib import Path

_httpx = types.ModuleType("httpx")
_httpx.post = lambda *a, **k: (_ for _ in ()).throw(
    AssertionError("httpx.post must be monkeypatched")
)
sys.modules.setdefault("httpx", _httpx)

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from postman import rtn  # noqa: E402


def test_acceptance_token_detected_on_delivered_envelope():
    for status in ("ACCP", "ACSC", "ACSP", "ACWC", "ACWP"):
        acked, basis = rtn.detect_early_ack({"status": status})
        assert acked, status
        assert status in basis


def test_postbox_delivery_is_not_an_early_ack():
    acked, _ = rtn.detect_early_ack({"status": rtn.DELIVERY_STATUS})
    assert not acked


def test_plain_instruction_envelope_no_ack():
    acked, _ = rtn.detect_early_ack({
        "messageType": "PAYMENT_INSTRUCTION",
        "eventType": "INSTRUCTION_DISPATCHED",
        "instructionId": "INS-1",
    })
    assert not acked


def test_terminal_and_receipt_statuses_never_ack():
    for event in (
        {"status": "ACCC"}, {"status": "RJCT"}, {"status": "PDNG"},
        {"status": "RCVD"},
        # terminal token alongside an acceptance token still refuses
        {"status": "ACCC", "txStatus": "ACSC"},
    ):
        acked, _ = rtn.detect_early_ack(event)
        assert not acked, event


def test_early_ack_envelope_carries_bankid_and_correlation():
    env = rtn.build_early_ack_envelope(
        {"status": "ACSC", "instructionId": "INS-9", "uetr": "U5",
         "bankId": "FNB", "amount": "10.00", "currency": "ZAR"},
        "status=ACSC", "kv-nomfc-firnzajj", "sec-1", "sha256:abc", "cid-9",
    )
    assert env["messageType"] == "RTN_EARLY_ACK"
    assert env["rtnClass"] == rtn.CLASS_EARLY_ACK
    assert env["earlyAck"] is True
    assert env["bankId"] == "FNB"
    assert env["bankCode"] == "FNB"
    assert env["instructionId"] == "INS-9"
    assert env["uetr"] == "U5"
    assert env["correlationId"] == "cid-9"
    assert env["upstreamDigest"] == "sha256:abc"


def test_delivery_envelope_carries_bankid():
    env = rtn.build_delivery_envelope(
        {"bankId": "FNB", "instructionId": "INS-2"},
        "kv-nomfc-firnzajj", "sec-2", "sha256:def", "cid-2",
    )
    assert env["bankId"] == "FNB"
    assert env["messageType"] == "RTN_STATUS_UPDATE"
