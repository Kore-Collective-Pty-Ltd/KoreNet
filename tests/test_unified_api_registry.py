"""Unified API rollout and live aggregator tests."""

from korenet_infrastructure.api.unified_api_registry import discover_external_router_modules
from korenet_infrastructure.api.unified_live import (
    build_unified_dashboard,
    build_unified_status,
)


def test_discover_external_router_modules_includes_unified():
    modules = discover_external_router_modules()
    assert "unified_endpoints" in modules
    assert "treasury_hub_endpoints" in modules
    assert "escrow_endpoints" in modules
    assert len(modules) >= 50


def test_unified_live_status_is_structured():
    status = build_unified_status()
    assert "platformState" in status
    assert "aggregationState" in status


def test_unified_live_dashboard_has_modules():
    dashboard = build_unified_dashboard()
    assert "settlement" in dashboard
    assert "paymentMonitor" in dashboard
