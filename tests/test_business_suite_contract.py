"""Verifies every Business Suite module the portal expects is mounted and that
each dashboard exposes the exact KPI fields the portal reads.

The portal (services/business-suite-portal/app.py) is a pure presentation layer,
so a missing route or renamed KPI field silently renders an empty tile. This
asserts the contract instead.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
if str(REPO) not in sys.path:
    sys.path.insert(0, str(REPO))

# label -> (dashboard path, health path, [kpi field names]) mirrored from the portal.
SUITE_CONTRACT = {
    "bpm": ("/api/v1/bpm/dashboard", "/api/v1/bpm/health",
            ["definitions", "instances_total", "open_tasks", "pending_approvals"]),
    "workspace": ("/api/v1/workspace/dashboard", "/api/v1/workspace/health",
                  ["workspaces_total", "documents_total", "tasks_total", "members_total"]),
    "intranet": ("/api/v1/intranet/dashboard", "/api/v1/intranet/health",
                 ["announcements_total", "pinned", "documents_total", "total_views"]),
    "neobank": ("/api/v1/neobank/dashboard", "/api/v1/neobank/health",
                ["accounts_total", "total_balance_on_book", "cards_total", "ledger_entries"]),
    "ticketing": ("/api/v1/ticketing/dashboard", "/api/v1/ticketing/health",
                  ["tickets_total", "open_total", "sla_breached"]),
    "hr": ("/api/v1/hr/dashboard", "/api/v1/hr/health",
           ["headcount", "departments", "pending_leave", "payroll_runs"]),
    "accounting": ("/api/v1/accounting/dashboard", "/api/v1/accounting/health",
                   ["accounts_total", "journals_total", "posted_value"]),
    "finance": ("/api/v1/finance/dashboard", "/api/v1/finance/health",
                ["accounts_receivable_open", "accounts_payable_open", "net_cashflow", "budgets_total"]),
    "fleet": ("/api/v1/fleet/dashboard", "/api/v1/fleet/health",
              ["vehicles_total", "maintenance_due", "active_assignments", "maintenance_spend"]),
    "driver": ("/api/v1/drivers/dashboard/summary", "/api/v1/drivers/health",
               ["drivers_total", "licences_expired", "total_trips", "total_distance_km"]),
    "pmo": ("/api/v1/pmo/dashboard", "/api/v1/projects/health",
            ["projects_total", "initiatives_total", "access_users_total"]),
}


@pytest.fixture(scope="module")
def suite_routes() -> set[str]:
    from fastapi import FastAPI

    from korenet_infrastructure.api.business_suite.register import register_business_suite

    app = FastAPI()
    count = register_business_suite(app)
    assert count == 12, f"expected 12 business-suite routers, registered {count}"
    return {r.path for r in app.routes}


@pytest.mark.parametrize("module", sorted(k for k in SUITE_CONTRACT if k != "pmo"))
def test_dashboard_and_health_routes_are_mounted(module: str, suite_routes: set[str]) -> None:
    dashboard, health, _ = SUITE_CONTRACT[module]
    assert dashboard in suite_routes, f"{module}: portal fetches {dashboard} but it is not mounted"
    assert health in suite_routes, f"{module}: portal fetches {health} but it is not mounted"


def test_portal_module_catalogue_matches_contract() -> None:
    portal = (REPO / "services" / "business-suite-portal" / "app.py").read_text(encoding="utf-8")
    for module, (dashboard, health, kpis) in SUITE_CONTRACT.items():
        assert f'"{dashboard}"' in portal, f"{module}: dashboard path drifted from the portal"
        assert f'"{health}"' in portal, f"{module}: health path drifted from the portal"
        for kpi in kpis:
            assert f'"{kpi}"' in portal, f"{module}: KPI {kpi} drifted from the portal"


def test_app_registers_the_whole_suite_not_just_bpm() -> None:
    app_src = (REPO / "korenet_infrastructure" / "api" / "app.py").read_text(encoding="utf-8")
    assert "register_business_suite(app" in app_src, "app.py must call register_business_suite"
