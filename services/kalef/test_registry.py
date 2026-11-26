"""K-ALEF registry tests — universal agent discovery & capability matching."""

import models
import registry
import store as storemod
from events import EventPublisher


def _mk():
    s = storemod.MemoryStore()
    p = EventPublisher(service="kalef-test", version="0.0.0")
    return s, p, registry.AgentRegistry(s, p)


def _agent(aid="benjii-prime", **kw):
    return models.AgentRegisterRequest(
        agentId=aid,
        agentName=kw.pop("name", aid),
        agentRole=kw.pop("role", "orchestrator"),
        agentOwner=kw.pop("owner", "korenet"),
        actor="test",
        **kw,
    )


def test_register_and_get():
    _, _, reg = _mk()
    doc = reg.register(_agent())
    assert doc["status"] == "REGISTERED"
    assert reg.get("benjii-prime")["agentId"] == "benjii-prime"


def test_reregister_preserves_identity_and_permissions():
    _, _, reg = _mk()
    reg.register(_agent(executionPermissions=["read"], agentVersion="1.0"))
    out = reg.register(_agent(executionPermissions=["admin"], agentVersion="2.0"))
    assert out["agentVersion"] == "2.0"
    assert out["executionPermissions"] == ["read"]  # not silently widened


def test_activate_suspend_and_eligibility():
    _, _, reg = _mk()
    reg.register(_agent())
    reg.activate("benjii-prime", "ops")
    assert reg.get("benjii-prime")["status"] == "ACTIVE"
    assert any(a["agentId"] == "benjii-prime" for a in reg.eligible_for_learning())
    reg.suspend("benjii-prime", "ops", "maintenance")
    assert not reg.eligible_for_learning()


def test_capability_matching_never_zero_guesses():
    _, _, reg = _mk()
    reg.register(_agent("a1", capabilityTags=["settlement"], domains=["financial"]))
    reg.register(_agent("a2", capabilityTags=["frontend"]))
    for a in ("a1", "a2"):
        reg.activate(a, "ops")
    matches = reg.match_capabilities(["settlement"])
    assert [m["agentId"] for m in matches] == ["a1"]
    assert reg.match_capabilities(["nonexistent"]) == []


def test_participation_matrix():
    _, _, reg = _mk()
    reg.register(_agent("a1", learningMode="CENTRALIZED_EVALUATION"))
    reg.register(_agent("a2", learningMode="FEDERATED_KNOWLEDGE",
                        trainingEligibility="FULL"))
    reg.register(_agent("a3", trainingEligibility="NONE"))
    for a in ("a1", "a2"):
        reg.activate(a, "ops")
    m = reg.participation_matrix()
    assert m["totalRegistered"] == 3
    assert "a1" in m["byLearningMode"]["CENTRALIZED_EVALUATION"]
    assert "a2" in m["byLearningMode"]["FEDERATED_KNOWLEDGE"]
    assert "a3" in m["excluded"]


def test_invalid_enums_rejected():
    import pytest
    _, _, reg = _mk()
    with pytest.raises(registry.RegistryError):
        reg.register(_agent(learningMode="TELEPATHY"))
    with pytest.raises(registry.RegistryError):
        reg.register(_agent(trainingEligibility="OMEGA"))
    with pytest.raises(registry.RegistryError):
        reg.register(_agent(kind="deity"))
