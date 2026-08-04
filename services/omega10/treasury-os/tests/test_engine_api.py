"""Engine (LICK signing + proposals) + API tests."""

from __future__ import annotations

import asyncio
import json

from fastapi.testclient import TestClient
from tos.config import get_settings
from tos.engine import TreasuryEngine
from tos.events import EventPublisher
from tos.persistence import Repository
from tos.runbooks import APPROVED_RUNBOOKS
from tos.security import LickSignature, LickSigner
from tos.upstream import UpstreamClient


def _build_engine():
    settings = get_settings()
    events = EventPublisher(settings)
    engine = TreasuryEngine(
        settings,
        events,
        UpstreamClient(settings, events),
        Repository(settings, events),
        LickSigner(settings),
    )
    return engine, LickSigner(settings)


def test_engine_signed_report_and_proposals(snapshot):
    engine, signer = _build_engine()
    report = asyncio.run(engine.analyze_snapshot(snapshot, "corr-1", persist=False))
    assert report.positions
    assert report.liquidity_coverage is not None
    assert report.funding_gaps
    assert report.proposals  # USD + ZAR shortfalls -> funding proposals
    for p in report.proposals:
        assert p.runbook_id in APPROVED_RUNBOOKS
        assert p.confirmation_phrase == f"CONFIRM RUNBOOK EXECUTION: {p.runbook_id}"
        assert p.execution_tool == "runbooks_execute"
    usd_funding = next(
        p
        for p in report.proposals
        if p.runbook_id == "RB-TREASURY-FUND-001" and p.currency == "USD"
    )
    assert usd_funding.amount == 10000000
    assert usd_funding.confirmation_phrase == (
        "CONFIRM RUNBOOK EXECUTION: RB-TREASURY-FUND-001"
    )
    assert usd_funding.execution_tool == "runbooks_execute"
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
    import app as tos_app

    return TestClient(tos_app.app)


def test_health_ready():
    with _client() as client:
        assert client.get("/healthz").status_code == 200
        r = client.get("/readyz")
        assert r.status_code == 200
        assert r.json()["persistenceBackend"] == "in-memory"
        assert r.json()["baseCurrency"] == "USD"


def test_analyze_snapshot_endpoint(snapshot):
    payload = json.loads(snapshot.model_dump_json(by_alias=True))
    with _client() as client:
        resp = client.post("/api/v1/tos/analyze?persist=false", json=payload)
        assert resp.status_code == 200, resp.text
        body = resp.json()
        assert body["baseCurrency"] == "USD"
        assert body["positions"]
        assert body["lickSignature"]["signature"]
        assert body["proposals"]
        assert any(
            p["confirmationPhrase"].startswith("CONFIRM RUNBOOK EXECUTION: ")
            for p in body["proposals"]
        )
        # money serialised as strings, not floats
        assert isinstance(body["totalAvailableBase"], str)


def test_report_without_upstream_fails_closed():
    with _client() as client:
        r = client.get("/api/v1/tos/report")
        assert r.status_code == 503
        assert r.json()["detail"]["error"] == "UPSTREAM_NOT_CONFIGURED"
