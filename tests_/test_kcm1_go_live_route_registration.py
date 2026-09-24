import os

from fastapi.testclient import TestClient

os.environ.setdefault("KORENET_ADMIN_PASSWORD", "test-admin-password")
os.environ.setdefault("KORENET_JWT_SECRET", "test-jwt-secret")
os.environ.setdefault("KORENET_SIGNING_KEY", "test-signing-key-0123456789abcdef")
os.environ.setdefault("KORENET_DEV_VOLATILE", "1")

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
    assert response.json()["service"] == "kcm1-go-live"
    assert response.json()["gate"] == "pnr-preflight (fail-closed)"
    assert len(response.json()["phases"]) == 6