import pytest

from app import deals, portal_bank


@pytest.mark.parametrize(
    ("email", "expected_scope"),
    [
        ("bryan@korenet.cloud", "fnb,standardbank,abn-amro"),
        ("shaun@korenet.cloud", "fnb"),
    ],
)
def test_operator_login_persists_bank_scope(
    app_client, monkeypatch, email, expected_scope
):
    monkeypatch.setenv("KORENET_PORTAL_KORENET_CLOUD_PASSWORD", "shared-pass")
    response = app_client.post(
        "/signin",
        data={"operator_email": email, "operator_password": "shared-pass"},
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert response.headers["location"] == "/deals"

    monkeypatch.setattr(
        portal_bank,
        "settlements_feed",
        lambda host, limit=None, scope=None: {
            "host": host,
            "scope": scope,
            "settlements": [],
        },
    )
    feed = app_client.get(
        "/api/v1/tenants/portal/settlements/feed",
        headers={"host": "tenant.korenet.cloud"},
    )
    assert feed.status_code == 200
    assert feed.json()["scope"] == expected_scope


def test_invalid_operator_login_is_denied(app_client, monkeypatch):
    monkeypatch.setenv("KORENET_PORTAL_KORENET_CLOUD_PASSWORD", "shared-pass")
    response = app_client.post(
        "/signin",
        data={"operator_email": "unknown@example.com", "operator_password": "shared-pass"},
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert "Invalid+operator" in response.headers["location"]


@pytest.mark.parametrize(
    "host",
    ["fnb.korenet.cloud", "standardbank.korenet.cloud", "abn-amro.korenet.cloud"],
)
def test_console_pages_render_for_bank_hosts(app_client, monkeypatch, host):
    monkeypatch.setenv("KORENET_PORTAL_KORENET_CLOUD_PASSWORD", "shared-pass")
    login = app_client.post(
        "/signin",
        data={
            "operator_email": "bryan@korenet.cloud",
            "operator_password": "shared-pass",
        },
        follow_redirects=False,
    )
    assert login.status_code == 303
    monkeypatch.setattr(deals, "load_deals", lambda host, scope=None, limit=None: [])
    monkeypatch.setattr(
        portal_bank,
        "settlements_feed",
        lambda host, limit=None, scope=None: {
            "settlements": [],
            "feed": f"https://{host}/api/v1/tenants/portal/settlements/feed",
        },
    )
    monkeypatch.setattr(
        portal_bank,
        "payments_feed",
        lambda host, limit=None, scope=None: {
            "payments": [],
            "feed": f"https://{host}/api/v1/tenants/portal/payments/feed",
        },
    )
    monkeypatch.setattr(
        portal_bank,
        "proof_of_reserves_feed",
        lambda host, scope=None: {"success": False, "host": host, "scoped": True},
    )

    for path in ("/deals", "/settlements", "/payments", "/proof-of-reserves"):
        response = app_client.get(path, headers={"host": host})
        assert response.status_code == 200, (host, path, response.text)


def test_portal_feed_routes_exist(app_client, monkeypatch):
    monkeypatch.setenv("KORENET_PORTAL_KORENET_CLOUD_PASSWORD", "shared-pass")
    login = app_client.post(
        "/signin",
        data={
            "operator_email": "bryan@korenet.cloud",
            "operator_password": "shared-pass",
        },
        follow_redirects=False,
    )
    assert login.status_code == 303
    monkeypatch.setattr(
        deals,
        "deals_feed_payload",
        lambda host, limit=None, scope=None: {"success": True, "host": host},
    )
    monkeypatch.setattr(
        portal_bank,
        "payments_feed",
        lambda host, limit=None, scope=None: {"success": True, "payments": []},
    )
    monkeypatch.setattr(
        portal_bank,
        "proof_of_reserves_feed",
        lambda host, scope=None: {"success": False, "scoped": True},
    )
    for path in (
        "/api/v1/tenants/deals/feed",
        "/api/v1/tenants/portal/payments/feed",
        "/api/v1/tenants/portal/proof-of-reserves/feed",
    ):
        assert app_client.get(path, headers={"host": "fnb.korenet.cloud"}).status_code == 200