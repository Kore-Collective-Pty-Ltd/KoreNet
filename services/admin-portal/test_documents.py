"""Full behavioural tests for the Documents layer."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, os.path.dirname(__file__))

from flask import Flask  # noqa: E402

import documents as docs  # noqa: E402


@pytest.fixture()
def client(tmp_path: Path):
    store = docs._Store(tmp_path)
    app = Flask(__name__)
    docs.register_documents(app, store=store)
    app.config["TESTING"] = True
    return app.test_client()


def _post(client, path, payload):
    return client.post(path, data=json.dumps(payload), content_type="application/json")


def _doc(client, **kw):
    payload = {"title": "Doc", "repo": "general", "body": "hello world"}
    payload.update(kw)
    return _post(client, "/api/docs/documents", payload).get_json()["document"]


def test_document_intelligence(client):
    d = _doc(
        client,
        title="Settlement policy",
        body="Settlement must complete by 2026-09-15. Contact ops@korenet.cloud. Coupon 5.25% on ISIN XS1234567890.",
    )
    intel = client.get(f"/api/docs/documents/{d['id']}/intelligence").get_json()[
        "intelligence"
    ]
    assert intel["word_count"] > 0
    assert "email" in intel["entities"]
    assert "date" in intel["entities"]
    assert any(k["term"] == "settlement" for k in intel["keywords"])


def test_semantic_search_ranking(client):
    _doc(
        client,
        title="Payment corridors",
        body="corridor routing and settlement corridors across banks",
    )
    _doc(
        client, title="Vault security", body="vault access controls and key management"
    )
    r = client.get("/api/docs/search?q=corridor").get_json()
    assert r["count"] >= 1
    assert r["results"][0]["title"] == "Payment corridors"


def test_enterprise_search_across_repos(client):
    _doc(
        client,
        title="AML policy",
        repo="policy",
        body="anti money laundering screening policy",
    )
    _doc(
        client,
        title="MSA",
        repo="contract",
        body="master services agreement screening clause",
    )
    r = client.get("/api/docs/enterprise-search?q=screening").get_json()
    assert r["count"] == 2
    assert set(r["by_repo"].keys()) == {"policy", "contract"}


def test_version_governance(client):
    d = _doc(client, body="v1 body")
    r = _post(client, f"/api/docs/documents/{d['id']}/version", {"body": "v2 body"})
    assert r.get_json()["current_version"] == 2
    versions = client.get(f"/api/docs/documents/{d['id']}/versions").get_json()
    assert len(versions["versions"]) == 2
    # version metadata must not leak body
    assert all("body" not in v for v in versions["versions"])


def test_summary(client):
    body = "KoreNet settles payments. Settlement uses corridors. Corridors route funds. Vaults hold assets. Assets are secured."
    d = _doc(client, body=body)
    s = client.get(f"/api/docs/documents/{d['id']}/summary?sentences=2").get_json()
    assert s["sentences_used"] == 2
    assert len(s["summary"]) > 0


def test_content_generation(client):
    r = _post(
        client,
        "/api/docs/generate",
        {
            "template": "Dear {{name}}, your {{product}} is ready.",
            "fields": {"name": "Ada", "product": "KoreOne card"},
        },
    )
    j = r.get_json()
    assert j["complete"] is True
    assert "Ada" in j["content"] and "KoreOne card" in j["content"]
    r2 = _post(
        client,
        "/api/docs/generate",
        {"template": "Hi {{name}} {{missing}}", "fields": {"name": "Bob"}},
    )
    assert r2.get_json()["unfilled_placeholders"] == ["missing"]


def test_policy_and_contract_repos(client):
    _doc(client, repo="policy", title="P1")
    _doc(client, repo="contract", title="C1")
    assert client.get("/api/docs/policies").get_json()["count"] == 1
    assert client.get("/api/docs/contracts").get_json()["count"] == 1


def test_evidence_immutable_and_verifiable(client):
    d = _doc(client, repo="evidence", title="E1", body="proof of settlement ref 12345")
    assert d["immutable"] is True
    assert d["evidence_hash"]
    v = client.get(f"/api/docs/evidence/{d['id']}/verify").get_json()
    assert v["integrity_intact"] is True
    # evidence cannot be versioned
    assert (
        _post(
            client, f"/api/docs/documents/{d['id']}/version", {"body": "tampered"}
        ).status_code
        == 409
    )


def test_knowledge_graph(client):
    a = _doc(client, title="A")
    b = _doc(client, title="B")
    r = _post(
        client,
        "/api/docs/graph/relate",
        {"source_id": a["id"], "target_id": b["id"], "relationship": "supersedes"},
    )
    assert r.status_code == 201
    g = client.get("/api/docs/graph").get_json()
    assert g["node_count"] == 2 and g["edge_count"] == 1
    n = client.get(f"/api/docs/graph/{a['id']}/neighbors").get_json()
    assert n["count"] == 1 and n["neighbors"][0]["id"] == b["id"]
    # relate requires existing docs
    bad = _post(
        client, "/api/docs/graph/relate", {"source_id": a["id"], "target_id": "nope"}
    )
    assert bad.status_code == 400
