"""Apex Elite console smoke tests.

These tests exercise the real Flask control-plane registration rather than the
HTML text alone. Service-key access is explicit; browser endpoints remain
unauthenticated by default and must fail closed.
"""

import os
import sys

import pytest

os.environ.setdefault("AUTH_SESSION_SECRET", "apex-console-test-secret")
os.environ.setdefault("KORENET_SERVICE_SECRET", "apex-console-service-key")

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# Patch outbound probe transport before the app constructs the control plane.
# This keeps unit tests isolated while preserving the control plane's honest
# unavailable/unverified dependency states.
import apex_elite_control_plane as control_plane_module  # noqa: E402

control_plane_module._http_get = lambda *args, **kwargs: None
control_plane_module._http_get_detailed = lambda *args, **kwargs: (None, None, "probe-disabled")

import app as apex  # noqa: E402


@pytest.fixture(autouse=True)
def _isolated_control_plane_probes(monkeypatch):
    # Unit tests must not perform real outbound service/bank probes. The UI and
    # API wiring remain under test; dependency reachability is represented by
    # the control plane's explicit unavailable/unverified states.
    module = sys.modules.get("apex_elite_control_plane")
    if module is not None:
        monkeypatch.setattr(module, "_http_get", lambda *args, **kwargs: None)
        monkeypatch.setattr(
            module,
            "_http_get_detailed",
            lambda *args, **kwargs: (None, None, "probe-disabled"),
        )


SERVICE_HEADERS = {"X-KoreNet-Service-Key": "apex-console-service-key"}
WRITE_HEADERS = {
    "X-KoreNet-Service-Key": "apex-console-service-key",
    "X-Kore-Service-Key": "apex-console-service-key",
}


def _client():
    return apex.app.test_client()


def test_health_and_ready_are_operational():
    client = _client()
    health = client.get("/health")
    assert health.status_code == 200
    assert health.get_json()["serviceName"] == "apex-elite-console"

    ready = client.get("/ready")
    assert ready.status_code == 200
    body = ready.get_json()
    assert body["status"] == "ready"
    assert body["scope"] == "process_control_plane_only"
    assert body["controlPlanes"] >= 30


def test_api_fails_closed_without_credentials():
    client = _client()
    response = client.get("/api/apex-elite/master-dashboard")
    assert response.status_code == 401
    assert response.get_json()["error"] == "unauthorized"


def test_master_dashboard_channels_and_catalogues_are_live_control_plane_data():
    client = _client()

    dashboard = client.get("/api/apex-elite/master-dashboard", headers=SERVICE_HEADERS)
    assert dashboard.status_code == 200
    body = dashboard.get_json()
    assert len(body["control_planes"]) >= 30
    assert len(body["channels"]) == 6
    assert body["control_plane"] == "apex-elite-master-control-plane"

    channels = client.get("/api/apex-elite/channels", headers=SERVICE_HEADERS)
    assert channels.status_code == 200
    channel_body = channels.get_json()
    assert channel_body["total"] == 6
    assert set(channel_body["channels"]) == {
        "teams_graph_2way",
        "signalr",
        "eventbus",
        "event_grid",
        "event_hub",
        "fabric",
    }

    payments = client.get("/api/apex-elite/payments", headers=SERVICE_HEADERS)
    assert payments.status_code == 200
    assert len(payments.get_json()["payment_types"]) == 13

    accounts = client.get("/api/apex-elite/accounts", headers=SERVICE_HEADERS)
    assert accounts.status_code == 200
    assert "NOSTRO" in accounts.get_json()["account_types"]

    operators = client.get("/api/apex-elite/operators", headers=SERVICE_HEADERS)
    assert operators.status_code == 200
    assert operators.get_json()["total_operators"] >= 1

    valid_uetr = client.get(
        "/api/apex-elite/tracking/uetr/00000000-0000-0000-0000-000000000000",
        headers=SERVICE_HEADERS,
    )
    assert valid_uetr.status_code == 200
    unavailable = valid_uetr.get_json()
    assert unavailable["status"] == "LOOKUP_UNAVAILABLE"
    assert unavailable["lookup_source"] == "korenet-api"
    assert unavailable["error"] == "probe-disabled"

    invalid_uetr = client.get("/api/apex-elite/tracking/uetr/not-a-uetr", headers=SERVICE_HEADERS)
    assert invalid_uetr.status_code == 400
    assert invalid_uetr.get_json()["error"] == "invalid UETR format"


def test_mutation_endpoints_remain_service_key_gated():
    client = _client()
    unauth = client.post("/api/apex-elite/autonomy/kill-switch", json={"armed": True})
    assert unauth.status_code == 401

    unknown = client.post(
        "/api/apex-elite/toggles/definitely-not-a-real-toggle",
        json={"enabled": False},
        headers=WRITE_HEADERS,
    )
    assert unknown.status_code in (200, 400, 404)
    body = unknown.get_json()
    assert body.get("set") is False
    assert "unknown" in str(body.get("reason") or body.get("error") or "").lower()

    invalid_register = client.post(
        "/api/apex-elite/tracking/uetr",
        json={"uetr": "not-a-uetr"},
        headers=WRITE_HEADERS,
    )
    assert invalid_register.status_code == 400

    valid_register = client.post(
        "/api/apex-elite/tracking/uetr",
        json={
            "uetr": "11111111-1111-4111-8111-111111111111",
            "metadata": {"source": "pytest", "purpose": "registry round-trip"},
        },
        headers=WRITE_HEADERS,
    )
    assert valid_register.status_code == 200
    registered = valid_register.get_json()
    assert registered["status"] == "REGISTERED"
    assert registered["correlation_id"]

    lookup = client.get(
        "/api/apex-elite/tracking/uetr/11111111-1111-4111-8111-111111111111",
        headers=SERVICE_HEADERS,
    )
    assert lookup.status_code == 200
    assert lookup.get_json()["status"] == "REGISTERED"


def test_uetr_lookup_uses_canonical_search_and_distinguishes_not_found(monkeypatch):
    seen = {}

    def fake_detailed_get(url, **kwargs):
        seen["url"] = url
        return 200, {
            "success": True,
            "found": False,
            "uetr": "22222222-2222-4222-8222-222222222222",
            "source": "KoreSettlement",
        }, None

    monkeypatch.setattr(control_plane_module, "_http_get_detailed", fake_detailed_get)
    response = _client().get(
        "/api/apex-elite/tracking/uetr/22222222-2222-4222-8222-222222222222",
        headers=SERVICE_HEADERS,
    )
    assert response.status_code == 200
    assert seen["url"].endswith(
        "/api/v1/uetr/search/22222222-2222-4222-8222-222222222222"
    )
    body = response.get_json()
    assert body["status"] == "NOT_FOUND"
    assert body["upstream_status_code"] == 200
    assert body["lookup_source"] == "korenet-api"


def test_uetr_lookup_distinguishes_upstream_http_error(monkeypatch):
    monkeypatch.setattr(
        control_plane_module,
        "_http_get_detailed",
        lambda *args, **kwargs: (404, {"error": "missing"}, "http-404"),
    )
    response = _client().get(
        "/api/apex-elite/tracking/uetr/33333333-3333-4333-8333-333333333333",
        headers=SERVICE_HEADERS,
    )
    assert response.status_code == 200
    body = response.get_json()
    assert body["status"] == "NOT_FOUND"
    assert body["upstream_status_code"] == 404
    assert body["lookup_source"] == "korenet-api"


def test_control_plane_copies_remain_byte_identical():
    here = os.path.dirname(os.path.abspath(__file__))
    service_dir = os.path.dirname(here)
    repo_root = os.path.dirname(os.path.dirname(service_dir))
    local = os.path.join(service_dir, "apex_elite_control_plane.py")
    wise = os.path.join(repo_root, "services", "wise-portal", "apex_elite_control_plane.py")
    shared = os.path.join(repo_root, "services", "shared", "apex_elite_control_plane.py")
    with open(local, "rb") as fh:
        local_bytes = fh.read()
    for path in (wise, shared):
        with open(path, "rb") as fh:
            assert fh.read() == local_bytes


def test_shell_contains_live_data_controls_not_static_dashboard_content():
    html = apex._shell("payments")
    assert "/api/apex-elite/master-dashboard" in html
    assert "No placeholder values are shown" in html
    assert "Payments" in html
    assert "Bank Rails" in html
    assert "Apex Elite Console" in html
    assert "/api/apex-elite/tracking" in html
    assert "/api/apex-elite/orchestrators" in html
    assert "UETR lookup" in html
    assert "__PLANES_JSON__" not in html
    assert "__ACTIVE__" not in html

    unauth_root = _client().get("/")
    assert unauth_root.status_code == 302
    assert "/auth/login" in unauth_root.headers.get("Location", "")
