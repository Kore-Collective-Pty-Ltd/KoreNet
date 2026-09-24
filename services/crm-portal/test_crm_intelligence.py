"""Full behavioural tests for the CRM Modernisation intelligence layer."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, os.path.dirname(__file__))

import crm_intelligence as ci  # noqa: E402
from flask import Flask  # noqa: E402


@pytest.fixture()
def client(tmp_path: Path):
    store = ci._Store(tmp_path)
    app = Flask(__name__)
    ci.register_crm_intelligence(app, store=store)
    app.config["TESTING"] = True
    return app.test_client()


def _post(client, path, payload):
    return client.post(path, data=json.dumps(payload), content_type="application/json")


def _seed(client):
    cust = _post(
        client, "/api/crm/customers", {"name": "Sovereign Bank of Kore"}
    ).get_json()["customer"]
    acc = _post(
        client,
        "/api/crm/accounts",
        {"name": "SBK Treasury", "customer_id": cust["id"], "tier": "strategic"},
    ).get_json()["account"]
    con = _post(
        client,
        "/api/crm/contacts",
        {
            "name": "Ada Kore",
            "account_id": acc["id"],
            "title": "CTO",
            "is_primary": True,
            "email": "ada@sbk.example",
        },
    ).get_json()["contact"]
    opp = _post(
        client,
        "/api/crm/opportunities",
        {
            "name": "Platform rollout",
            "account_id": acc["id"],
            "amount": "1500000.00",
            "currency": "USD",
            "stage": "proposal",
            "champion_identified": True,
            "primary_contact_id": con["id"],
            "expected_close": "2026-09-15",
        },
    ).get_json()["opportunity"]
    return cust, acc, con, opp


def test_customer_360(client):
    cust, acc, con, opp = _seed(client)
    resp = client.get(f"/api/crm/customers/{cust['id']}/360")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["summary"]["account_count"] == 1
    assert data["summary"]["contact_count"] == 1
    assert data["summary"]["open_opportunities"] == 1
    assert data["summary"]["pipeline_value"] == "1500000.00"


def test_relationship_graph_and_neighbours(client):
    cust, acc, con, opp = _seed(client)
    graph = client.get("/api/crm/graph").get_json()
    assert graph["node_count"] >= 4
    assert any(e["relationship"] == "owns" for e in graph["edges"])
    neigh = client.get(f"/api/crm/graph/{acc['id']}?depth=2").get_json()
    ids = {n["id"] for n in neigh["neighbours"]}
    assert cust["id"] in ids and opp["id"] in ids


def test_account_intelligence(client):
    _, acc, _, _ = _seed(client)
    intel = client.get(f"/api/crm/accounts/{acc['id']}/intelligence").get_json()[
        "intelligence"
    ]
    assert 0 <= intel["health_score"] <= 100
    assert intel["open_opportunities"] == 1
    assert intel["pipeline_value"] == "1500000.00"


def test_opportunity_prediction_expected_value(client):
    _, _, _, opp = _seed(client)
    pred = client.get(f"/api/crm/opportunities/{opp['id']}/prediction").get_json()[
        "prediction"
    ]
    assert 0.0 < float(pred["win_probability"]) <= 1.0
    # expected value = amount * probability, computed with Decimal
    assert float(pred["expected_value"]) == pytest.approx(
        1500000.0 * float(pred["win_probability"]), rel=0, abs=0.01
    )


def test_lead_scoring_deterministic(client):
    lead = {
        "name": "Jax",
        "company": "MegaBank",
        "seniority": "c_level",
        "company_employees": 8000,
        "industry": "banking",
        "has_budget": True,
        "timeline_days": 45,
        "engagement": {"demo_requests": 2, "site_visits": 5},
    }
    r1 = _post(client, "/api/crm/leads", lead).get_json()["lead"]["scoring"]
    r2 = ci.score_lead(lead)
    assert r1["score"] == r2["score"]
    assert r1["grade"] == "A"
    assert r1["qualified"] is True


def test_proposal_generation(client):
    _, _, _, opp = _seed(client)
    prop = client.post(f"/api/crm/opportunities/{opp['id']}/proposal").get_json()[
        "proposal"
    ]
    assert prop["total"] == "1500000.00"
    assert prop["prepared_for"]["email"] == "ada@sbk.example"
    assert len(prop["sections"]) == 5


def test_contract_lifecycle_state_machine(client):
    _, acc, _, opp = _seed(client)
    ctr = _post(
        client,
        "/api/crm/contracts",
        {"title": "MSA", "account_id": acc["id"], "opportunity_id": opp["id"]},
    ).get_json()["contract"]
    assert ctr["state"] == "draft"
    # legal path
    ok = _post(
        client, f"/api/crm/contracts/{ctr['id']}/transition", {"to": "in_review"}
    )
    assert ok.status_code == 200
    # illegal jump draft->active is blocked
    bad = _post(client, f"/api/crm/contracts/{ctr['id']}/transition", {"to": "active"})
    assert bad.status_code == 409


def test_revenue_forecast(client):
    _seed(client)
    fc = client.get("/api/crm/forecast/revenue?horizon_months=12").get_json()
    assert float(fc["best_case"]) == 1500000.00
    assert float(fc["weighted_pipeline"]) > 0
    assert "2026-09" in fc["by_month"]


def test_communication_timeline(client):
    cust, acc, _, _ = _seed(client)
    _post(
        client,
        "/api/crm/communications",
        {
            "channel": "email",
            "account_id": acc["id"],
            "subject": "Kickoff",
            "direction": "outbound",
        },
    )
    tl = client.get(f"/api/crm/customers/{cust['id']}/timeline").get_json()["timeline"]
    assert any(ev["type"] == "communication" for ev in tl)
    assert any(ev["type"] == "opportunity" for ev in tl)
