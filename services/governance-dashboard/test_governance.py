"""Full behavioural tests for the Governance layer."""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, os.path.dirname(__file__))

from flask import Flask  # noqa: E402

import governance as gov  # noqa: E402


@pytest.fixture()
def client(tmp_path: Path):
    store = gov._Store(tmp_path)
    app = Flask(__name__)
    gov.register_governance(app, store=store)
    app.config["TESTING"] = True
    return app.test_client()


def _post(client, path, payload):
    return client.post(path, data=json.dumps(payload), content_type="application/json")


def test_policy_engine_fail_closed(client):
    # no policies -> deny by default
    r = _post(
        client, "/api/gov/policies/evaluate", {"context": {"action": "read"}}
    ).get_json()
    assert r["decision"] == "deny"
    assert "fail-closed" in r["reason"]


def test_policy_allow_and_explicit_deny_wins(client):
    _post(
        client,
        "/api/gov/policies",
        {
            "name": "allow reads",
            "effect": "allow",
            "conditions": [{"key": "action", "op": "eq", "value": "read"}],
        },
    )
    r = _post(
        client, "/api/gov/policies/evaluate", {"context": {"action": "read"}}
    ).get_json()
    assert r["decision"] == "allow"
    # add a deny that also matches -> deny wins
    _post(
        client,
        "/api/gov/policies",
        {
            "name": "deny weekend",
            "effect": "deny",
            "conditions": [{"key": "action", "op": "eq", "value": "read"}],
        },
    )
    r2 = _post(
        client, "/api/gov/policies/evaluate", {"context": {"action": "read"}}
    ).get_json()
    assert r2["decision"] == "deny"


def test_dual_approval_distinct_approvers(client):
    a = _post(
        client,
        "/api/gov/approvals",
        {"subject": "prod rollout", "required_approvals": 2},
    ).get_json()["approval"]
    assert a["dual_approval"] is True
    r1 = _post(
        client,
        f"/api/gov/approvals/{a['id']}/decision",
        {"approver": "alice", "decision": "approve"},
    )
    assert r1.get_json()["approval"]["status"] == "pending"
    # same approver again is rejected
    dup = _post(
        client,
        f"/api/gov/approvals/{a['id']}/decision",
        {"approver": "alice", "decision": "approve"},
    )
    assert dup.status_code == 409
    r2 = _post(
        client,
        f"/api/gov/approvals/{a['id']}/decision",
        {"approver": "bob", "decision": "approve"},
    )
    assert r2.get_json()["approval"]["status"] == "approved"


def test_approval_reject_short_circuits(client):
    a = _post(
        client, "/api/gov/approvals", {"subject": "x", "required_approvals": 2}
    ).get_json()["approval"]
    r = _post(
        client,
        f"/api/gov/approvals/{a['id']}/decision",
        {"approver": "carol", "decision": "reject"},
    )
    assert r.get_json()["approval"]["status"] == "rejected"


def test_sovereign_voting_quorum(client):
    p = _post(client, "/api/gov/proposals", {"title": "adopt", "quorum": 2}).get_json()[
        "proposal"
    ]
    _post(
        client,
        f"/api/gov/proposals/{p['id']}/vote",
        {"voter": "v1", "choice": "yes", "weight": 3},
    )
    tally = _post(
        client,
        f"/api/gov/proposals/{p['id']}/vote",
        {"voter": "v2", "choice": "no", "weight": 1},
    ).get_json()["tally"]
    assert tally["quorum_met"] is True
    assert tally["winner"] == "yes"  # weighted 3 vs 1


def test_change_governance_fail_closed_gate(client):
    ch = _post(
        client, "/api/gov/changes", {"title": "db migration", "required_approvals": 1}
    ).get_json()
    change_id = ch["change"]["id"]
    approval_id = ch["approval"]["id"]
    # cannot approve change while approval pending
    blocked = _post(
        client, f"/api/gov/changes/{change_id}/status", {"status": "approved"}
    )
    assert blocked.status_code == 409
    # approve the linked approval, then the change can advance
    _post(
        client,
        f"/api/gov/approvals/{approval_id}/decision",
        {"approver": "eve", "decision": "approve"},
    )
    ok = _post(client, f"/api/gov/changes/{change_id}/status", {"status": "approved"})
    assert ok.status_code == 200


def test_risk_scoring(client):
    r = _post(
        client, "/api/gov/risks", {"title": "outage", "likelihood": 5, "impact": 5}
    ).get_json()["risk"]
    assert r["score"] == 25
    assert r["rating"] == "critical"


def test_compliance_tracking(client):
    _post(
        client,
        "/api/gov/controls",
        {"framework": "PCI-DSS", "control_id": "1.1", "status": "compliant"},
    )
    _post(
        client,
        "/api/gov/controls",
        {"framework": "PCI-DSS", "control_id": "1.2", "status": "gap"},
    )
    comp = client.get("/api/gov/compliance").get_json()
    assert comp["frameworks"]["PCI-DSS"]["compliance_pct"] == 50.0


def test_audit_hash_chain(client):
    _post(client, "/api/gov/risks", {"title": "r1", "likelihood": 2, "impact": 2})
    _post(client, "/api/gov/risks", {"title": "r2", "likelihood": 1, "impact": 1})
    audit = client.get("/api/gov/audit").get_json()
    assert audit["chain_intact"] is True
    assert audit["count"] >= 2


def test_regulatory_state_machine(client):
    sub = _post(
        client,
        "/api/gov/regulatory",
        {"regulator": "SARB", "submission_type": "quarterly"},
    ).get_json()["submission"]
    sid = sub["id"]
    assert sub["state"] == "draft"
    assert (
        _post(
            client, f"/api/gov/regulatory/{sid}/transition", {"to": "submitted"}
        ).status_code
        == 200
    )
    # illegal jump submitted->accepted
    assert (
        _post(
            client, f"/api/gov/regulatory/{sid}/transition", {"to": "accepted"}
        ).status_code
        == 409
    )


def test_attestations(client):
    a = _post(
        client,
        "/api/gov/attestations",
        {"control_id": "PCI-DSS:1.1", "attester": "ciso", "period": "2026Q3"},
    )
    assert a.status_code == 201
    lst = client.get("/api/gov/attestations?control_id=PCI-DSS:1.1").get_json()
    assert lst["count"] == 1


def test_governance_center(client):
    _post(client, "/api/gov/approvals", {"subject": "s", "required_approvals": 2})
    _post(client, "/api/gov/risks", {"title": "big", "likelihood": 5, "impact": 4})
    center = client.get("/api/gov/center").get_json()
    assert center["pending_approvals"] == 1
    assert center["high_or_critical_risks"] == 1
    assert center["audit"]["chain_intact"] is True
