"""Tests for the fail-closed bank-acknowledgement guard."""

from __future__ import annotations

import json
import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(__file__))

import bank_acknowledgement_guard as guard  # noqa: E402
from bank_acknowledgement_guard import (  # noqa: E402
    BankAcknowledgementUnverifiedError,
    assert_not_fabricated_status,
    require_verified_bank_acknowledgement,
)

_ENV = [
    "KORE_BANK_ACKNOWLEDGEMENTS",
    "KORE_BANK_ACKNOWLEDGEMENTS_FILE",
    "KORE_BANK_ACK_EVIDENCE_URL",
]

_VALID = {
    "reference": "SBSA-ACK-99213",
    "source": "Standard Bank of South Africa",
    "channel": "MT103_ACK",
    "receivedAtUtc": "2026-08-04T09:00:00Z",
}


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    for k in _ENV:
        monkeypatch.delenv(k, raising=False)
    yield


def _set(monkeypatch, mapping):
    monkeypatch.setenv("KORE_BANK_ACKNOWLEDGEMENTS", json.dumps(mapping))


def test_fail_closed_when_nothing_configured():
    with pytest.raises(BankAcknowledgementUnverifiedError):
        require_verified_bank_acknowledgement("STANDARD_BANK", "UETR-1")


def test_valid_acknowledgement_passes(monkeypatch):
    _set(monkeypatch, {"STANDARD_BANK:UETR-1": _VALID})

    ack = require_verified_bank_acknowledgement("standard_bank", "UETR-1")

    assert ack["reference"] == "SBSA-ACK-99213"
    assert ack["source"] == "Standard Bank of South Africa"


@pytest.mark.parametrize("missing", ["reference", "source", "channel"])
def test_incomplete_acknowledgement_fails_closed(monkeypatch, missing):
    entry = {k: v for k, v in _VALID.items() if k != missing}
    _set(monkeypatch, {"STANDARD_BANK:UETR-1": entry})

    with pytest.raises(BankAcknowledgementUnverifiedError):
        require_verified_bank_acknowledgement("STANDARD_BANK", "UETR-1")


@pytest.mark.parametrize(
    "channel", ["KORENET_SENTINEL", "korenet-sentinel", "SIMULATED", "FORCED", "self"]
)
def test_internally_sourced_acknowledgement_is_rejected(monkeypatch, channel):
    """The exact defect being fixed: KoreNet writing the bank's own reply."""
    _set(monkeypatch, {"STANDARD_BANK:UETR-1": {**_VALID, "channel": channel}})

    with pytest.raises(BankAcknowledgementUnverifiedError):
        require_verified_bank_acknowledgement("STANDARD_BANK", "UETR-1")


def test_acknowledgement_is_not_reused_across_payments(monkeypatch):
    _set(monkeypatch, {"STANDARD_BANK:UETR-1": _VALID})

    with pytest.raises(BankAcknowledgementUnverifiedError):
        require_verified_bank_acknowledgement("STANDARD_BANK", "UETR-2")


def test_acknowledgement_is_not_reused_across_counterparties(monkeypatch):
    _set(monkeypatch, {"STANDARD_BANK:UETR-1": _VALID})

    with pytest.raises(BankAcknowledgementUnverifiedError):
        require_verified_bank_acknowledgement("SWIFT", "UETR-1")


def test_malformed_config_fails_closed(monkeypatch):
    monkeypatch.setenv("KORE_BANK_ACKNOWLEDGEMENTS", "{not json")

    with pytest.raises(BankAcknowledgementUnverifiedError):
        require_verified_bank_acknowledgement("STANDARD_BANK", "UETR-1")


def test_missing_payment_reference_fails_closed(monkeypatch):
    _set(monkeypatch, {"STANDARD_BANK:UETR-1": _VALID})

    with pytest.raises(BankAcknowledgementUnverifiedError):
        require_verified_bank_acknowledgement("STANDARD_BANK", "")


@pytest.mark.parametrize(
    "token", ["POSITIVE", "ACKNOWLEDGED", "SETTLED", "RELEASED", "confirmed"]
)
def test_literal_positive_status_is_rejected(token):
    with pytest.raises(BankAcknowledgementUnverifiedError):
        assert_not_fabricated_status(token, "bank_ack")


def test_non_settlement_status_is_allowed():
    assert_not_fabricated_status("PENDING", "bank_ack")
    assert_not_fabricated_status(None, "bank_ack")


# --- captured-evidence path (inward-confirmation-ingestor) --------------------


class _FakeResponse:
    def __init__(self, status, payload):
        self.status = status
        self._payload = payload

    def read(self):
        return json.dumps(self._payload).encode("utf-8")

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False


def _use_evidence(monkeypatch, status=200, payload=None, boom=None):
    monkeypatch.setenv("KORE_BANK_ACK_EVIDENCE_URL", "http://ici.test/api/v1/evidence")
    monkeypatch.delenv("KORE_BANK_ACKNOWLEDGEMENTS", raising=False)

    def fake_urlopen(url, timeout=None):
        if boom is not None:
            raise boom
        return _FakeResponse(status, payload or {})

    monkeypatch.setattr(guard.urllib.request, "urlopen", fake_urlopen)


def test_captured_mt910_satisfies_the_guard(monkeypatch):
    _use_evidence(
        monkeypatch,
        payload={
            "uetr": "UETR-1",
            "bankReference": "INWARD-SB-000481",
            "source": "MT910",
            "capturedAt": "2026-08-04T00:00:00Z",
            "bankName": "Standard Bank",
        },
    )
    ack = require_verified_bank_acknowledgement("STANDARD_BANK", "UETR-1")
    assert ack["reference"] == "INWARD-SB-000481"
    assert ack["source"] == "Standard Bank"
    assert ack["channel"] == "MT910"


def test_ingestor_404_stays_fail_closed(monkeypatch):
    _use_evidence(monkeypatch, status=404, payload={})
    with pytest.raises(BankAcknowledgementUnverifiedError):
        require_verified_bank_acknowledgement("STANDARD_BANK", "UETR-NONE")


def test_ingestor_unreachable_stays_fail_closed(monkeypatch):
    _use_evidence(monkeypatch, boom=OSError("connection refused"))
    with pytest.raises(BankAcknowledgementUnverifiedError):
        require_verified_bank_acknowledgement("STANDARD_BANK", "UETR-1")


@pytest.mark.parametrize("source", ["internal", "korenet", "historical_ingestion", ""])
def test_non_bank_evidence_source_is_rejected(monkeypatch, source):
    """A record that is not an actual bank message must not pass as an ack."""
    _use_evidence(
        monkeypatch,
        payload={"bankReference": "REF-1", "source": source, "capturedAt": "t"},
    )
    with pytest.raises(BankAcknowledgementUnverifiedError):
        require_verified_bank_acknowledgement("STANDARD_BANK", "UETR-1")


def test_evidence_without_bank_reference_is_rejected(monkeypatch):
    _use_evidence(monkeypatch, payload={"source": "MT910", "capturedAt": "t"})
    with pytest.raises(BankAcknowledgementUnverifiedError):
        require_verified_bank_acknowledgement("STANDARD_BANK", "UETR-1")


def test_evidence_url_unset_does_no_network_call(monkeypatch):
    monkeypatch.delenv("KORE_BANK_ACK_EVIDENCE_URL", raising=False)
    monkeypatch.delenv("KORE_BANK_ACKNOWLEDGEMENTS", raising=False)

    def explode(*_a, **_k):
        raise AssertionError("guard must not call out when no evidence URL is set")

    monkeypatch.setattr(guard.urllib.request, "urlopen", explode)
    with pytest.raises(BankAcknowledgementUnverifiedError):
        require_verified_bank_acknowledgement("STANDARD_BANK", "UETR-1")
