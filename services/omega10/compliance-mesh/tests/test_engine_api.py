"""Engine (LICK signing + risk + proposals) + API tests."""

from __future__ import annotations

import asyncio
import json

from acm.config import get_settings
from acm.engine import ComplianceEngine
from acm.events import EventPublisher
from acm.models import RiskLevel
from acm.persistence import Repository
from acm.runbooks import APPROVED_RUNBOOKS
from acm.security import LickSignature, LickSigner
from acm.upstream import UpstreamClient
from fastapi.testclient import TestClient


def _build_engine():
    settings = get_settings()
    events = EventPublisher(settings)
    engine = ComplianceEngine(
        settings,
        events,
        UpstreamClient(settings, events),
        Repository(settings, events),
        LickSigner(settings),
    )
    return engine, LickSigner(settings)


def test_engine_signed_report_and_risk(snapshot):
    engine, signer = _build_engine()
    report = asyncio.run(engine.analyze_snapshot(snapshot, "corr-1", persist=False))
    # A sanctions hit forces CRITICAL overall risk.
    assert report.overall_risk == RiskLevel.CRITICAL
    assert report.screening_hits
    assert report.monitoring_alerts
    assert report.proposals
    for p in report.proposals:
        assert p.runbook_id in APPROVED_RUNBOOKS
        assert p.confirmation_phrase == f"CONFIRM RUNBOOK EXECUTION: {p.runbook_id}"
        assert p.execution_tool == "runbooks_execute"
    assert signer.enabled
    assert report.lick_signature["signature"]


def test_proposal_coverage(snapshot):
    engine, _ = _build_engine()
    report = asyncio.run(engine.analyze_snapshot(snapshot, "corr-2", persist=False))
    runbooks = {p.runbook_id for p in report.proposals}
    assert "RB-COMPLIANCE-HOLD-001" in runbooks  # sanctions hit
    assert "RB-KYC-REMEDIATE-001" in runbooks  # p2 incomplete KYC
    assert "RB-SAR-FILE-001" in runbooks  # structuring / high-risk
    assert "RB-OBLIGATION-ESCALATE-001" in runbooks  # overdue FATF STR


def test_lick_signature_verifies(snapshot):
    engine, signer = _build_engine()
    report = asyncio.run(engine.analyze_snapshot(snapshot, "corr-3", persist=False))
    signable = report.model_dump(
        by_alias=True, exclude={"lick_signature", "generated_at"}
    )
    sig = LickSignature(
        signature=report.lick_signature["signature"],
        timestamp=report.lick_signature["timestamp"],
        nonce=report.lick_signature["nonce"],
        key_id=report.lick_signature["keyId"],
    )
    assert signer.verify(signable, sig)


def _client():
    import app as acm_app

    return TestClient(acm_app.app)


def test_health_ready():
    with _client() as client:
        assert client.get("/healthz").status_code == 200
        r = client.get("/readyz")
        assert r.status_code == 200
        assert r.json()["persistenceBackend"] == "in-memory"


def test_analyze_snapshot_endpoint(snapshot):
    payload = json.loads(snapshot.model_dump_json(by_alias=True))
    with _client() as client:
        resp = client.post("/api/v1/acm/analyze?persist=false", json=payload)
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert body["overallRisk"] == "CRITICAL"
        assert body["screeningHits"]
        assert body["lickSignature"]["signature"]
        assert any(
            p["confirmationPhrase"].startswith("CONFIRM RUNBOOK EXECUTION: ")
            for p in body["proposals"]
        )


def test_report_without_upstream_fails_closed():
    with _client() as client:
        r = client.get("/api/v1/acm/report")
        assert r.status_code == 503
        assert r.json()["detail"]["error"] == "UPSTREAM_NOT_CONFIGURED"
