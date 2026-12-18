from __future__ import annotations

import importlib.util
import sys
import tempfile
from pathlib import Path

from fastapi import FastAPI
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parents[1]
FASTAPI_DIR = REPO_ROOT / "api" / "fastapi"

if str(FASTAPI_DIR) not in sys.path:
    sys.path.insert(0, str(FASTAPI_DIR))

import trade_finance_endpoints as trade_finance_api

from korenet_infrastructure.services.payment_trade_finance_usance_lc_engine_r467 import (
    TradeFinanceUsanceLCEngineR467,
)
from korenet_infrastructure.services.payment_trade_finance_usance_lc_gateway_r467 import (
    TradeFinanceUsanceLCGatewayR467,
)
from korenet_infrastructure.services.payment_trade_finance_usance_lc_hub_r467 import (
    TradeFinanceUsanceLCHubR467,
)
from korenet_infrastructure.services.payment_trade_finance_usance_lc_manager_r467 import (
    TradeFinanceUsanceLCManagerR467,
)
from korenet_infrastructure.services.payment_trade_finance_usance_lc_r467 import (
    TradeFinanceUsanceLCR467,
)

AUTH_HEADER = {"Authorization": f"Bearer {trade_finance_api.TRADE_FINANCE_DEMO_TOKEN}"}
APPROVAL_HEADER = {
    "Authorization": f"Bearer {trade_finance_api.TRADE_FINANCE_DEMO_TOKEN}",
    "X-Trade-Approval-Code": trade_finance_api.TRADE_FINANCE_APPROVAL_CODE,
}


def _build_client() -> TestClient:
    app = FastAPI()
    app.include_router(trade_finance_api.router)
    persistence_file = Path(tempfile.mkdtemp()) / "usance_lc_store.json"
    service = TradeFinanceUsanceLCR467(persistence_file=persistence_file)
    engine = TradeFinanceUsanceLCEngineR467(service=service)
    gateway = TradeFinanceUsanceLCGatewayR467(engine=engine)
    hub = TradeFinanceUsanceLCHubR467(gateway=gateway)
    trade_finance_api.manager = TradeFinanceUsanceLCManagerR467(hub=hub, engine=engine)
    return TestClient(app)


def test_issue_and_fetch_usance_lc_via_api():
    client = _build_client()

    response = client.post(
        "/api/v1/trade-finance/usance-lcs",
        headers=AUTH_HEADER,
        json={
            "applicant": "Acme Importers",
            "beneficiary": "Global Export Ltd",
            "issuing_bank": "KoreNet Trade Bank",
            "amount": 250000.0,
            "currency": "USD",
            "tenor_days": 90,
            "issue_date": "2026-04-24T00:00:00+00:00",
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "success"
    record_id = payload["record"]["record_id"]

    fetch = client.get(
        f"/api/v1/trade-finance/usance-lcs/{record_id}", headers=AUTH_HEADER
    )
    assert fetch.status_code == 200
    assert fetch.json()["record"]["status"] == "ISSUED"


def test_accept_and_settle_route_enforces_maturity_rule():
    client = _build_client()
    issued = client.post(
        "/api/v1/trade-finance/usance-lcs",
        headers=AUTH_HEADER,
        json={
            "applicant": "Acme Importers",
            "beneficiary": "Global Export Ltd",
            "issuing_bank": "KoreNet Trade Bank",
            "amount": 500000.0,
            "currency": "USD",
            "tenor_days": 30,
            "issue_date": "2026-04-01T00:00:00+00:00",
        },
    ).json()
    record_id = issued["record"]["record_id"]

    accepted = client.post(
        f"/api/v1/trade-finance/usance-lcs/{record_id}/documents/accept",
        headers=AUTH_HEADER,
        json={"accepted_at": "2026-04-05T00:00:00+00:00"},
    )
    assert accepted.status_code == 200

    premature = client.post(
        f"/api/v1/trade-finance/usance-lcs/{record_id}/settle",
        headers=APPROVAL_HEADER,
        json={
            "settled_at": "2026-04-10T00:00:00+00:00",
            "settlement_reference": "SET-1",
        },
    )
    assert premature.status_code == 400
    assert "before maturity_date" in premature.json()["detail"]


def test_protected_routes_require_auth_and_approval():
    client = _build_client()

    unauthorized = client.get("/api/v1/trade-finance/usance-lcs")
    assert unauthorized.status_code == 401

    issued = client.post(
        "/api/v1/trade-finance/usance-lcs",
        headers=AUTH_HEADER,
        json={
            "applicant": "Acme Importers",
            "beneficiary": "Global Export Ltd",
            "issuing_bank": "KoreNet Trade Bank",
            "amount": 500000.0,
            "currency": "USD",
            "tenor_days": 30,
        },
    ).json()
    record_id = issued["record"]["record_id"]

    blocked = client.post(
        f"/api/v1/trade-finance/usance-lcs/{record_id}/discrepancies",
        headers=AUTH_HEADER,
        json={"reason": "Missing invoice"},
    )
    assert blocked.status_code == 403

    approved = client.post(
        f"/api/v1/trade-finance/usance-lcs/{record_id}/discrepancies",
        headers=APPROVAL_HEADER,
        json={"reason": "Missing invoice"},
    )
    assert approved.status_code == 200


def test_portal_route_renders_html_workflow_screen():
    client = _build_client()
    issued = client.post(
        "/api/v1/trade-finance/usance-lcs",
        headers=AUTH_HEADER,
        json={
            "applicant": "Acme Importers",
            "beneficiary": "Global Export Ltd",
            "issuing_bank": "KoreNet Trade Bank",
            "amount": 500000.0,
            "currency": "USD",
            "tenor_days": 30,
        },
    ).json()
    record_id = issued["record"]["record_id"]
    client.post(
        f"/api/v1/trade-finance/usance-lcs/{record_id}/discrepancies",
        headers=APPROVAL_HEADER,
        json={"reason": "Invoice mismatch"},
    )

    response = client.get("/api/v1/trade-finance/usance-lcs/portal")
    assert response.status_code == 200
    assert "Usance Letter of Credit Workflow" in response.text
    assert "Issue New Usance LC" in response.text
    assert "Approval History" in response.text
    assert "trade-finance-demo" in response.text
    assert "Invoice mismatch" in response.text


def test_main_app_excludes_legacy_trade_finance_routes():
    spec = importlib.util.spec_from_file_location(
        "korenet_fastapi_main_test", FASTAPI_DIR / "main.py"
    )
    assert spec is not None and spec.loader is not None
    fastapi_main = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fastapi_main)

    client = TestClient(fastapi_main.app)
    response = client.get("/openapi.json")
    assert response.status_code == 200
    paths = response.json()["paths"]
    assert "/auth/login" in paths
    assert "/api/v1/trade-finance/usance-lcs" not in paths
    assert "/api/v1/trade-finance/usance-lcs/{record_id}/settle" not in paths
    assert "/api/v1/trade-finance/usance-lcs/portal" not in paths
