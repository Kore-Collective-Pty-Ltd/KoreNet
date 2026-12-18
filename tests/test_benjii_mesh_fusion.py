"""Tests for the 3 fused layers: prime-mesh bridge, brain fan-in, dream cycle."""

from __future__ import annotations

from typing import Any, Dict, List

import pytest

from korenet_infrastructure.services.benjii_brain_fanin import (
    fan_in_memory_records,
    run_dream_cycle,
)
from korenet_infrastructure.services.benjii_prime_mesh_bridge import PrimeMeshBridge
from korenet_infrastructure.services.benjii_vectormesh import BenjiiVectorMesh

GOOD_KOREID = "KID-benjii-alpha-01"


# --------------------------------------------------------------------------- #
# 1) Fusion: prime-mesh bridge write-through
# --------------------------------------------------------------------------- #


def test_bridge_disabled_when_no_url():
    b = PrimeMeshBridge(base_url="")
    assert b.enabled is False
    assert b.mirror_entries([{"koreId": GOOD_KOREID, "text": "x"}]) == 0


def test_bridge_mirrors_admissible_ingest():
    calls: List[Dict[str, Any]] = []

    def fake_transport(
        url: str, payload: Dict[str, Any], headers: Dict[str, str], timeout: float
    ) -> Dict[str, Any]:
        calls.append({"url": url, "payload": payload})
        return {"kore_id": payload["kore_id"], "verified": True}

    bridge = PrimeMeshBridge(
        base_url="http://prime.local:8080", transport=fake_transport, env={}
    )
    vm = BenjiiVectorMesh(prime_bridge=bridge)
    res = vm.ingest(
        instance_id="b1",
        kore_id=GOOD_KOREID,
        aligned=True,
        entries=[{"text": "corridor liquidity", "kind": "semantic"}],
    )
    assert res["trained"] == 1
    assert res["primeSynced"] == 1
    assert calls[0]["url"].endswith("/api/v1/mesh/store")
    assert calls[0]["payload"]["kore_id"].startswith("KID-MEM-MESH-")
    assert calls[0]["payload"]["payload"]["lineageKoreId"] == GOOD_KOREID


def test_bridge_quest_signature_matches_benjii_prime_contract():
    import json
    import os
    import sys

    sys.path.insert(
        0, os.path.join(os.path.dirname(__file__), "..", "services", "shared")
    )
    from quest_security import QuestConfig, QuestValidator

    seen: List[Dict[str, Any]] = []

    def fake_transport(
        url: str, payload: Dict[str, Any], headers: Dict[str, str], timeout: float
    ) -> Dict[str, Any]:
        seen.append({"payload": payload, "headers": headers})
        return {"ok": True}

    bridge = PrimeMeshBridge(
        base_url="http://prime.local:8080",
        transport=fake_transport,
        env={
            "BENJII_PRIME_JWT_SECRET": "quest-jwt-secret",
            "BENJII_PRIME_LICK_HMAC_KEY": "quest-lick-secret",
        },
    )
    out = bridge.store(GOOD_KOREID, {"memoryId": "m1", "text": "fact"})
    assert out["synced"] is True
    assert out["questSigned"] is True

    body = json.dumps(seen[0]["payload"]).encode("utf-8")
    validator = QuestValidator(
        QuestConfig(
            issuer="https://auth.korenet.cloud",
            audience="korenet-fleet",
            jwt_algorithm="HS256",
            jwt_key="quest-jwt-secret",
            lick_key_resolver=lambda agent_id: "quest-lick-secret",
        )
    )
    ctx = validator.validate(seen[0]["headers"], body)
    assert ctx["agent_id"] == "korenet-infrastructure-fastapi"
    assert ctx["kore_id"] == seen[0]["payload"]["kore_id"]


def test_bridge_failclosed_on_transport_error():
    def boom(
        url: str, payload: Dict[str, Any], headers: Dict[str, str], timeout: float
    ) -> Dict[str, Any]:
        raise RuntimeError("prime unreachable")

    events: List[Dict[str, Any]] = []
    bridge = PrimeMeshBridge(
        base_url="http://prime.local:8080",
        transport=boom,
        event_sink=events.append,
        env={},
    )
    vm = BenjiiVectorMesh(prime_bridge=bridge)
    res = vm.ingest(
        instance_id="b1",
        kore_id=GOOD_KOREID,
        aligned=True,
        entries=[{"text": "will fail to sync"}],
    )
    # Local ingest still succeeds; sync count is 0; failure is reported.
    assert res["trained"] == 1
    assert res["primeSynced"] == 0
    assert any(e["eventType"] == "vectormesh.prime_sync.failed" for e in events)
    assert events[0]["auditTopic"] == "korenet-infrastructure-errors"


# --------------------------------------------------------------------------- #
# 2) Brain-layer fan-in (memory-mcp -> corpus)
# --------------------------------------------------------------------------- #


def test_brain_fanin_maps_memory_types():
    vm = BenjiiVectorMesh()
    res = fan_in_memory_records(
        vm,
        instance_id="b1",
        kore_id=GOOD_KOREID,
        aligned=True,
        records=[
            {"content": "an event", "memoryType": "episodic"},
            {"content": "a procedure", "memoryType": "procedural"},
            {"content": "unknown type falls back", "memoryType": "weird"},
        ],
    )
    assert res["trained"] == 3
    assert res["brainSource"] == "memory-mcp"
    by_kind = vm.stats()["byKind"]
    assert by_kind["episodic"] == 1
    assert by_kind["procedural"] == 1
    assert by_kind["semantic"] == 1  # unknown -> semantic


def test_brain_fanin_quarantined_when_not_aligned():
    vm = BenjiiVectorMesh()
    res = fan_in_memory_records(
        vm,
        instance_id="b1",
        kore_id=None,
        aligned=False,
        records=[{"content": "x", "memoryType": "semantic"}],
    )
    assert res["admissible"] is False
    assert vm.stats()["recallableEntries"] == 0


# --------------------------------------------------------------------------- #
# 3) Dream cycle (dream-mcp: decay + distill)
# --------------------------------------------------------------------------- #


def test_dream_cycle_dry_run_reports_without_mutating():
    vm = BenjiiVectorMesh()
    vm.ingest(
        instance_id="b1",
        kore_id=GOOD_KOREID,
        aligned=True,
        entries=[{"text": "same fact"}, {"text": "same fact"}, {"text": "unique"}],
    )
    out = run_dream_cycle(vm, dry_run=True)
    assert out["dryRun"] is True
    assert out["wouldDistill"] == 1  # two "same fact" -> collapse 1
    assert vm.stats()["recallableEntries"] == 3  # unchanged


def test_dream_cycle_live_distills_and_decays():
    vm = BenjiiVectorMesh()
    vm.ingest(
        instance_id="b1",
        kore_id=GOOD_KOREID,
        aligned=True,
        entries=[{"text": "same fact"}, {"text": "same fact"}, {"text": "unique"}],
    )
    out = run_dream_cycle(vm, dry_run=False, max_idle_seconds=10_000)
    assert out["dryRun"] is False
    assert out["distilled"] == 1
    assert vm.stats()["recallableEntries"] == 2


def test_distill_folds_reinforcement():
    vm = BenjiiVectorMesh()
    r = vm.ingest(
        instance_id="b1",
        kore_id=GOOD_KOREID,
        aligned=True,
        entries=[{"text": "dup"}, {"text": "dup"}],
    )
    vm.reinforce(r["memoryIds"][0])  # winner side reinforced
    res = vm.distill_duplicates()
    assert res["collapsed"] == 1
    remaining = vm.snapshot()["corpus"]
    assert len(remaining) == 1
    # reinforcement folded: (2 after reinforce) + (1) = 3
    assert remaining[0]["reinforcement"] == 3
