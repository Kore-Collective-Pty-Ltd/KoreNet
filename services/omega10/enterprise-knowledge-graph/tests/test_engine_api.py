"""Engine (LICK signing) + API tests."""

from __future__ import annotations

import asyncio
import json

from ekg.config import get_settings
from ekg.engine import GraphEngine
from ekg.events import EventPublisher
from ekg.ingest import UpstreamProjector
from ekg.persistence import Repository
from ekg.security import LickSignature, LickSigner
from fastapi.testclient import TestClient


def _build_engine():
    settings = get_settings()
    events = EventPublisher(settings)
    repo = Repository(settings, events)
    projector = UpstreamProjector(settings, events)
    signer = LickSigner(settings)
    return GraphEngine(settings, events, repo, projector, signer), signer


def test_engine_signs_results(snapshot):
    engine, signer = _build_engine()
    asyncio.run(engine.ingest_snapshot(snapshot, "corr-1", persist=False))
    res = engine.search("payment", "corr-2")
    assert res.lick_signature["signature"]
    signable = res.model_dump(by_alias=True, exclude={"lick_signature", "generated_at"})
    sig = LickSignature(
        signature=res.lick_signature["signature"],
        timestamp=res.lick_signature["timestamp"],
        nonce=res.lick_signature["nonce"],
        key_id=res.lick_signature["keyId"],
    )
    assert signer.verify(signable, sig)


def _client():
    import app as ekg_app

    return TestClient(ekg_app.app)


def test_health_ready():
    with _client() as client:
        assert client.get("/healthz").status_code == 200
        r = client.get("/readyz")
        assert r.status_code == 200
        assert r.json()["persistenceBackend"] == "in-memory"


def test_ingest_and_query(snapshot):
    payload = json.loads(snapshot.model_dump_json(by_alias=True))
    with _client() as client:
        ing = client.post("/api/v1/ekg/ingest?persist=false", json=payload)
        assert ing.status_code == 200, ing.text
        assert ing.json()["result"]["nodeCount"] == 10

        # search
        s = client.get("/api/v1/ekg/search?q=payment")
        assert s.status_code == 200
        hits = s.json()["result"]["hits"]
        assert hits and hits[0]["node"]["id"] == "service:payment-api"

        # shortest path
        p = client.get(
            "/api/v1/ekg/path?source=service:payment-api&target=incident:INC-1"
        )
        assert p.json()["result"]["found"] is True
        assert p.json()["result"]["length"] == 2

        # stats + LICK signature present
        st = client.get("/api/v1/ekg/stats")
        assert st.json()["result"]["nodeCount"] == 10
        assert st.json()["lickSignature"]["signature"]


def test_resolve_endpoint(snapshot):
    payload = json.loads(snapshot.model_dump_json(by_alias=True))
    with _client() as client:
        client.post("/api/v1/ekg/ingest?persist=false", json=payload)
        r = client.post("/api/v1/ekg/resolve?dry_run=true")
        assert r.status_code == 200
        assert r.json()["result"]["merged"]


def test_project_without_upstream_fails_closed():
    with _client() as client:
        r = client.post("/api/v1/ekg/project")
        assert r.status_code == 503
        assert r.json()["detail"]["error"] == "UPSTREAM_NOT_CONFIGURED"
