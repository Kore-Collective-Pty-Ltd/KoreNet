"""Full behavioural tests for the NCD Platform modernisation layer."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, os.path.dirname(__file__))

import ncd_platform as np  # noqa: E402
from flask import Flask  # noqa: E402


@pytest.fixture()
def client(tmp_path: Path):
    store = np._Store(tmp_path)
    app = Flask(__name__)
    np.register_ncd_platform(app, store=store)
    app.config["TESTING"] = True
    return app.test_client()


def _post(client, path, payload):
    return client.post(path, data=json.dumps(payload), content_type="application/json")


def _make(client, **overrides):
    payload = {
        "bank": "Investec",
        "currency": "USD",
        "face_value": "100000000.00",
        "coupon_rate": "5.25",
        "issue_date": "2026-01-15",
        "maturity_date": "2027-01-15",
        "issue_price": "98000000.00",
    }
    payload.update(overrides)
    return _post(client, "/api/ncd/instruments", payload)


def test_generate_isin_is_valid():
    isin = np.generate_isin(seed="instrument-123")
    assert np._isin_luhn_ok(isin)
    assert len(isin) == 12
    # deterministic
    assert np.generate_isin(seed="instrument-123") == isin


def test_registry_automation_on_create(client):
    resp = _make(client)
    assert resp.status_code == 201
    body = resp.get_json()
    inst = body["instrument"]
    assert inst["isin"]
    assert np._isin_luhn_ok(inst["isin"])
    assert inst["isin_source"] == "auto"
    assert inst["cins"]
    assert body["registry"]["status"] == "registered"


def test_reject_invalid_provided_isin(client):
    resp = _make(client, isin="SP0000000000")
    assert resp.status_code == 400


def test_lifecycle_state_machine(client):
    inst = _make(client).get_json()["instrument"]
    iid = inst["id"]
    assert inst["lifecycle_state"] == "configured"
    for target in ("issued", "registered", "active", "matured", "redeemed"):
        r = _post(client, f"/api/ncd/instruments/{iid}/transition", {"to": target})
        assert r.status_code == 200, target
    # terminal: redeemed -> issued illegal
    bad = _post(client, f"/api/ncd/instruments/{iid}/transition", {"to": "issued"})
    assert bad.status_code == 409


def test_search(client):
    _make(client, bank="Investec")
    _make(client, bank="Barclays", currency="GBP", face_value="50000000.00")
    r = client.get("/api/ncd/search?bank=investec").get_json()
    assert r["count"] == 1
    r2 = client.get("/api/ncd/search?currency=GBP&min_amount=10000000").get_json()
    assert r2["count"] == 1


def test_yield_analytics(client):
    inst = _make(client).get_json()["instrument"]
    y = client.get(
        f"/api/ncd/instruments/{inst['id']}/yield?as_of=2026-07-15"
    ).get_json()["yield"]
    # annual coupon = 100,000,000 * 5.25% = 5,250,000
    assert y["annual_coupon"] == "5250000.00"
    assert y["accrual_basis"] == "ACT/365"
    assert float(y["accrued_interest"]) > 0
    assert y["yield_to_maturity"] is not None


def test_maturity_tracking(client):
    _make(client, maturity_date="2027-01-15")
    r = client.get("/api/ncd/maturities?as_of=2026-07-15").get_json()
    assert r["ladder"][0]["days_to_maturity"] is not None
    assert sum(r["buckets"].values()) == 1


def test_portfolio(client):
    _make(client, bank="Investec")
    _make(client, bank="Barclays")
    pf = client.get("/api/ncd/portfolio").get_json()
    assert pf["total_instruments"] == 2
    assert "USD" in pf["by_currency"]


def test_sovereign_assets(client):
    _make(client, tier="quantum-sovereign")
    _make(client, bank="Retail")
    sa = client.get("/api/ncd/sovereign-assets").get_json()
    assert sa["count"] == 1


def test_verification(client):
    inst = _make(client).get_json()["instrument"]
    v = client.get(f"/api/ncd/instruments/{inst['id']}/verify").get_json()
    assert v["verified"] is True
    assert all(c["passed"] for c in v["checks"])


def test_audit_hash_chain(client):
    _make(client)
    _make(client)
    audit = client.get("/api/ncd/audit").get_json()
    assert audit["chain_intact"] is True
    assert audit["count"] >= 2


def test_real_time_report(client):
    _make(client)
    rep = client.get("/api/ncd/report").get_json()
    assert rep["instrument_count"] == 1
    assert rep["audit"]["chain_intact"] is True
    assert float(rep["total_face_value"]) == 100000000.00
