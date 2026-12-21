"""Engine + LICK signing + API tests."""

from __future__ import annotations

import asyncio
import json

from fastapi.testclient import TestClient
from shi.config import get_settings
from shi.engine import SelfHealingEngine
from shi.events import EventPublisher
from shi.persistence import Repository
from shi.security import LickSignature, LickSigner
from shi.upstream import UpstreamClient


def _build_engine():
    settings = get_settings()
    events = EventPublisher(settings)
    engine = SelfHealingEngine(
        settings,
        events,
        UpstreamClient(settings, events),
        Repository(settings, events),
        LickSigner(settings),
    )
    return engine, LickSigner(settings)


def test_engine_produces_signed_report(snapshot):
    engine, signer = _build_engine()
    report = asyncio.run(engine.analyze_snapshot(snapshot, "corr-1", persist=False))
    assert report.services
    assert report.root_causes
    assert report.remediations
    assert 0.0 <= report.overall_score <= 1.0
    assert signer.enabled
    assert report.lick_signature["signature"]


def test_lick_signature_verifies(snapshot):
    engine, signer = _build_engine()
    report = asyncio.run(engine.analyze_snapshot(snapshot, "corr-2", persist=False))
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
    import app as shi_app

    return TestClient(shi_app.app)


def test_health_and_ready():
    with _client() as client:
        assert client.get("/healthz").status_code == 200
        ready = client.get("/readyz")
        assert ready.status_code == 200
        assert ready.json()["persistenceBackend"] == "in-memory"


def test_analyze_snapshot_endpoint(snapshot):
    payload = json.loads(snapshot.model_dump_json(by_alias=True))
    with _client() as client:
        resp = client.post("/api/v1/shi/analyze?persist=false", json=payload)
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert body["overallState"] in ("HEALTHY", "DEGRADED", "UNHEALTHY", "CRITICAL")
        assert body["lickSignature"]["signature"]
        assert body["remediations"]
        assert any(
            r["confirmationPhrase"].startswith("CONFIRM RUNBOOK EXECUTION: ")
            for r in body["remediations"]
        )


def test_report_without_upstream_fails_closed():
    # No SHI_HEALTH_API_BASE_URL configured in the test env -> snapshot() raises
    # UPSTREAM_NOT_CONFIGURED (503) rather than fabricating health data.
    with _client() as client:
        resp = client.get("/api/v1/shi/report")
        assert resp.status_code == 503
        assert resp.json()["detail"]["error"] == "UPSTREAM_NOT_CONFIGURED"
