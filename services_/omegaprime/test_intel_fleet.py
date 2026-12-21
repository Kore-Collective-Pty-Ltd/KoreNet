"""Intelligence fleet surface tests (OmegaPrime Wave 012)."""

from __future__ import annotations

import io
import json
import urllib.error

import pytest

import intel_fleet


class _Resp(io.BytesIO):
    status = 200

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _entry():
    return {"id": "aml-intelligence", "domain": "financial",
            "jurisdictional": False}


def test_catalog_covers_expected_fleets():
    fin = {e["id"] for e in intel_fleet.FINANCIAL_FLEET}
    sov = {e["id"] for e in intel_fleet.SOVEREIGN_FLEET}
    assert len(fin) == 10 and "aml-intelligence" in fin
    assert "sanctions-intelligence" in fin
    assert sov == {"koreid", "korekyc", "korenet-sovereign-core",
                   "licksovereign"}


def test_service_name_mapping():
    assert intel_fleet._service_name(_entry()) == "omega30-aml-intelligence"
    sov = {"id": "koreid", "domain": "sovereign-jurisdictional"}
    assert intel_fleet._service_name(sov) == "koreid"


def test_probe_up(monkeypatch):
    def fake_urlopen(req, timeout=None):
        assert "omega30-aml-intelligence" in req
        return _Resp(json.dumps({"status": "healthy",
                                 "version": "1.0.0"}).encode())

    monkeypatch.setattr(intel_fleet.urllib.request, "urlopen", fake_urlopen)
    out = intel_fleet.probe_entry(_entry())
    assert out["status"] == "UP"
    assert out["detail"]["version"] == "1.0.0"
    assert out["latencyMs"] >= 0


def test_probe_http_error_is_degraded(monkeypatch):
    def fake_urlopen(req, timeout=None):
        raise urllib.error.HTTPError(req, 503, "x", {},
                                     io.BytesIO(b"{}"))

    monkeypatch.setattr(intel_fleet.urllib.request, "urlopen", fake_urlopen)
    out = intel_fleet.probe_entry(_entry())
    assert out["status"] == "DEGRADED"
    assert out["detail"]["httpStatus"] == 503


def test_probe_transport_error_is_down(monkeypatch):
    def fake_urlopen(req, timeout=None):
        raise urllib.error.URLError("refused")

    monkeypatch.setattr(intel_fleet.urllib.request, "urlopen", fake_urlopen)
    out = intel_fleet.probe_entry(_entry())
    assert out["status"] == "DOWN"
    assert "URLError" in out["detail"]["error"]


def test_overview_aggregates(monkeypatch):
    def fake_urlopen(req, timeout=None):
        if "aml-intelligence" in req:
            return _Resp(b'{"status":"healthy"}')
        raise urllib.error.URLError("down")

    monkeypatch.setattr(intel_fleet.urllib.request, "urlopen", fake_urlopen)
    out = intel_fleet.fleet_overview(timeout=0.1)
    assert out["schema"] == intel_fleet.SCHEMA
    assert out["totals"]["services"] == 14
    assert out["totals"]["up"] == 1
    fin = out["fleets"]["financial"]
    assert fin["count"] == 10 and fin["down"] == 9
    sov = out["fleets"]["sovereign-jurisdictional"]
    assert sov["count"] == 4 and sov["down"] == 4


def test_detail_unknown_returns_none():
    assert intel_fleet.fleet_detail("nonexistent") is None


def test_detail_known(monkeypatch):
    monkeypatch.setattr(
        intel_fleet.urllib.request, "urlopen",
        lambda req, timeout=None: _Resp(b'{"status":"ok"}'))
    out = intel_fleet.fleet_detail("koreid")
    assert out["id"] == "koreid"
    assert out["service"] == "koreid"
