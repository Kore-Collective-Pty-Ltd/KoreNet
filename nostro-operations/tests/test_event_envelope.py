"""Tests for the shared KoreNet observability module (event law + gating)."""
import hashlib
import hmac
import os
import sys

import pytest

_COMMON = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "nostro-services", "common"
)
sys.path.insert(0, os.path.abspath(_COMMON))

import korenet_observability as kobs


def test_event_envelope_has_mandatory_fields():
    event = kobs.build_event("test.type", {"k": "v"}, correlation_id="corr-1",
                             causation_id="cause-1")
    assert event["eventType"] == "test.type"
    assert event["correlationId"] == "corr-1"
    assert event["causationId"] == "cause-1"
    assert event["timestampUtc"].endswith("+00:00")
    assert event["payload"] == {"k": "v"}


def test_event_envelope_generates_ids_when_missing():
    event = kobs.build_event("test.type", {})
    assert event["correlationId"]
    assert event["causationId"] == ""


def test_lick_headers_sign_body(monkeypatch):
    monkeypatch.setattr(kobs, "LICK_HMAC_KEY", "test-key")
    headers = kobs.lick_sign_headers("body")
    assert set(headers) == {
        "X-Kore-LICK-Signature", "X-Kore-LICK-Timestamp", "X-Kore-LICK-Nonce"
    }
    expected = hmac.new(
        b"test-key",
        f"{headers['X-Kore-LICK-Timestamp']}.{headers['X-Kore-LICK-Nonce']}.body".encode(),
        hashlib.sha256,
    ).hexdigest()
    assert headers["X-Kore-LICK-Signature"] == expected


def test_lick_headers_empty_without_key(monkeypatch):
    monkeypatch.setattr(kobs, "LICK_HMAC_KEY", None)
    assert kobs.lick_sign_headers("body") == {}
    assert not kobs.lick_ready()


def test_gated_actions_fail_closed_by_default(monkeypatch):
    monkeypatch.setattr(kobs, "EXECUTION_MODE", "propose")
    monkeypatch.setattr(kobs, "ARM_ENVELOPE", "")
    permitted, reason = kobs.gated_execution_permitted("force_settle")
    assert not permitted
    assert "proposal" in reason


def test_armed_without_envelope_fails_closed(monkeypatch):
    monkeypatch.setattr(kobs, "EXECUTION_MODE", "armed")
    monkeypatch.setattr(kobs, "ARM_ENVELOPE", "")
    permitted, reason = kobs.gated_execution_permitted("force_settle")
    assert not permitted
    assert "fail closed" in reason


def test_armed_with_envelope_permits(monkeypatch):
    monkeypatch.setattr(kobs, "EXECUTION_MODE", "armed")
    monkeypatch.setattr(kobs, "ARM_ENVELOPE", "envelope-abc123")
    permitted, _ = kobs.gated_execution_permitted("force_settle")
    assert permitted


def test_arm_fingerprint_empty_without_envelope(monkeypatch):
    monkeypatch.setattr(kobs, "ARM_ENVELOPE", "")
    assert kobs.arm_fingerprint() == ""


def test_arm_fingerprint_is_stable_hash(monkeypatch):
    monkeypatch.setattr(kobs, "ARM_ENVELOPE", "envelope-abc123")
    fp = kobs.arm_fingerprint()
    assert fp == hashlib.sha256(b"envelope-abc123").hexdigest()[:12]
    assert kobs.arm_fingerprint() == fp
