"""Tests for the search-event pipeline (deterministic, no external bus)."""

from __future__ import annotations

from fastapi.testclient import TestClient

from searchevents.app import create_app
from searchevents.config import Settings
from searchevents.models import SearchEventName, build_envelope


def _client() -> TestClient:
    # No service_bus_fqdn -> publisher degrades to structured log (fail-open).
    return TestClient(create_app(Settings(recent_capacity=10)))


def test_query_assigns_correlation_id_and_records():
    c = _client()
    resp = c.post("/api/v1/search/query", json={"domain": "settlements", "query": "ZAR corridor"})
    assert resp.status_code == 202
    body = resp.json()
    assert body["event"] == "SEARCH_QUERY"
    assert body["correlationId"]
    recent = c.get("/recent").json()
    assert recent["count"] == 1
    assert recent["events"][0]["correlationId"] == body["correlationId"]


def test_query_preserves_supplied_correlation_id():
    c = _client()
    cid = "11111111-1111-1111-1111-111111111111"
    resp = c.post(
        "/api/v1/search/query",
        json={"domain": "audit", "query": "MT103", "correlationId": cid},
    )
    assert resp.json()["correlationId"] == cid


def test_result_and_error_chain():
    c = _client()
    cid = "22222222-2222-2222-2222-222222222222"
    c.post("/api/v1/search/query", json={"domain": "d", "query": "q", "correlationId": cid})
    r = c.post(
        "/api/v1/search/result",
        json={"correlationId": cid, "domain": "d", "query": "q", "resultCount": 7},
    )
    assert r.status_code == 202
    e = c.post(
        "/api/v1/search/error",
        json={"correlationId": cid, "domain": "d", "query": "q", "error": "timeout"},
    )
    assert e.status_code == 202
    events = c.get("/recent").json()["events"]
    names = [ev["event"] for ev in events]
    assert names == ["SEARCH_QUERY", "SEARCH_RESULT", "SEARCH_ERROR"]
    assert events[1]["resultCount"] == 7
    assert events[2]["error"] == "timeout"
    assert events[2]["severity"] == "HIGH"


def test_ledger_is_bounded():
    c = _client()
    for i in range(25):
        c.post("/api/v1/search/query", json={"domain": "d", "query": f"q{i}"})
    recent = c.get("/recent").json()
    assert recent["count"] == 10  # capacity cap enforced
    assert recent["capacity"] == 10


def test_recent_limit_validation():
    c = _client()
    assert c.get("/recent?limit=0").status_code == 400
    assert c.get("/recent?limit=999").status_code == 400


def test_status_and_health():
    c = _client()
    st = c.get("/status").json()
    assert st["service"] == "search-events"
    assert st["busConfigured"] is False
    assert c.get("/healthz").json()["status"] == "ok"
    assert c.get("/readyz").json()["status"] == "ready"


def test_build_envelope_deterministic_shape():
    env = build_envelope(SearchEventName.RESULT, "cid", "dom", "qry", result_count=3)
    assert env["event"] == "SEARCH_RESULT"
    assert env["eventType"] == "korenet.search.result.v1"
    assert env["source"] == "search-events"
    assert env["resultCount"] == 3
    assert "error" not in env
