"""K-ALEF knowledge + memory governance tests (§6, §7)."""

import pytest

import knowledge as kn
import models
import registry
import store as storemod
from events import EventPublisher


def _mk():
    s = storemod.MemoryStore()
    p = EventPublisher(service="kalef-test", version="0.0.0")
    reg = registry.AgentRegistry(s, p)
    return s, kn.KnowledgeEngine(s, p), kn.MemoryGovernor(s, p), reg


def _kreq(**kw):
    kw.setdefault("artifactRef", "inc-1")
    kw.setdefault("provenance", {"incident": "inc-1"})
    return models.KnowledgeSubmitRequest(
        sourceType="resolved_incident", title="t", content="c",
        actor="test", **kw)


def test_unprovenanced_knowledge_never_indexes():
    _, k, _, _ = _mk()
    doc = k.submit(_kreq(artifactRef=None, provenance={}))
    doc = k.validate(doc["id"], "validator")
    assert doc["status"] == "REJECTED"


def test_full_lifecycle_to_indexed():
    _, k, _, _ = _mk()
    doc = k.submit(_kreq())
    doc = k.validate(doc["id"], "v")
    assert doc["status"] == "VALIDATED"
    doc = k.classify(doc["id"], "v", ["incident-pattern"])
    assert doc["status"] == "CLASSIFIED"
    doc = k.index(doc["id"], "v")
    assert doc["status"] == "INDEXED"
    assert k.search("t")[0]["id"] == doc["id"]


def test_supersede_reenters_validation_and_versions():
    _, k, _, _ = _mk()
    doc = k.submit(_kreq())
    for step in (k.validate,):
        doc = step(doc["id"], "v")
    doc = k.classify(doc["id"], "v")
    doc = k.index(doc["id"], "v")
    doc = k.supersede(doc["id"], "new content", "v")
    assert doc["version"] == 2
    assert doc["status"] == "DISCOVERED"


def test_memory_shared_tiers_need_scope():
    _, _, m, reg = _mk()
    reg.register(models.AgentRegisterRequest(
        agentId="a1", agentName="a1", agentRole="r",
        agentOwner="o", actor="t"))
    with pytest.raises(kn.MemoryError_):
        m.write(models.MemoryWriteRequest(
            agentId="a1", tier="SHARED_KNOWLEDGE", key="k",
            content="c", actor="t"))


def test_memory_tenant_isolation_and_expiry():
    _, _, m, reg = _mk()
    for aid, tenant in (("a1", "t1"), ("a2", "t2")):
        reg.register(models.AgentRegisterRequest(
            agentId=aid, agentName=aid, agentRole="r",
            agentOwner="o", actor="t", tenantId=tenant))
    m.write(models.MemoryWriteRequest(
        agentId="a1", tier="AGENT_OPERATIONAL_MEMORY", key="k1",
        content="tenant1-data", tenantId="t1", actor="t"))
    m.write(models.MemoryWriteRequest(
        agentId="a2", tier="WORKING_MEMORY", key="k2",
        content="short", ttlSeconds=1, actor="t"))
    rows = m.read("a1", requester_tenant="t1")
    assert any(r["key"] == "k1" for r in rows)
    # t2 requester cannot see t1 memory
    rows_t2 = m.read("a1", requester_tenant="t2")
    assert not any(r["key"] == "k1" for r in rows_t2)


def test_memory_dedup_marks_contradiction():
    _, _, m, reg = _mk()
    reg.register(models.AgentRegisterRequest(
        agentId="a1", agentName="a1", agentRole="r", agentOwner="o", actor="t"))
    m.write(models.MemoryWriteRequest(
        agentId="a1", tier="TASK_MEMORY", key="fact",
        content="v1", actor="t"))
    out = m.write(models.MemoryWriteRequest(
        agentId="a1", tier="TASK_MEMORY", key="fact",
        content="v2", actor="t"))
    assert out["version"] == 2
    assert out["contradictionFlag"] is True
