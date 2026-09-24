from __future__ import annotations

from pathlib import Path

import pytest


@pytest.mark.parametrize("tenant_id", ["fnb", "nedbank"])
def test_reissued_pack_download_requires_matching_tenant_session(
    app_client, tenant_id: str
) -> None:
    response = app_client.get(f"/packs/{tenant_id}/download")

    assert response.status_code == 404


@pytest.mark.parametrize("tenant_id", ["fnb", "nedbank"])
def test_matching_tenant_downloads_exact_reissued_pack(
    app_client, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, tenant_id: str
) -> None:
    from app import main

    filename = main.REISSUED_PACK_FILENAMES[tenant_id]
    expected = f"redacted-reissue:{tenant_id}".encode("ascii")
    (tmp_path / filename).write_bytes(expected)
    monkeypatch.setattr(main, "REISSUED_PACKS_DIR", tmp_path)

    tenant = main.TENANTS[tenant_id]
    signin = app_client.post(
        "/signin",
        data={"client_id": tenant.client_id, "client_secret": tenant.client_secret},
        follow_redirects=False,
    )
    assert signin.status_code == 303

    response = app_client.get(f"/packs/{tenant_id}/download")

    assert response.status_code == 200
    assert response.content == expected
    assert response.headers["content-type"] == "application/zip"
    assert filename in response.headers["content-disposition"]


@pytest.mark.parametrize("tenant_id", ["fnb", "nedbank"])
def test_missing_reissue_does_not_fall_back_to_legacy_pack(
    app_client, monkeypatch: pytest.MonkeyPatch, tmp_path: Path, tenant_id: str
) -> None:
    from app import main

    monkeypatch.setattr(main, "REISSUED_PACKS_DIR", tmp_path)
    tenant = main.TENANTS[tenant_id]
    signin = app_client.post(
        "/signin",
        data={"client_id": tenant.client_id, "client_secret": tenant.client_secret},
        follow_redirects=False,
    )
    assert signin.status_code == 303

    response = app_client.get(f"/packs/{tenant_id}/download")

    assert response.status_code == 404
    assert response.json()["detail"] == "Reissued pack not available"