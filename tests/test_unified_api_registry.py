"""Unified API registry tests."""

from korenet_infrastructure.api.unified_api_registry import discover_external_router_modules


def test_discover_external_router_modules_includes_treasury_hub():
    modules = discover_external_router_modules()
    assert "treasury_hub_endpoints" in modules
    assert "escrow_endpoints" in modules
    assert len(modules) >= 50
