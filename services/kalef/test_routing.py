"""K-ALEF model routing + experiment tests (§9, §13)."""

import pytest

import models
import routing as rt
import store as storemod
from events import EventPublisher


def _mk():
    s = storemod.MemoryStore()
    p = EventPublisher(service="kalef-test", version="0.0.0")
    return s, p, rt.ModelRegistry(s, p), rt.ModelRouter(s), rt.ExperimentManager(s, p)


def _model(mid, actor="test", **kw):
    return models.ModelRegisterRequest(
        modelId=mid, provider=kw.pop("provider", "foundry"),
        version=kw.pop("version", "1.0"), actor=actor, **kw,
    )


def test_restricted_data_never_routes_to_low_clearance_model():
    s, _, reg_, router, _ = _mk()
    m1 = reg_.register(_model("gpt-kore", maxDataClassification="INTERNAL"))
    m2 = reg_.register(_model("sovereign-llm", maxDataClassification="SOVEREIGN"))
    for m in (m1, m2):
        reg_.set_status(m["id"], "ELIGIBLE", "test")
    out = router.route(models.RouteRequest(dataClassification="RESTRICTED_FINANCIAL"))
    assert out["selected"]["modelId"] == "sovereign-llm"
    reasons = {e["modelId"]: e["reasons"] for e in out["excluded"]}
    assert "data_classification_exceeds_model_clearance" in reasons["gpt-kore"]


def test_capability_and_latency_constraints():
    s, _, reg_, router, _ = _mk()
    a = reg_.register(_model("m-a", capabilities=["vision"], latencyClass="LOW"))
    b = reg_.register(_model("m-b", capabilities=["vision"], latencyClass="HIGH"))
    for m in (a, b):
        reg_.set_status(m["id"], "ELIGIBLE", "test")
    out = router.route(models.RouteRequest(
        requiredCapabilities=["vision"], maxLatencyClass="MEDIUM"))
    assert out["selected"]["modelId"] == "m-a"


def test_unavailable_provider_excluded():
    s, _, reg_, router, _ = _mk()
    m = reg_.register(_model("m-x"))
    reg_.set_status(m["id"], "ELIGIBLE", "test")
    s.update("model", m["id"], {"providerAvailable": False}, "test")
    out = router.route(models.RouteRequest())
    assert out["selected"] is None
    assert out["excluded"][0]["reasons"] == ["provider_unavailable"]


def test_experiment_rejects_financial_actions():
    _, _, _, _, exp = _mk()
    with pytest.raises(rt.RoutingError):
        exp.create(models.ExperimentCreateRequest(
            name="x", championRef="m@1", challengerRef="m@2",
            financialActionsAllowed=True, actor="test"))


def test_experiment_promotion_requires_approval():
    _, _, _, _, exp = _mk()
    e = exp.create(models.ExperimentCreateRequest(
        name="x", championRef="m@1", challengerRef="m@2", actor="test"))
    for st in ("BASELINE_EVALUATION", "CANDIDATE_EVALUATION", "SHADOW", "CANARY"):
        e = exp.transition(e["id"], st, "test")
    with pytest.raises(rt.RoutingError):
        exp.transition(e["id"], "PROMOTED", "test")
    e = exp.transition(e["id"], "PROMOTED", "test", approval_ref="apr-1")
    assert e["status"] == "PROMOTED"


def test_metrics_comparisons():
    _, _, _, _, exp = _mk()
    e = exp.create(models.ExperimentCreateRequest(
        name="x", championRef="m@1", challengerRef="m@2", actor="test"))
    exp.record_metrics(e["id"], "baseline", {"latency": 200, "quality": 0.8}, "t")
    e = exp.record_metrics(e["id"], "candidate", {"latency": 150, "quality": 0.85}, "t")
    assert e["comparisons"]["latencyDelta"] == -50
    assert e["comparisons"]["qualityDelta"] == 0.05
