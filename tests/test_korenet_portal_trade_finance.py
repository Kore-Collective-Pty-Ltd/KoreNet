from __future__ import annotations

import sys
from pathlib import Path

from fastapi.testclient import TestClient


REPO_ROOT = Path(__file__).resolve().parents[1]
PORTAL_ROOT = REPO_ROOT / "korenet_portal"

if str(PORTAL_ROOT) not in sys.path:
    sys.path.insert(0, str(PORTAL_ROOT))

import app.main as portal_main


def test_trade_finance_route_is_available_in_tenant_portal_navigation():
    client = TestClient(portal_main.app)
    tenant = next(iter(portal_main.TENANTS.values()))

    signin = client.post(
        "/signin",
        data={"client_id": tenant.client_id, "client_secret": tenant.client_secret},
        follow_redirects=False,
    )
    assert signin.status_code == 303

    response = client.get("/trade-finance")

    assert response.status_code == 200
    assert "Usance Letter of Credit Workflow" in response.text
    assert "Embedded Workflow" in response.text
    assert "href=\"/trade-finance\"" in response.text