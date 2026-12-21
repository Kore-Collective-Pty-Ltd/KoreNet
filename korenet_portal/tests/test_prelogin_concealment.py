from __future__ import annotations

import pytest

TENANT_HOST = {"host": "nbd.korenet.cloud"}


@pytest.mark.parametrize(
    "path",
    [
        "/dashboard",
        "/documents",
        "/credentials",
        "/certificates",
        "/sentinel",
        "/rotation",
        "/trade-finance",
        "/vault",
        "/ncd",
        "/deals",
        "/settlements",
        "/payments",
        "/proof-of-reserves",
        "/vector-zulu",
    ],
)
def test_anonymous_tenant_host_cannot_open_protected_pages(app_client, path):
    response = app_client.get(path, headers=TENANT_HOST, follow_redirects=False)

    assert response.status_code == 303
    assert response.headers["location"] == "/signin"


@pytest.mark.parametrize(
    "path",
    [
        "/api/v1/health",
        "/api/sentinel/events",
        "/api/v1/tenants/deals/feed",
        "/api/v1/tenants/portal/integration",
        "/api/v1/tenants/portal/settlements/feed",
        "/api/v1/tenants/portal/payments/feed",
        "/api/v1/tenants/portal/proof-of-reserves/feed",
        "/api/v1/tenants/portal/proof-of-reserves/pdf",
        "/api/v1/tenants/portal/settlements/stream",
        "/api/portal/search?q=test",
        "/api/portal/notifications",
        "/api/portal/favorites",
        "/api/portal/help",
        "/api/portal/changelog",
    ],
)
def test_anonymous_tenant_host_cannot_read_portal_apis(app_client, path):
    response = app_client.get(path, headers=TENANT_HOST, follow_redirects=False)

    assert response.status_code == 401


def test_public_pages_disclose_no_tenant_assets_or_rail_state(app_client):
    for path in ("/", "/signin", "/intake"):
        response = app_client.get(path, headers=TENANT_HOST)
        text = response.text.lower()

        assert response.status_code == 200
        for forbidden in (
            "welcome pack",
            "all corridors",
            "rails posture",
            "tenant rails",
            "vault pairing",
            "client_credentials",
            "private rails credentials",
            "pending_bank_credentials",
        ):
            assert forbidden not in text, (path, forbidden)


def test_public_health_discloses_no_tenant_inventory(app_client):
    response = app_client.get("/healthz", headers=TENANT_HOST)

    assert response.status_code == 200
    assert response.json() == {"status": "ok", "version": "7.7.12"}
    assert app_client.get("/vector-zulu/api/v1/health").json() == {"status": "ok"}


def test_pack_routes_remain_non_enumerable_before_login(app_client):
    assert app_client.get("/packs", headers=TENANT_HOST).status_code == 404
    assert (
        app_client.get(
            "/packs/emirates-nbd/download",
            headers=TENANT_HOST,
        ).status_code
        == 404
    )


@pytest.mark.parametrize(
    ("path", "data"),
    [
        ("/rotation/client-secret", {}),
        ("/rotation/jwt-secret", {}),
        (
            "/vault/pair",
            {"bank_name": "blocked", "swift": "BLOCKED1", "account": "blocked"},
        ),
        (
            "/vault/institutional",
            {"owner_id": "blocked", "initial_balance": "1", "weekly_limit": "1"},
        ),
        ("/vault/blocked/freeze", {}),
        (
            "/ncd/issue",
            {
                "counterparty": "blocked",
                "principal": "1",
                "rate_bp": "1",
                "tenor_days": "1",
            },
        ),
    ],
)
def test_anonymous_tenant_host_cannot_mutate_tenant_state(app_client, path, data):
    response = app_client.post(
        path,
        headers=TENANT_HOST,
        data=data,
        follow_redirects=False,
    )

    assert response.status_code == 303
    assert response.headers["location"] == "/signin"


def test_anonymous_viewer_cannot_mutate_ux_state(app_client):
    for method, path in (
        ("post", "/api/portal/notifications/read"),
        ("post", "/api/portal/favorites"),
        ("delete", "/api/portal/favorites"),
    ):
        response = app_client.request(method.upper(), path, json={"id": "blocked"})
        assert response.status_code == 401, (method, path)


def test_anonymous_invitation_session_cannot_upload_or_deposit(app_client):
    upload = app_client.post(
        "/vector-zulu/intake/upload",
        data={"section": "01-institution", "submission_type": "evidence"},
        files={"upload": ("blocked.txt", b"blocked", "text/plain")},
    )
    assert upload.status_code == 401

    credential = app_client.post(
        "/vector-zulu/intake/credential",
        data={
            "section": "01-institution",
            "name": "blocked",
            "credential_type": "api_key",
            "value": "blocked",
        },
    )
    assert credential.status_code == 401
    assert app_client.post("/vector-zulu/intake/confirm").status_code == 401


def test_public_admin_signin_discloses_no_bootstrap_identity(app_client):
    response = app_client.get("/vector-zulu/admin")
    text = response.text.lower()

    assert response.status_code == 200
    assert "bootstrap mode" not in text
    assert "korenet_vector_zulu_bootstrap_password" not in text
    assert "vz-bootstrap" not in text
