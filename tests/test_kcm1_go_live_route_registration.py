from fastapi.testclient import TestClient

from korenet_infrastructure.api.app import create_app


def test_kcm1_go_live_health_route_is_registered(tmp_path, monkeypatch):
    monkeypatch.setenv("KORENET_ADMIN_PASSWORD", "test-admin-password")
    monkeypatch.setenv("KORENET_JWT_SECRET", "test-jwt-secret")

    app = create_app(
        paypack_output_dir=str(tmp_path / "paypacks"),
        docs_output_dir=str(tmp_path / "docs"),
        enable_rail_dispatcher=False,
    )

    with TestClient(app) as client:
        response = client.get("/api/korenet/orchestrator/kcm1-go-live/health")

    assert response.status_code == 200
    assert response.json() == {
        "success": True,
        "service": "kcm1-go-live",
        "phases": [
            "gbcc_session",
            "kors_session",
            "sentinel_session",
            "life_go_live",
            "license_registration",
            "production_activation",
        ],
        "gate": "pnr-preflight (fail-closed)",
        "mode": "LIVE",
    }