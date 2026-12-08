"""Arena intelligence endpoint tests (OmegaPrime Wave 009)."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from arena.intel import compute_intelligence


def _case(kind="EXCEPTION", status="OPEN", severity="MEDIUM",
          opened_at=None):
    return {
        "kind": kind, "status": status, "severity": severity,
        "openedAt": opened_at or datetime.now(timezone.utc).isoformat(),
    }


def test_empty_stores_honest_zeroes():
    out = compute_intelligence([], [], {"valid": True, "records": 0})
    assert out["schema"] == "korenet.arena-intelligence/v1"
    assert out["cases"]["total"] == 0
    assert out["sla"]["activeBreaches"] == 0
    assert out["audit"]["chainValid"] is True
    assert "pod-local" in out["scope"]


def test_case_rollups_and_aging():
    now = datetime.now(timezone.utc)
    cases = [
        _case(kind="EXCEPTION", status="OPEN",
              opened_at=(now - timedelta(hours=2)).isoformat()),
        _case(kind="EXCEPTION", status="CLOSED",
              opened_at=(now - timedelta(minutes=5)).isoformat()),
        _case(kind="INCIDENT", status="OPEN", severity="HIGH",
              opened_at=(now - timedelta(days=2)).isoformat()),
        _case(kind="GOVERNED_PROPOSAL", status="APPROVED"),
        _case(kind="GOVERNED_PROPOSAL", status="REJECTED"),
        _case(kind="GOVERNED_PROPOSAL", status="PROPOSED"),
    ]
    out = compute_intelligence(cases, [], {"valid": True, "records": 3},
                               now=now)
    c = out["cases"]
    assert c["total"] == 6
    assert c["byKind"]["EXCEPTION"] == 2
    assert c["byKind"]["GOVERNED_PROPOSAL"] == 3
    assert c["open"] == 2
    assert c["agingBuckets"] == {"lt1h": 0, "1_24h": 1, "gt24h": 1}
    assert c["oldestOpenAgeSeconds"] > 86400
    g = out["governedProposals"]
    assert g["APPROVED"] == 1 and g["REJECTED"] == 1
    assert g["approvalRatePct"] == 50.0


def test_sla_and_audit_passthrough():
    breaches = [{"severity": "HIGH"}, {"severity": "high"}, {"severity": "LOW"}]
    out = compute_intelligence([], breaches,
                               {"valid": False, "brokenAt": "x", "records": 9})
    assert out["sla"]["activeBreaches"] == 3
    assert out["sla"]["bySeverity"] == {"HIGH": 2, "LOW": 1}
    assert out["audit"]["chainValid"] is False
    assert out["audit"]["records"] == 9


def test_naive_timestamp_treated_as_utc():
    now = datetime.now(timezone.utc)
    old = (now - timedelta(hours=3)).replace(tzinfo=None).isoformat()
    out = compute_intelligence([_case(opened_at=old)], [],
                               {"valid": True}, now=now)
    assert out["cases"]["agingBuckets"]["1_24h"] == 1


# ------------------------------------------------------------- HTTP surface

@pytest.fixture
def client():
    from fastapi.testclient import TestClient
    from arena import app as app_mod
    from arena.rbac import Persona

    class _C:
        claims = {"verified": True, "sub": "tester",
                  "roles": ["arena.super-admin"], "auth_method": "test"}
        actor = "tester"
        personas = frozenset({Persona.SUPER_ADMIN})

    app_mod.app.dependency_overrides[app_mod._ctx] = lambda: _C()
    yield TestClient(app_mod.app)
    app_mod.app.dependency_overrides.clear()


def test_intelligence_endpoint(client):
    r = client.get("/api/v1/arena/intelligence")
    assert r.status_code == 200
    body = r.json()
    assert body["schema"] == "korenet.arena-intelligence/v1"
    assert "cases" in body and "sla" in body and "audit" in body
