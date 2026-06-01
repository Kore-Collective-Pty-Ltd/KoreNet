"""Unit tests for the Logic App cover-leg transmitter."""

from __future__ import annotations

import io
from typing import Any, Dict, List, Optional

import pytest

from korenet_infrastructure.sovereign.logic_app_mt202cov_transmitter import (
    LogicAppDispatchError,
    LogicAppMt202CovTransmitter,
    LogicAppTransmissionResult,
)
from korenet_infrastructure.swift.swift_connector import SWIFTMessage, SWIFTMessageType


class _FakeResponse:
    def __init__(self, status: int, body: bytes) -> None:
        self.status = status
        self._body = body

    def read(self) -> bytes:
        return self._body

    def getcode(self) -> int:
        return self.status

    def close(self) -> None:  # pragma: no cover
        pass


class _FakeOpener:
    def __init__(
        self,
        status: int,
        body: bytes,
        captured: Optional[List[Dict[str, Any]]] = None,
    ) -> None:
        self._status = status
        self._body = body
        self._captured = captured if captured is not None else []

    @property
    def captured(self) -> List[Dict[str, Any]]:
        return self._captured

    def open(self, req: Any, timeout: float) -> _FakeResponse:
        data = req.data
        # urllib.request.Request.header_items() returns title-cased keys.
        headers = {k: v for k, v in req.header_items()}
        self._captured.append(
            {
                "url": req.full_url,
                "method": req.get_method(),
                "headers": headers,
                "body": data,
                "timeout": timeout,
            }
        )
        return _FakeResponse(self._status, self._body)


def _mk_message(uetr: str = "550e8400-e29b-41d4-a716-446655440000") -> SWIFTMessage:
    msg = SWIFTMessage(
        message_type=SWIFTMessageType.MT202_COV,
        sender_bic="SBZAZAJJ",
        receiver_bic="INVLZAJJXXX",
        content="{1:F01SBZAZAJJAXXX0000000000}{4:\n:20:COV29B\n-}",
        uetr=uetr,
    )
    msg.compute_hash()
    return msg


def test_constructor_rejects_empty_url() -> None:
    with pytest.raises(LogicAppDispatchError):
        LogicAppMt202CovTransmitter(url="")


def test_constructor_rejects_non_https() -> None:
    with pytest.raises(LogicAppDispatchError):
        LogicAppMt202CovTransmitter(url="http://example.com/trigger")


def test_constructor_rejects_non_positive_timeout() -> None:
    with pytest.raises(LogicAppDispatchError):
        LogicAppMt202CovTransmitter(
            url="https://example.com/trigger", timeout_seconds=0
        )


def test_dispatch_rejects_bad_leg() -> None:
    t = LogicAppMt202CovTransmitter(url="https://example.com/trigger")
    msg = _mk_message()
    with pytest.raises(LogicAppDispatchError):
        t.dispatch(
            leg="BOTH",
            message=msg,
            uetr=msg.uetr,
            envelope={"uetr": msg.uetr},
            canonical_sha256="a" * 64,
            lick_signature_hex="b" * 64,
        )


def test_dispatch_rejects_uetr_mismatch() -> None:
    t = LogicAppMt202CovTransmitter(url="https://example.com/trigger")
    msg = _mk_message()
    with pytest.raises(LogicAppDispatchError):
        t.dispatch(
            leg="FIN",
            message=msg,
            uetr="different-uetr",
            envelope={"uetr": "different-uetr"},
            canonical_sha256="a" * 64,
            lick_signature_hex="b" * 64,
        )


def test_dispatch_ok_parses_bank_reference() -> None:
    captured: List[Dict[str, Any]] = []
    opener = _FakeOpener(
        status=200,
        body=b'{"bank_reference":"SAA-12345","detail":"forwarded to SIL"}',
        captured=captured,
    )
    t = LogicAppMt202CovTransmitter(
        url="https://example.com/trigger?sig=abc",
        api_key="k123",
        url_opener=opener,
    )
    msg = _mk_message()
    r = t.dispatch(
        leg="FIN",
        message=msg,
        uetr=msg.uetr,
        envelope={"uetr": msg.uetr, "leg": "FIN"},
        canonical_sha256="a" * 64,
        lick_signature_hex="b" * 64,
    )
    assert r.ok is True
    assert r.http_status == 200
    assert r.bank_reference == "SAA-12345"
    assert r.gateway_detail == "forwarded to SIL"

    assert len(captured) == 1
    call = captured[0]
    assert call["method"] == "POST"
    assert call["url"] == "https://example.com/trigger?sig=abc"
    assert call["headers"]["X-kore-cover-leg"] == "FIN"
    assert call["headers"]["X-kore-uetr"] == msg.uetr
    assert call["headers"]["X-kore-logic-app-key"] == "k123"
    assert call["headers"]["X-kore-lick-signature"] == "b" * 64
    assert call["headers"]["X-kore-canonical-sha256"] == "a" * 64
    assert b'"leg":"FIN"' in call["body"]


def test_dispatch_non_2xx_returns_failure() -> None:
    opener = _FakeOpener(status=422, body=b'{"error":"schema invalid"}')
    t = LogicAppMt202CovTransmitter(
        url="https://example.com/trigger", url_opener=opener
    )
    msg = _mk_message()
    r = t.dispatch(
        leg="MX",
        message=msg,
        uetr=msg.uetr,
        envelope={"uetr": msg.uetr},
        canonical_sha256="a" * 64,
        lick_signature_hex="b" * 64,
    )
    assert r.ok is False
    assert r.http_status == 422
    assert "schema invalid" in r.gateway_detail
