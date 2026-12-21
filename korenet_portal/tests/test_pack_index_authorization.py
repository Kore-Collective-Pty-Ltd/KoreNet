from __future__ import annotations


def test_pack_index_is_not_available_anonymously(app_client):
    response = app_client.get("/packs")

    assert response.status_code == 404


def test_pack_index_shows_only_the_signed_in_tenant(app_client):
    from app.main import TENANTS

    eligible = [
        tenant
        for tenant in TENANTS.values()
        if tenant.client_id and tenant.client_secret
    ]
    assert len(eligible) >= 2
    signed_in, other = eligible[:2]

    login = app_client.post(
        "/signin",
        data={
            "client_id": signed_in.client_id,
            "client_secret": signed_in.client_secret,
        },
        follow_redirects=False,
    )
    assert login.status_code == 303

    response = app_client.get("/packs")

    assert response.status_code == 200
    assert signed_in.display in response.text
    assert other.display not in response.text
    assert f"/packs/{signed_in.tenant_id}/download" in response.text
