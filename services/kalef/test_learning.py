"""K-ALEF federated learning tests (§10, §11)."""

import pytest

import knowledge as kn
import learning as learn
import models
import registry
import store as storemod
from events import EventPublisher


def _mk():
    s = storemod.MemoryStore()
    p = EventPublisher(service="kalef-test", version="0.0.0")
    reg = registry.AgentRegistry(s, p)
    return s, reg, kn.KnowledgeEngine(s, p), learn.MultiAgentLearning(s, p), learn.FederatedAdapters(s)


def _agent(reg, aid, **kw):
    reg.register(models.AgentRegisterRequest(
        agentId=aid, agentName=aid, agentRole="r",
        agentOwner="o", actor="t", **kw))
    reg.activate(aid, "ops")


def _indexed(k, **kw):
    doc = k.submit(models.KnowledgeSubmitRequest(
        sourceType="runbook", title="t", content="c",
        artifactRef="rb-1", provenance={"rb": "rb-1"}, actor="t", **kw))
    doc = k.validate(doc["id"], "v")
    doc = k.classify(doc["id"], "v")
    return k.index(doc["id"], "v")


def test_tenant_isolation_blocks_cross_tenant_share():
    _, reg, k, mal, _ = _mk()
    _agent(reg, "a1", tenantId="t1", learningMode="FEDERATED_KNOWLEDGE")
    _agent(reg, "a2", tenantId="t2", learningMode="FEDERATED_KNOWLEDGE")
    doc = _indexed(k, tenantId="t1")
    with pytest.raises(learn.SharingDenied):
        mal.share_knowledge(doc["id"], "a1", "a2", "ops")


def test_institutional_never_leaves_boundary():
    _, reg, k, mal, _ = _mk()
    _agent(reg, "internal", learningMode="FEDERATED_KNOWLEDGE")
    _agent(reg, "chatgpt-ext", kind="external",
           learningMode="FEDERATED_KNOWLEDGE")
    doc = _indexed(k, classifications=["INSTITUTIONAL"])
    with pytest.raises(learn.SharingDenied):
        mal.share_knowledge(doc["id"], "internal", "chatgpt-ext", "ops")


def test_mode_a_cannot_push_to_external():
    _, reg, k, mal, _ = _mk()
    _agent(reg, "fleet-1", learningMode="CENTRALIZED_EVALUATION")
    _agent(reg, "chatgpt-ext", kind="external",
           learningMode="FEDERATED_KNOWLEDGE")
    doc = _indexed(k)
    with pytest.raises(learn.SharingDenied):
        mal.share_knowledge(doc["id"], "fleet-1", "chatgpt-ext", "ops")


def test_federated_knowledge_share_allowed():
    _, reg, k, mal, _ = _mk()
    _agent(reg, "a1", learningMode="FEDERATED_KNOWLEDGE")
    _agent(reg, "a2", learningMode="FEDERATED_KNOWLEDGE")
    doc = _indexed(k)
    receipt = mal.share_knowledge(doc["id"], "a1", "a2", "ops")
    assert receipt["from"] == "a1" and receipt["to"] == "a2"


def test_mode_c_eligibility_gate():
    _, reg, _, _, fed = _mk()
    _agent(reg, "trainable", learningMode="FEDERATED_TRAINING",
           trainingEligibility="FULL")
    _agent(reg, "closed-model", kind="external",
           learningMode="FEDERATED_KNOWLEDGE",
           trainingEligibility="FEEDBACK_ONLY")
    ok = fed.training_eligibility("trainable")
    assert ok["eligible"] is True
    no = fed.training_eligibility("closed-model")
    assert no["eligible"] is False
    assert "agent_not_in_mode_c" in no["blockedBy"]
