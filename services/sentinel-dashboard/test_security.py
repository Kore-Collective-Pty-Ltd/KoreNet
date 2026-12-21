"""Full behavioural tests for the Security layer."""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

sys.path.insert(0, os.path.dirname(__file__))

import security as sec  # noqa: E402
from flask import Flask  # noqa: E402


@pytest.fixture()
def client(tmp_path: Path):
    store = sec._Store(tmp_path)
    app = Flask(__name__)
    sec.register_security(app, store=store)
    app.config["TESTING"] = True
    return app.test_client()


def _post(client, path, payload):
    return client.post(path, data=json.dumps(payload), content_type="application/json")


def test_zero_trust_deny_by_default(client):
    # missing everything -> deny
    r = _post(client, "/api/sec/ztna/evaluate", {})
    assert r.status_code == 403
    assert r.get_json()["decision"] == "deny"
    # fully verified -> allow
    r2 = _post(
        client,
        "/api/sec/ztna/evaluate",
        {
            "identity": {"verified": True, "mfa": True},
            "device": {"trusted": True, "compliant": True},
            "context": {"high_risk": False},
        },
    )
    assert r2.status_code == 200
    assert r2.get_json()["decision"] == "allow"


def test_threat_detection_ioc_and_bruteforce(client):
    _post(client, "/api/sec/ioc", {"type": "ip", "value": "6.6.6.6"})
    r = _post(client, "/api/sec/events", {"type": "connection", "src_ip": "6.6.6.6"})
    threats = r.get_json()["threats"]
    assert any(
        t["rule"] == "ioc_ip_match" and t["severity"] == "critical" for t in threats
    )
    # brute force: 5 failed logins from same IP
    last = None
    for _ in range(5):
        last = _post(
            client, "/api/sec/events", {"type": "failed_login", "src_ip": "10.0.0.9"}
        )
    assert any(t["rule"] == "brute_force" for t in last.get_json()["threats"])


def test_soc_dashboard(client):
    _post(client, "/api/sec/ioc", {"type": "ip", "value": "1.2.3.4"})
    _post(client, "/api/sec/events", {"type": "connection", "src_ip": "1.2.3.4"})
    soc = client.get("/api/sec/soc").get_json()
    assert soc["open_threats"] >= 1
    assert soc["by_severity"].get("critical", 0) >= 1


def test_threat_intel_lookup(client):
    _post(client, "/api/sec/ioc", {"type": "domain", "value": "evil.example"})
    hit = client.get("/api/sec/ioc/lookup?value=evil.example").get_json()
    assert hit["known_bad"] is True
    miss = client.get("/api/sec/ioc/lookup?value=good.example").get_json()
    assert miss["known_bad"] is False


def test_behavioral_analytics(client):
    # establish a stable baseline
    for _ in range(5):
        _post(
            client,
            "/api/sec/behavior",
            {"entity": "user1", "metric": "login_hour", "value": 9},
        )
    normal = _post(
        client,
        "/api/sec/behavior",
        {"entity": "user1", "metric": "login_hour", "value": 9},
    ).get_json()
    assert normal["anomaly"] is False
    spike = _post(
        client,
        "/api/sec/behavior",
        {"entity": "user1", "metric": "login_hour", "value": 3},
    ).get_json()
    assert spike["anomaly"] is True


def test_continuous_verification(client):
    allow = _post(
        client, "/api/sec/verify/session", {"signals": {"managed_device": True}}
    ).get_json()
    assert allow["action"] == "allow"
    stepup = _post(
        client, "/api/sec/verify/session", {"signals": {"new_device": True}}
    ).get_json()
    assert stepup["action"] == "step_up"
    deny = _post(
        client,
        "/api/sec/verify/session",
        {"signals": {"tor_exit_node": True, "impossible_travel": True}},
    )
    assert deny.status_code == 403
    assert deny.get_json()["action"] == "deny"


def test_data_protection_classify_and_mask(client):
    r = _post(
        client,
        "/api/sec/classify",
        {
            "fields": {
                "card_number": "4111111111111234",
                "email": "a@b.com",
                "colour": "blue",
            }
        },
    )
    f = r.get_json()["fields"]
    assert f["card_number"]["classification"] == "restricted"
    assert f["email"]["classification"] == "confidential"
    assert f["colour"]["classification"] == "public"
    assert f["card_number"]["masked"].endswith("1234")
    assert f["colour"]["masked"] == "blue"


def test_secret_rotation_status(client):
    now = datetime.now(timezone.utc)
    old = (now - timedelta(days=120)).date().isoformat()
    fresh = (now - timedelta(days=5)).date().isoformat()
    _post(
        client,
        "/api/sec/secrets",
        {"name": "old-key", "last_rotated": old, "rotation_days": 90},
    )
    _post(
        client,
        "/api/sec/secrets",
        {"name": "fresh-key", "last_rotated": fresh, "rotation_days": 90},
    )
    s = client.get("/api/sec/secrets/status").get_json()
    assert s["overdue"] == 1
    assert s["total"] == 2


def test_pentest_findings_record_only(client):
    r = _post(
        client,
        "/api/sec/pentest/finding",
        {"title": "Reflected XSS", "severity": "high", "target": "portal", "cvss": 6.1},
    )
    assert r.status_code == 201
    assert "record-only" in r.get_json()["note"]
    bad = _post(
        client, "/api/sec/pentest/finding", {"title": "x", "severity": "apocalyptic"}
    )
    assert bad.status_code == 400
    findings = client.get("/api/sec/pentest/findings").get_json()
    assert findings["by_severity"].get("high") == 1


def test_posture_scoring(client):
    base = client.get("/api/sec/posture").get_json()
    assert base["posture_score"] == 100
    assert base["grade"] == "A"
    # inject a critical threat -> score drops
    _post(client, "/api/sec/ioc", {"type": "ip", "value": "9.9.9.9"})
    _post(client, "/api/sec/events", {"type": "connection", "src_ip": "9.9.9.9"})
    after = client.get("/api/sec/posture").get_json()
    assert after["posture_score"] < 100
    assert after["open_threats"] >= 1
