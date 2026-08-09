"""Tests for the read-only Standard Bank H2H reconciliation status client."""

import pytest

from korenet_infrastructure.treasury_clearing.korenet_api_sb_status import (
    KorenetApiSbStatusClient,
    SbAckStatus,
    SbStatusError,
)


def _client(responses):
    """responses: dict uetr -> (status_code, body)."""
    calls = {}

    def getter(url, headers, timeout):
        uetr = url.rsplit("/", 1)[-1]
        calls["last_headers"] = headers
        calls["last_url"] = url
        return responses.get(uetr, (500, None))

    c = KorenetApiSbStatusClient(
        base_url="http://korenet-api:8080", auth_token="tok", getter=getter
    )
    return c, calls


def test_get_ack_parses_settled():
    c, calls = _client(
        {
            "u1": (
                200,
                {"uetr": "u1", "transactionStatus": "ACSC", "messageType": "pacs.002"},
            )
        }
    )
    ack = c.get_ack("u1")
    assert isinstance(ack, SbAckStatus)
    assert ack.transaction_status == "ACSC"
    assert ack.verdict() == "SETTLED"
    assert calls["last_headers"]["Authorization"] == "Bearer tok"
    assert calls["last_url"].endswith("/api/v1/standardbank/iso20022/acks/u1")


def test_missing_ack_returns_none():
    c, _ = _client({"u404": (404, {"uetr": "u404", "status": "not_found"})})
    assert c.get_ack("u404") is None
    assert c.reconcile_verdict("u404") == "PENDING"


def test_error_fails_closed():
    c, _ = _client({"uerr": (503, None)})
    with pytest.raises(SbStatusError):
        c.get_ack("uerr")


def test_empty_uetr_rejected():
    c, _ = _client({})
    with pytest.raises(SbStatusError):
        c.get_ack("")


@pytest.mark.parametrize(
    "status,expected",
    [
        ("ACSC", "SETTLED"),
        ("ACCC", "SETTLED"),
        ("ACSP", "ACCEPTED"),
        ("ACTC", "ACCEPTED"),
        ("RJCT", "REJECTED"),
        ("PDNG", "PENDING"),
        ("", "PENDING"),
        ("ZZZZ", "UNKNOWN"),
    ],
)
def test_verdict_mapping(status, expected):
    ack = SbAckStatus(
        uetr="u",
        message_type="pacs.002",
        group_status=None,
        transaction_status=status,
        status_reason=None,
        source="STANDARD_BANK_WEBHOOK",
    )
    assert ack.verdict() == expected


def test_group_status_fallback_and_pascalcase():
    c, _ = _client({"u2": (200, {"Uetr": "u2", "GroupStatus": "RJCT"})})
    ack = c.get_ack("u2")
    assert ack.verdict() == "REJECTED"
    assert c.reconcile_verdict("u2") == "REJECTED"
