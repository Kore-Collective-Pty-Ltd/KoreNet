"""Offline regression tests for dashboard payload dispatch."""

import pytest

from korenet_infrastructure.api import dashboard_live


@pytest.mark.parametrize("production", [False, True])
@pytest.mark.parametrize("route", ["corridors", "corridors/global", "/CORRIDORS/GLOBAL/", "corridors/unknown"])
def test_unsupported_onekore_corridors_fail(monkeypatch, production, route):
    monkeypatch.setattr(dashboard_live, "_is_production", lambda: production)
    with pytest.raises( dashboard_live.ProductionLiveError, match="No evidence-backed live handler registered for onekore/corridors"):
        dashboard_live.live_payload("onekore", route)


@pytest.mark.parametrize("registered_route", ["corridors/global", "corridors"])
def test_registered_onekore_corridor_handler_is_preserved(monkeypatch, registered_route):
    evidence = {"corridors": [], "source": "test-adapter"}
    monkeypatch.setitem(
        dashboard_live._ROUTE_HANDLERS,
        ("onekore", registered_route),
        lambda **params: {**evidence, "correlationId": params["correlationId"]},
    )
    assert dashboard_live.live_payload(
        "onekore", "corridors/global", correlationId="corr-test"
    ) == {**evidence, "correlationId": "corr-test"}


def test_known_onekore_status_handler_is_preserved(monkeypatch):
    monkeypatch.setattr(dashboard_live, "_base_status", lambda: {"source": "test-status"})
    assert dashboard_live.live_payload("onekore", "status") == {
        "source": "test-status",
        "serviceState": "LIVE",
    }