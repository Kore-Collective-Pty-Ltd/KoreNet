from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest
from flask import Flask

SHARED = Path(__file__).resolve().parents[1] / "services" / "shared"
if str(SHARED) not in sys.path:
    sys.path.insert(0, str(SHARED))

from ecosystem_control_center import (  # noqa: E402
    PORTALS,
    build_autoheal_proposal,
    build_gaps,
    build_overview,
    load_product_fabric,
    probe_portals,
    register_flask_control_center,
    render_control_center_html,
)


@pytest.mark.parametrize("mode", ["OMEGAFINAL", "OMEGA_FULL"])
def test_product_fabric_exposes_canonical_mode_without_delivery_claims(
    monkeypatch, tmp_path, mode
):
    document = {
        "schema": "korenet.omegafinal-product-fabric/v1",
        "mode": mode,
        "products": [{"key": "ncd"}],
        "executionMode": "human-rbac-and-bpm",
        "governance": {"autonomousPayment": False},
    }
    path = tmp_path / "fabric.json"
    path.write_text(json.dumps(document), encoding="utf-8")
    monkeypatch.setenv("KORENET_OMEGAFINAL_PRODUCT_FABRIC_PATH", str(path))
    result = load_product_fabric()
    assert result["operatingMode"] == "OMEGA_FULL"
    assert result["modeEvidenceScope"] == "CONFIGURATION_ONLY"
    assert result["mode"] == mode
    assert result["governance"] == document["governance"]
    assert result["executionMode"] == document["executionMode"]
    assert json.loads(path.read_text(encoding="utf-8")) == document


@pytest.mark.parametrize("mode", [None, "omega_full", "", "unknown", 1, {}, []])
def test_product_fabric_runtime_rejects_unsupported_mode(monkeypatch, tmp_path, mode):
    path = tmp_path / "fabric.json"
    path.write_text(
        json.dumps(
            {
                "schema": "korenet.omegafinal-product-fabric/v1",
                "mode": mode,
                "products": [{"key": "ncd"}],
            }
        ),
        encoding="utf-8",
    )
    monkeypatch.setenv("KORENET_OMEGAFINAL_PRODUCT_FABRIC_PATH", str(path))
    with pytest.raises(RuntimeError, match="unsupported product-fabric mode"):
        load_product_fabric()


def test_portal_contract_uses_canonical_hosts():
    assert PORTALS == {
        "kcm1": {
            "label": "KCM1 / CRM",
            "service": "crm-portal",
            "url": "https://kcm1.korenet.cloud",
        },
        "kcm2": {
            "label": "KCM2 / Card Management",
            "service": "cardportal",
            "url": "https://kcm2.korenet.cloud",
        },
        "ncd": {
            "label": "NCD Portal",
            "service": "ncd-portal",
            "url": "https://ncd.korenet.cloud",
        },
        "trading": {
            "label": "Tier One Trading Platform",
            "service": "trading-platform",
            "url": "https://trading.korenet.cloud",
        },
        "koretradex": {
            "label": "KoreTradeX Trade Finance",
            "service": "koretradex-platform",
            "url": "https://koretradex.korenet.cloud",
        },
    }


def test_overview_reports_missing_routes_and_unprobed_peers():
    overview = build_overview(
        "trading",
        local_routes=("/healthz", "/readyz"),
        correlation_id="cid-1",
        causation_id="cause-1",
    )
    capabilities = {item["name"]: item for item in overview["localCapabilities"]}
    peers = {item["key"]: item for item in overview["portals"]}

    assert capabilities["health"]["status"] == "AVAILABLE"
    assert capabilities["controlCenter"]["status"] == "MISSING"
    assert peers["trading"]["status"] == "AVAILABLE"
    assert peers["kcm1"]["status"] == "UNKNOWN"
    assert overview["governance"]["financialExecution"] == "PROHIBITED"

    gaps = build_gaps(overview)
    assert gaps["count"] == len(gaps["gaps"]) + len(gaps["peerGaps"])
    assert {item["name"] for item in gaps["gaps"]} >= {
        "controlCenter",
        "overview",
        "gaps",
        "productFabric",
        "autohealProposal",
    }


def test_ncd_discovers_readiness_and_mapping_without_claiming_provider_verification():
    overview = build_overview("ncd", local_routes=("/ready", "/api/instruments/<ncd_id>/evidence-mapping"))
    capabilities = {item["name"]: item for item in overview["localCapabilities"]}
    assert capabilities["readiness"]["status"] == "AVAILABLE"
    assert capabilities["evidenceMappingAssessment"]["evidence"] == ["/api/instruments/<ncd_id>/evidence-mapping"]
    missing = build_overview("ncd", local_routes=())
    assert next(item for item in missing["localCapabilities"] if item["name"] == "evidenceMappingAssessment")["status"] == "MISSING"
    other = build_overview("trading", local_routes=("/ready",))
    assert "evidenceMappingAssessment" not in {item["name"] for item in other["localCapabilities"]}
    assert next(item for item in other["localCapabilities"] if item["name"] == "readiness")["status"] == "MISSING"


def test_autoheal_proposal_is_deterministic_and_never_executes():
    signals = [{"component": "ncd", "status": "degraded", "detail": "HTTP 503"}]
    first = build_autoheal_proposal("kcm1", signals, correlation_id="cid-2")
    second = build_autoheal_proposal("kcm1", signals, correlation_id="cid-2")

    assert first["proposalId"] == second["proposalId"]
    assert first["signalDigest"] == second["signalDigest"]
    assert first["executionMode"] == "propose-only"
    assert first["executed"] is False
    assert first["status"] == "BLOCKED_RUNBOOK_NOT_REGISTERED"
    assert first["runbookRegistered"] is False
    assert first["pnrPreflightRequired"] is True
    assert first["confirmationPhrase"].startswith("CONFIRM RUNBOOK EXECUTION:")


def test_probe_failure_is_returned_as_degraded_evidence(monkeypatch):
    def fail(*_args, **_kwargs):
        raise OSError("network unavailable")

    monkeypatch.setattr("ecosystem_control_center.urllib.request.urlopen", fail)
    result = probe_portals("kcm2", timeout_seconds=0.1)

    assert set(result) == {"kcm1", "ncd", "trading", "koretradex"}
    assert all(item["reachable"] is False for item in result.values())
    assert all("network unavailable" in item["error"] for item in result.values())


def test_probe_falls_back_to_healthz_when_health_route_is_missing(monkeypatch):
    import urllib.error

    class _FakeResponse:
        status = 200

        def __enter__(self):
            return self

        def __exit__(self, *_exc):
            return False

    def fake_urlopen(request, timeout=None, context=None):
        if request.full_url.endswith("/health"):
            raise urllib.error.HTTPError(request.full_url, 404, "Not Found", {}, None)
        return _FakeResponse()

    monkeypatch.setattr("ecosystem_control_center.urllib.request.urlopen", fake_urlopen)
    result = probe_portals("kcm2", timeout_seconds=0.1)

    assert set(result) == {"kcm1", "ncd", "trading", "koretradex"}
    assert all(item["reachable"] is True for item in result.values())
    assert all(item["url"].endswith("/healthz") for item in result.values())


def test_probe_rejects_unbounded_timeout():
    with pytest.raises(ValueError, match="at most 5"):
        probe_portals("ncd", timeout_seconds=6)


def test_flask_adapter_registers_one_authorized_contract(monkeypatch):
    catalogue = {
        "schema": "korenet.omegafinal-product-fabric/v1",
        "products": [{"id": "ncd-test"}],
        "integrationCatalog": {
            "regulators": [{"id": "regulator-test"}],
            "paymentInfrastructure": [],
            "providersAndDomains": [{"id": "provider-test"}],
        },
    }
    monkeypatch.setattr("ecosystem_control_center.load_product_fabric", lambda: catalogue)
    app = Flask(__name__)
    decorated = []

    def authorize(function):
        decorated.append(function.__name__)
        return function

    register_flask_control_center(app, "ncd", authorize)
    client = app.test_client()

    assert len(decorated) == 5
    assert client.get("/control-center").status_code == 200
    overview = client.get("/api/ecosystem-control/overview").get_json()
    assert overview["portal"]["key"] == "ncd"
    capabilities = {item["name"]: item for item in overview["localCapabilities"]}
    assert capabilities["health"]["status"] == "MISSING"
    assert capabilities["readiness"]["status"] == "MISSING"
    assert all(
        capabilities[name]["status"] == "AVAILABLE"
        for name in (
            "controlCenter",
            "overview",
            "gaps",
            "productFabric",
            "autohealProposal",
        )
    )
    product_fabric = client.get("/api/ecosystem-control/product-fabric").get_json()
    assert product_fabric["schema"] == "korenet.omegafinal-product-fabric/v1"
    assert product_fabric["products"] == catalogue["products"]
    assert product_fabric["integrationCatalog"] == catalogue["integrationCatalog"]
    assert (
        client.post("/api/ecosystem-control/autoheal/proposals", json={}).status_code
        == 400
    )


@pytest.mark.parametrize("payload", [
    None, [], [1], "private-input", 1, True,
    {}, {"signals": None}, {"signals": []}, {"signals": {}},
    {"signals": [None]}, {"signals": ["private-input"]},
    {"signals": [1]}, {"signals": [True]}, {"signals": [[]]},
    {"signals": [{"component": "ncd"}, None]},
])
@pytest.mark.parametrize("correlation_id", [None, "invalid-proposal-correlation"])
def test_proposal_rejects_invalid_shapes_with_correlation(monkeypatch, payload, correlation_id):
    import json
    import uuid

    def unexpected_build(*args, **kwargs):
        pytest.fail("Invalid input must not reach proposal construction")

    monkeypatch.setattr("ecosystem_control_center.build_autoheal_proposal", unexpected_build)
    app = Flask(__name__)
    app.testing = True
    register_flask_control_center(app, "ncd", lambda function: function)
    headers = {"X-Causation-Id": "invalid-proposal-cause"}
    if correlation_id:
        headers["X-Correlation-Id"] = correlation_id
    response = app.test_client().post(
        "/api/ecosystem-control/autoheal/proposals",
        data=json.dumps(payload), content_type="application/json", headers=headers,
    )
    body = response.get_json()
    assert response.status_code == 400
    assert body["error"]
    assert body["correlationId"] == response.headers["X-Correlation-Id"]
    assert body["causationId"] == "invalid-proposal-cause"
    if correlation_id:
        assert body["correlationId"] == correlation_id
    else:
        assert str(uuid.UUID(body["correlationId"])) == body["correlationId"]
    assert "private-input" not in response.get_data(as_text=True)


@pytest.mark.parametrize("data,content_type", [
    ("{", "application/json"), ("", "application/json"),
    ('{"signals": [{}]}', "text/plain"),
])
def test_proposal_rejects_invalid_json_with_correlation(data, content_type):
    app = Flask(__name__)
    app.testing = True
    register_flask_control_center(app, "ncd", lambda function: function)
    response = app.test_client().post(
        "/api/ecosystem-control/autoheal/proposals", data=data,
        content_type=content_type, headers={"X-Correlation-Id": "invalid-json"},
    )
    assert response.status_code == 400
    assert response.get_json()["correlationId"] == "invalid-json"
    assert response.headers["X-Correlation-Id"] == "invalid-json"


def test_proposal_accepts_signal_mappings_without_execution():
    app = Flask(__name__)
    app.testing = True
    register_flask_control_center(app, "ncd", lambda function: function)
    response = app.test_client().post(
        "/api/ecosystem-control/autoheal/proposals",
        json={"signals": [{"component": "ncd", "status": "degraded"}, {}]},
        headers={"X-Correlation-Id": "valid-proposal", "X-Causation-Id": "valid-cause"},
    )
    assert response.status_code == 200
    body = response.get_json()
    assert body["correlationId"] == "valid-proposal"
    assert body["causationId"] == "valid-cause"
    assert body["signals"][0]["status"] == "DEGRADED"
    assert len(body["signals"]) == 2
    assert body["executed"] is False
    assert body["executionMode"] == "propose-only"


def test_control_center_page_targets_only_shared_contract_routes():
    page = render_control_center_html("kcm1")
    assert "KCM1 / CRM Control Center" in page
    assert "/api/ecosystem-control" in page
    assert "runbooks_execute" not in page
    assert "kubectl" not in page
