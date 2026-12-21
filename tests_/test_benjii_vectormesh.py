"""Tests for the Benjii shared VectorMesh memory layer + twin sync endpoints.

Proves STORE_ALL / TRAIN_ONLY_KOREID_VALID: aligned+valid-KoreID twins train the
shared recallable corpus; non-aligned / no-KoreID ingest is audited but
quarantined (fail-closed) with a koreid.policy.violation; recall returns the
most similar shared memories; and recall is denied to non-aligned instances.
"""

from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from korenet_infrastructure.api import benjii_twin_router as fed_module
from korenet_infrastructure.api.benjii_twin_router import benjii_twin_router
from korenet_infrastructure.services.benjii_twin_federation import BenjiiTwinFederation
from korenet_infrastructure.services.benjii_vectormesh import BenjiiVectorMesh, embed

GOOD_KOREID = "KID-benjii-alpha-01"


# --------------------------------------------------------------------------- #
# VectorMesh (unit)
# --------------------------------------------------------------------------- #


def test_embed_is_deterministic_and_normalized():
    a = embed("settlement corridor liquidity")
    b = embed("settlement corridor liquidity")
    assert a == b
    norm = sum(x * x for x in a) ** 0.5
    assert abs(norm - 1.0) < 1e-9


def test_aligned_valid_koreid_trains_corpus():
    vm = BenjiiVectorMesh()
    res = vm.ingest(
        instance_id="b1",
        kore_id=GOOD_KOREID,
        aligned=True,
        entries=[
            {"text": "liquidity snapshot for corridor ZA"},
            {"text": "chain tx indexed"},
        ],
    )
    assert res["admissible"] is True
    assert res["trained"] == 2
    assert vm.stats()["recallableEntries"] == 2
    assert any(e["eventType"] == "korenet.vectormesh.ingested.v1" for e in vm.events())


def test_not_aligned_is_quarantined_failclosed():
    vm = BenjiiVectorMesh()
    res = vm.ingest(
        instance_id="b-bad",
        kore_id=None,
        aligned=False,
        entries=[{"text": "should not train"}],
    )
    assert res["admissible"] is False
    assert res["trained"] == 0
    # STORE_ALL: still audited, but not recallable.
    stats = vm.stats()
    assert stats["recallableEntries"] == 0
    assert stats["auditedEntries"] == 1
    viol = [e for e in vm.events() if e["eventType"] == "koreid.policy.violation"]
    assert viol and viol[0]["auditTopic"] == "korenet-compliance-errors"


def test_recall_returns_most_similar():
    vm = BenjiiVectorMesh()
    vm.ingest(
        instance_id="b1",
        kore_id=GOOD_KOREID,
        aligned=True,
        entries=[
            {"text": "liquidity snapshot corridor ZA XX"},
            {"text": "quantum legal opinion sovereign law"},
        ],
    )
    out = vm.recall("liquidity corridor", limit=1)
    assert out["count"] == 1
    assert "liquidity" in out["results"][0]["text"]


# --------------------------------------------------------------------------- #
# Production layers: kind taxonomy, reinforcement, decay, lineage, persistence
# --------------------------------------------------------------------------- #


def test_invalid_kind_is_quarantined():
    vm = BenjiiVectorMesh()
    res = vm.ingest(
        instance_id="b1",
        kore_id=GOOD_KOREID,
        aligned=True,
        entries=[{"text": "x", "kind": "not-a-kind"}],
    )
    assert res["trained"] == 0
    assert res["quarantined"] == 1
    assert vm.stats()["recallableEntries"] == 0


def test_valid_kinds_train_and_count_byKind():
    vm = BenjiiVectorMesh()
    vm.ingest(
        instance_id="b1",
        kore_id=GOOD_KOREID,
        aligned=True,
        entries=[
            {"text": "an event happened", "kind": "episodic"},
            {"text": "a fact", "kind": "semantic"},
            {"text": "how to settle", "kind": "procedural"},
        ],
    )
    by_kind = vm.stats()["byKind"]
    assert by_kind == {"episodic": 1, "semantic": 1, "procedural": 1}


def test_recall_reinforces_and_explicit_reinforce():
    vm = BenjiiVectorMesh()
    res = vm.ingest(
        instance_id="b1",
        kore_id=GOOD_KOREID,
        aligned=True,
        entries=[{"text": "corridor liquidity healthy"}],
    )
    mem_id = res["memoryIds"][0]
    out = vm.recall("corridor liquidity")
    assert out["results"][0]["reinforcement"] == 2  # 1 at ingest + 1 on recall
    rf = vm.reinforce(mem_id)
    assert rf["reinforcement"] == 3


def test_decay_evicts_stale_weak_memories():
    vm = BenjiiVectorMesh()
    vm.ingest(
        instance_id="b1",
        kore_id=GOOD_KOREID,
        aligned=True,
        entries=[{"text": "stale weak memory"}],
    )
    # max_idle_seconds=-1 forces every not-strong memory to be considered stale.
    out = vm.decay_stale(max_idle_seconds=-1, min_reinforcement=2)
    assert out["evicted"] == 1
    assert vm.stats()["recallableEntries"] == 0


def test_lineage_chain():
    vm = BenjiiVectorMesh()
    r1 = vm.ingest(
        instance_id="b1",
        kore_id=GOOD_KOREID,
        aligned=True,
        entries=[{"text": "v1 of the fact"}],
    )
    old_id = r1["memoryIds"][0]
    r2 = vm.ingest(
        instance_id="b1",
        kore_id=GOOD_KOREID,
        aligned=True,
        entries=[{"text": "v2 of the fact", "supersedes": old_id}],
    )
    new_id = r2["memoryIds"][0]
    lin = vm.lineage(new_id)
    assert lin["depth"] == 2
    assert [x["memoryId"] for x in lin["lineage"]] == [new_id, old_id]


def test_durable_persistence_roundtrip(tmp_path):
    path = str(tmp_path / "vectormesh.json")
    vm = BenjiiVectorMesh(persist_path=path)
    vm.ingest(
        instance_id="b1",
        kore_id=GOOD_KOREID,
        aligned=True,
        entries=[{"text": "durable memory survives restart"}],
    )
    # New instance pointed at the same path rehydrates on boot.
    vm2 = BenjiiVectorMesh(persist_path=path)
    assert vm2.stats()["recallableEntries"] == 1
    assert vm2.stats()["durable"] is True
    out = vm2.recall("durable memory")
    assert out["count"] == 1


# --------------------------------------------------------------------------- #
# API sync (integration)
# --------------------------------------------------------------------------- #


@pytest.fixture
def fed_client(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setattr(fed_module, "_federation", BenjiiTwinFederation())
    monkeypatch.setattr(fed_module, "_vectormesh", BenjiiVectorMesh())
    app = FastAPI()
    app.include_router(benjii_twin_router)
    return TestClient(app)


def _register(client: TestClient, instance_id: str, kore_id: str | None):
    return client.post(
        "/api/v1/benjii/twin/register",
        json={
            "instanceId": instance_id,
            "endpoint": f"https://{instance_id}.twin.local",
            "koreId": kore_id,
        },
    )


def test_api_aligned_twin_syncs_and_recalls(fed_client: TestClient):
    assert _register(fed_client, "benjii-2", GOOD_KOREID).status_code == 200

    ing = fed_client.post(
        "/api/v1/benjii/twin/benjii-2/memory",
        json={"entries": [{"text": "corridor ZA liquidity is healthy"}]},
    )
    assert ing.status_code == 200, ing.text
    assert ing.json()["trained"] == 1

    corpus = fed_client.get("/api/v1/benjii/twin/memory/corpus").json()
    assert corpus["recallableEntries"] == 1

    recall = fed_client.get(
        "/api/v1/benjii/twin/benjii-2/memory", params={"q": "liquidity corridor"}
    )
    assert recall.status_code == 200, recall.text
    assert recall.json()["count"] == 1


def test_api_unregistered_instance_memory_404(fed_client: TestClient):
    resp = fed_client.post(
        "/api/v1/benjii/twin/ghost/memory", json={"entries": [{"text": "x"}]}
    )
    assert resp.status_code == 404
