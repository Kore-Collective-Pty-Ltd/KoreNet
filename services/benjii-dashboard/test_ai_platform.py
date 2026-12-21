"""Full behavioural tests for the AI & Agent Platform layer."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, os.path.dirname(__file__))

import ai_platform as ai  # noqa: E402
from flask import Flask  # noqa: E402


@pytest.fixture()
def client(tmp_path: Path):
    store = ai._Store(tmp_path)
    app = Flask(__name__)
    ai.register_ai_platform(app, store=store)
    app.config["TESTING"] = True
    return app.test_client()


def _post(client, path, payload):
    return client.post(path, data=json.dumps(payload), content_type="application/json")


def test_universal_assistant_intent(client):
    r = _post(
        client,
        "/api/ai/assistant",
        {"message": "please route this cross-border payment corridor"},
    ).get_json()
    assert r["intent"] == "payment"
    assert "admiral-togo" in r["suggested_agents"]
    assert _post(client, "/api/ai/assistant", {"message": ""}).status_code == 400


def test_memory_engine(client):
    _post(
        client,
        "/api/ai/memory",
        {
            "text": "corridor ZAR->USD via Investec settled T0",
            "tags": ["corridor", "zar"],
        },
    )
    _post(
        client,
        "/api/ai/memory",
        {"text": "vault rotation schedule updated", "tags": ["vault"]},
    )
    r = client.get("/api/ai/memory/search?q=corridor").get_json()
    assert r["count"] >= 1
    assert "corridor" in r["results"][0]["text"]


def test_agent_learning(client):
    for _ in range(3):
        _post(
            client,
            "/api/ai/feedback",
            {"agent": "admiral-togo", "outcome": "success", "reward": 1.0},
        )
    _post(
        client,
        "/api/ai/feedback",
        {"agent": "admiral-togo", "outcome": "fail", "reward": 0.0},
    )
    perf = client.get("/api/ai/agents/admiral-togo/performance").get_json()[
        "performance"
    ]
    assert perf["tasks"] == 4
    assert perf["success_rate"] == 0.75
    assert 0 <= perf["learned_score"] <= 100


def test_multi_agent_collaboration(client):
    r = _post(
        client,
        "/api/ai/collaborate",
        {
            "objective": "close the quarter",
            "required_capabilities": ["settlement", "audit"],
        },
    ).get_json()
    assert r["subtask_count"] == 2
    caps = {s["capability"] for s in r["subtasks"]}
    assert caps == {"settlement", "audit"}
    assert all(s["assigned_agent"] for s in r["subtasks"])


def test_mission_planning(client):
    r = _post(
        client, "/api/ai/plan", {"objective": "handle a security incident"}
    ).get_json()
    assert r["step_count"] >= 3
    assert r["steps"][0]["order"] == 1
    # explicit steps preserved + ordered
    r2 = _post(
        client,
        "/api/ai/plan",
        {"objective": "deploy", "steps": ["build", "test", "ship"]},
    ).get_json()
    assert [s["step"] for s in r2["steps"]] == ["build", "test", "ship"]


def test_recommendation_engine(client):
    r = _post(
        client, "/api/ai/recommend", {"context": "we have a compliance sanctions issue"}
    ).get_json()
    assert r["context_intent"] == "compliance"
    assert len(r["recommendations"]) == 3


def test_decision_support_mcda(client):
    r = _post(
        client,
        "/api/ai/decide",
        {
            "options": [
                {"name": "route-A", "scores": {"cost": 8, "speed": 4}},
                {"name": "route-B", "scores": {"cost": 3, "speed": 9}},
            ],
            "criteria": {"cost": 1, "speed": 3},
        },
    ).get_json()
    # route-B: (1*3 + 3*9)/4 = 7.5 ; route-A: (1*8 + 3*4)/4 = 5.0
    assert r["recommended"] == "route-B"
    assert r["ranking"][0]["option"] == "route-B"


def test_risk_engine(client):
    r = _post(
        client,
        "/api/ai/risk",
        {
            "factors": {"exposure": 90, "volatility": 80},
            "weights": {"exposure": 2, "volatility": 1},
        },
    ).get_json()
    assert r["band"] in {"high", "critical"}
    assert 0 <= r["risk_score"] <= 100


def test_anomaly_detection(client):
    r = _post(
        client, "/api/ai/anomaly", {"series": [10, 11, 9, 10, 10, 11], "value": 40}
    ).get_json()
    assert r["anomaly"] is True
    r2 = _post(
        client, "/api/ai/anomaly", {"series": [10, 11, 9], "value": 10}
    ).get_json()
    assert r2["anomaly"] is False


def test_fraud_detection(client):
    clean = _post(
        client, "/api/ai/fraud", {"transaction": {"amount": 100, "hour": 12}}
    ).get_json()
    assert clean["decision"] == "allow"
    risky = _post(
        client,
        "/api/ai/fraud",
        {
            "transaction": {
                "amount": 250000,
                "country": "KP",
                "hour": 3,
                "velocity_24h": 12,
            }
        },
    ).get_json()
    assert risky["decision"] == "block"
    assert "sanctioned_geo" in risky["flags"]
