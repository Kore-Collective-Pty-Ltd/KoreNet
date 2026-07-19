"""Unit tests for DefaultSources HTTP source path — real backend + fail-closed."""

from __future__ import annotations

import dataclasses

import pcr.sources as sources_mod
from pcr.config import Settings
from pcr.sources import DefaultSources


def _settings_with(**overrides) -> Settings:
    base = Settings()
    return dataclasses.replace(base, **overrides)


def test_pending_source_url_coerces_records(monkeypatch):
    settings = _settings_with(pending_source_url="http://pending.local/pending")
    captured = {}

    def fake_get(url, params, timeout_s):
        captured["url"] = url
        captured["params"] = params
        return {
            "httpStatus": 200,
            "body": {
                "pending": [
                    {"uetr": "U1", "amount": 100, "currency": "USD"},
                    {"uetr": "U2", "currency": "ZAR"},
                    {"no_uetr": True},
                ]
            },
        }

    monkeypatch.setattr(sources_mod, "_http_get_json_sync", fake_get)
    src = DefaultSources(settings)
    out = src.get_pending_payments(max_batch=10)
    assert [p.uetr for p in out] == ["U1", "U2"]
    assert out[0].amount == "100"
    assert captured["url"] == "http://pending.local/pending"
    assert captured["params"] == {"limit": "10"}


def test_pending_source_fail_closed_on_error(monkeypatch):
    settings = _settings_with(pending_source_url="http://pending.local/pending")

    def boom(url, params, timeout_s):
        raise RuntimeError("unreachable")

    monkeypatch.setattr(sources_mod, "_http_get_json_sync", boom)
    src = DefaultSources(settings)
    assert src.get_pending_payments(max_batch=10) == []


def test_evidence_source_returns_real_reference(monkeypatch):
    settings = _settings_with(evidence_source_url="http://evidence.local/ev")

    def fake_get(url, params, timeout_s):
        assert params == {"uetr": "U1"}
        return {
            "httpStatus": 200,
            "body": {"reference": "ACSR-999", "source": "MT910", "uetr": "U1"},
        }

    monkeypatch.setattr(sources_mod, "_http_get_json_sync", fake_get)
    src = DefaultSources(settings)
    ev = src.get_evidence("U1")
    assert ev is not None
    assert ev.bank_reference == "ACSR-999"
    assert ev.source == "MT910"


def test_evidence_source_no_reference_returns_none(monkeypatch):
    settings = _settings_with(evidence_source_url="http://evidence.local/ev")

    def fake_get(url, params, timeout_s):
        return {"httpStatus": 200, "body": {"uetr": "U1"}}

    monkeypatch.setattr(sources_mod, "_http_get_json_sync", fake_get)
    src = DefaultSources(settings)
    assert src.get_evidence("U1") is None


def test_evidence_source_non_200_returns_none(monkeypatch):
    settings = _settings_with(evidence_source_url="http://evidence.local/ev")

    def fake_get(url, params, timeout_s):
        return {"httpStatus": 404, "body": {}}

    monkeypatch.setattr(sources_mod, "_http_get_json_sync", fake_get)
    src = DefaultSources(settings)
    assert src.get_evidence("U1") is None


def test_evidence_mismatched_uetr_is_ignored(monkeypatch):
    settings = _settings_with(evidence_source_url="http://evidence.local/ev")

    def fake_get(url, params, timeout_s):
        return {
            "httpStatus": 200,
            "body": {"reference": "ACSR-1", "uetr": "OTHER"},
        }

    monkeypatch.setattr(sources_mod, "_http_get_json_sync", fake_get)
    src = DefaultSources(settings)
    assert src.get_evidence("U1") is None
