from __future__ import annotations

import json
import os
from datetime import timedelta
from pathlib import Path

import pytest

os.environ.setdefault("SERVICE_BUS_NAMESPACE_FQDN", "example.servicebus.windows.net")
os.environ.setdefault("TEAMS_WEBHOOK_URL", "https://example.invalid/teams")

from app import _rbac_allows, create_app
from contracts import _load_source_panels, _manifest_candidates, _manifest_path
from operational_fanout import FanoutError
from workspace_store import WorkspaceStore


def _record_fanout(monkeypatch):
    incidents = []
    decisions = []
    monkeypatch.setattr("app.route_incident", lambda **kwargs: incidents.append(kwargs))
    monkeypatch.setattr(
        "app.publish_decision", lambda **kwargs: decisions.append(kwargs)
    )
    return incidents, decisions


def _writable_client(monkeypatch):
    incidents, decisions = _record_fanout(monkeypatch)
    store = WorkspaceStore(dsn="", require_persistence=False)
    client = create_app(
        register_security=False,
        workspace_store=store,
    ).test_client()
    return client, incidents, decisions


def test_root_renders_all_canonical_panels():
    client = create_app(register_security=False).test_client()
    response = client.get("/")

    assert response.status_code == 200
    for label in (
        b"Data sources",
        b"Markets",
        b"Signals",
        b"Trunks",
        b"Lights",
        b"Orders",
        b"Positions",
        b"Risk",
        b"Custody",
        b"Tokenization",
        b"Mint proposals",
        b"Settlement",
        b"Audit",
    ):
        assert label in response.data


def test_panel_contracts_cover_every_upstream_source():
    client = create_app(register_security=False).test_client()
    body = client.get("/api/panels").get_json()
    keys = [panel["key"] for panel in body["panels"]]

    assert len(keys) == 87
    assert len(keys) == len(set(keys))
    for key in (
        "signals", "trunks", "lights", "source-compliance", "source-watchlists", "source-treasury",
        "source-crm", "source-ncd", "source-korebank", "source-swift-dashboard",
        "source-kma", "source-uma", "source-uma-me", "source-vaults",
        "source-payments", "source-crypto", "source-koreone",
        "source-admin", "source-superadmin", "source-academy", "source-suite",
        "source-one", "source-cards", "source-cardpairing", "source-omniview",
        "source-settlements", "source-exchange", "source-trading", "source-dex",
        "source-elite-bank", "source-morrisonbank", "source-omega777",
    ):
        assert key in keys


def test_manifest_loader_fails_closed_when_explicit_file_is_missing(monkeypatch):
    monkeypatch.setenv("KCM_UPSTREAM_SOURCES_MANIFEST", "not-present.json")

    with pytest.raises(RuntimeError, match="KCM_UPSTREAM_SOURCES_MANIFEST_MISSING"):
        _load_source_panels()


def test_manifest_path_handles_shallow_container_layout(monkeypatch):
    monkeypatch.delenv("KCM_UPSTREAM_SOURCES_MANIFEST", raising=False)

    bundled_candidate = _manifest_candidates("/app/contracts.py")[0]
    assert bundled_candidate.name == "kcm-upstream-sources.v1.json"
    assert bundled_candidate.parent.name == "config"
    with pytest.raises(RuntimeError, match="KCM_UPSTREAM_SOURCES_MANIFEST_MISSING"):
        _manifest_path("/app/contracts.py")


@pytest.mark.parametrize("mutation", ["duplicate", "unsafe-url", "empty"])
def test_manifest_loader_rejects_invalid_catalogues(monkeypatch, tmp_path, mutation):
    source_path = (
        Path(__file__).resolve().parents[2]
        / "config"
        / "fleet"
        / "kcm-upstream-sources.v1.json"
    )
    manifest = json.loads(source_path.read_text(encoding="utf-8"))
    if mutation == "duplicate":
        manifest["sources"].append(dict(manifest["sources"][0]))
    elif mutation == "unsafe-url":
        manifest["sources"][0]["screenUrl"] = "javascript:alert(1)"
    else:
        manifest["sources"] = []
    candidate = tmp_path / "manifest.json"
    candidate.write_text(json.dumps(manifest), encoding="utf-8")
    monkeypatch.setenv("KCM_UPSTREAM_SOURCES_MANIFEST", str(candidate))

    with pytest.raises(RuntimeError):
        _load_source_panels()


def test_m365_session_uses_bounded_sliding_lifetime(monkeypatch):
    monkeypatch.setenv("AUTH_SESSION_LIFETIME_HOURS", "8")
    app = create_app(register_security=False)

    assert app.config["PERMANENT_SESSION_LIFETIME"] == timedelta(hours=8)
    assert app.config["SESSION_REFRESH_EACH_REQUEST"] is True


def test_invalid_m365_session_lifetime_falls_back_to_eight_hours(monkeypatch):
    monkeypatch.setenv("AUTH_SESSION_LIFETIME_HOURS", "not-a-number")
    app = create_app(register_security=False)

    assert app.config["PERMANENT_SESSION_LIFETIME"] == timedelta(hours=8)


def test_health_declares_no_financial_execution():
    client = create_app(register_security=False).test_client()
    health = client.get("/health")
    healthz = client.get("/healthz")
    body = healthz.get_json()

    assert health.status_code == 200
    assert healthz.status_code == 200
    assert health.get_json() == body
    assert body["financialExecution"] is False
    assert body["autonomousMint"] is False


def test_readiness_reports_whether_rbac_is_enforced(monkeypatch):
    monkeypatch.setattr("app.validate_fanout_config", lambda: None)
    monkeypatch.setattr("korenet_auth.register_auth", lambda *_args, **_kwargs: None)

    secured = create_app(register_security=True).test_client().get("/readyz").get_json()
    unsecured = create_app(register_security=False).test_client().get("/readyz").get_json()

    assert secured["rbac"]["enforced"] is True
    assert unsecured["rbac"]["enforced"] is False


def test_identity_separates_tier_one_from_koretradex():
    client = create_app(register_security=False).test_client()
    body = client.get("/identityz").get_json()

    assert body == {
        "product": "tier-one-trading",
        "label": "Tier One Trading Platform",
        "host": "trading.korenet.cloud",
        "koreTradeXHost": "koretradex.korenet.cloud",
        "financialExecution": False,
    }


def test_unknown_panel_is_rejected(monkeypatch):
    incidents, _ = _record_fanout(monkeypatch)
    client = create_app(register_security=False).test_client()
    response = client.get("/api/panels/not-real")

    assert response.status_code == 404
    assert response.get_json()["error"] == "UNKNOWN_PANEL"
    assert incidents[0]["category"] == "compliance"


def test_detailed_panel_reads_require_authenticated_tier_one_role(monkeypatch):
    incidents, _ = _record_fanout(monkeypatch)
    monkeypatch.setattr("app.validate_fanout_config", lambda: None)
    monkeypatch.setattr("korenet_auth.register_auth", lambda *_args, **_kwargs: None)
    client = create_app(register_security=True).test_client()

    assert client.get("/api/panels").status_code == 200
    response = client.get("/api/panels/markets")

    assert response.status_code == 403
    assert response.get_json()["error"] == "TIER_ONE_ROLE_REQUIRED"
    assert incidents[0]["event_type"] == "tier_one.rbac.rejected"


def test_empty_proposal_is_rejected_before_upstream_call(monkeypatch):
    incidents, _ = _record_fanout(monkeypatch)
    client = create_app(register_security=False).test_client()
    response = client.post("/api/proposals/asset-mint", json={})

    assert response.status_code == 400
    assert response.get_json()["error"] == "PAYLOAD_REQUIRED"
    assert incidents[0]["event_type"] == "tier_one.proposal.rejected"


def test_negative_proposal_amount_is_rejected_before_upstream_call(monkeypatch):
    _record_fanout(monkeypatch)
    client = create_app(register_security=False).test_client()
    response = client.post(
        "/api/proposals/asset-mint",
        json={"asset": "KUSD", "amount": "-1.00", "purpose": "test"},
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == "PROPOSAL_AMOUNT_INVALID"


def test_overprecision_proposal_amount_is_rejected_before_upstream_call(monkeypatch):
    _record_fanout(monkeypatch)
    client = create_app(register_security=False).test_client()
    response = client.post(
        "/api/proposals/asset-mint",
        json={"asset": "KUSD", "amount": "1.000000001", "purpose": "test"},
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == "PROPOSAL_AMOUNT_INVALID"


def test_incident_delivery_failure_fails_closed(monkeypatch):
    monkeypatch.setattr(
        "app.route_incident",
        lambda **_kwargs: (_ for _ in ()).throw(FanoutError("fanout down")),
    )
    client = create_app(register_security=False).test_client()

    response = client.post("/api/proposals/asset-mint", json={})

    assert response.status_code == 503
    assert response.get_json()["error"] == "INCIDENT_ROUTING_FAILED"


def test_workspace_crud_is_writable_audited_and_published(monkeypatch):
    client, incidents, decisions = _writable_client(monkeypatch)
    created_response = client.post(
        "/api/workspace/order-drafts",
        json={
            "title": "Buy KUSD",
            "data": {"side": "BUY", "quantity": "10"},
        },
        headers={"Idempotency-Key": "create-order-1"},
    )
    assert created_response.status_code == 201
    created = created_response.get_json()

    listed = client.get("/api/workspace/order-drafts").get_json()["items"]
    assert [item["record_id"] for item in listed] == [created["record_id"]]

    updated_response = client.patch(
        f"/api/workspace/order-drafts/{created['record_id']}",
        json={"expectedVersion": 1, "status": "VALIDATED"},
        headers={"Idempotency-Key": "update-order-1"},
    )
    assert updated_response.status_code == 200
    assert updated_response.get_json()["version"] == 2

    audit = client.get(
        f"/api/workspace/order-drafts/{created['record_id']}/audit"
    ).get_json()["events"]
    assert [event["eventType"] for event in audit] == [
        "tier_one.workspace.created",
        "tier_one.workspace.updated",
    ]

    deleted_response = client.delete(
        f"/api/workspace/order-drafts/{created['record_id']}",
        json={"expectedVersion": 2},
        headers={"Idempotency-Key": "delete-order-1"},
    )
    assert deleted_response.status_code == 200
    assert (
        client.get(f"/api/workspace/order-drafts/{created['record_id']}").status_code
        == 404
    )
    assert incidents[-1]["message"] == "WORKSPACE_RECORD_NOT_FOUND"
    assert [decision["event_type"] for decision in decisions] == [
        "tier_one.workspace.created",
        "tier_one.workspace.updated",
        "tier_one.workspace.deleted",
    ]


def test_workspace_write_requires_idempotency_key(monkeypatch):
    client, incidents, _ = _writable_client(monkeypatch)
    response = client.post(
        "/api/workspace/risk-scenarios",
        json={"title": "Stress test", "data": {}},
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == "IDEMPOTENCY_KEY_REQUIRED"
    assert incidents[0]["event_type"] == "tier_one.workspace.failed"


def test_workspace_stale_version_returns_conflict(monkeypatch):
    client, _, _ = _writable_client(monkeypatch)
    created = client.post(
        "/api/workspace/watchlists",
        json={"title": "Rates", "data": {}},
        headers={"Idempotency-Key": "create-watchlist-1"},
    ).get_json()

    response = client.patch(
        f"/api/workspace/watchlists/{created['record_id']}",
        json={"expectedVersion": 0, "title": "Stale"},
        headers={"Idempotency-Key": "update-watchlist-stale"},
    )

    assert response.status_code == 409
    assert response.get_json()["error"] == "WORKSPACE_VERSION_CONFLICT"


def test_workspace_rejects_executed_state(monkeypatch):
    client, incidents, _ = _writable_client(monkeypatch)
    response = client.post(
        "/api/workspace/settlement-work-items",
        json={"title": "Settle", "status": "SETTLED", "data": {}},
        headers={"Idempotency-Key": "settled-1"},
    )

    assert response.status_code == 400
    assert response.get_json()["error"] == "FINANCIAL_TERMINAL_STATE_FORBIDDEN"
    assert incidents[0]["category"] == "settlement"


def test_tier_one_rbac_allows_reads_but_limits_mutations_to_operator_roles():
    assert _rbac_allows({"roles": ["m365_user"]}, "GET") is True
    assert _rbac_allows({"roles": ["m365_user"]}, "POST") is False
    assert _rbac_allows({"roles": ["tier_one_operator"]}, "POST") is True
    assert _rbac_allows({"roles": ["superadmin"]}, "DELETE") is True
    assert _rbac_allows({"roles": ["unrelated"]}, "GET") is False
    assert _rbac_allows({"roles": "trader"}, "PATCH") is True
    assert _rbac_allows({"role": "risk_operator"}, "POST") is True


def test_workspace_orchestration_is_versioned_audited_and_rejects_execute(monkeypatch):
    client, incidents, decisions = _writable_client(monkeypatch)
    created = client.post(
        "/api/workspace/custody-work-items",
        json={"title": "Custody review", "data": {"asset": "KUSD"}},
        headers={"Idempotency-Key": "create-custody-1"},
    ).get_json()

    orchestrated = client.post(
        f"/api/orchestration/custody-work-items/{created['record_id']}/commands/activate",
        json={"expectedVersion": 1},
        headers={"Idempotency-Key": "activate-custody-1"},
    )

    assert orchestrated.status_code == 200
    assert orchestrated.get_json()["status"] == "ACTIVE"
    audit = client.get(
        f"/api/workspace/custody-work-items/{created['record_id']}/audit"
    ).get_json()["events"]
    assert audit[-1]["eventType"] == "tier_one.workspace.orchestrated"
    assert audit[-1]["context"]["command"] == "activate"
    assert decisions[-1]["event_type"] == "tier_one.workspace.orchestrated"

    rejected = client.post(
        f"/api/orchestration/custody-work-items/{created['record_id']}/commands/execute",
        json={"expectedVersion": 2},
        headers={"Idempotency-Key": "execute-custody-1"},
    )
    assert rejected.status_code == 400
    assert rejected.get_json()["error"] == "ORCHESTRATION_COMMAND_INVALID"
    assert incidents[-1]["event_type"] == "tier_one.workspace.failed"
