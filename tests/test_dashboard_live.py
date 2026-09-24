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


@pytest.fixture
def monitoring_payload(monkeypatch):
    payload = {"metrics": {}, "alerts": {"open": 0, "critical": 0}}
    monkeypatch.setattr(dashboard_live, "_pm", lambda: payload)
    monkeypatch.setattr(dashboard_live, "_obs", lambda: {})
    return payload


@pytest.mark.parametrize("production", [False, True])
@pytest.mark.parametrize(
    "payload",
    [None, [], "invalid", {}, {"metrics": None}, {"metrics": []}, {"metrics": "invalid"}],
)
def test_missing_or_malformed_metrics_are_unavailable(
    monkeypatch, monitoring_payload, production, payload
):
    monkeypatch.setattr(dashboard_live, "_is_production", lambda: production)
    monkeypatch.setattr(dashboard_live, "_pm", lambda: payload)
    result = dashboard_live.live_payload("onekore", "metrics")
    for field in (
        "transactionThroughput",
        "settlementLatencyMs",
        "errorRate",
        "uptimePercent",
    ):
        assert result[field] is None
    assert result["uptimeState"] == "UNAVAILABLE"
    sla = dashboard_live.live_payload("ops-dashboard", "sla/overview")
    assert sla["slaActual"] is None
    assert sla["slaActualState"] == "UNAVAILABLE"


@pytest.mark.parametrize(
    "value",
    [
        None, "", "not-a-number", True, False, [], {}, -1, 101,
        "NaN", "Infinity", float("nan"), float("inf"),
        pytest.param(10 ** 400, id="overflow"),
    ],
)
def test_invalid_uptime_is_not_reported_as_success(monitoring_payload, value):
    monitoring_payload["metrics"]["uptime_percent"] = value
    result = dashboard_live.live_payload("onekore", "metrics")
    assert result["uptimePercent"] is None
    assert result["uptimeState"] == "UNAVAILABLE"
    sla = dashboard_live.live_payload("ops-dashboard", "sla/overview")
    assert sla["slaActual"] is None
    assert sla["slaActualState"] == "UNAVAILABLE"


@pytest.mark.parametrize(
    "value, expected",
    [(0, 0.0), ("0", 0.0), (99.5, 99.5), (99.99, 99.99), (100, 100.0)],
)
def test_reported_uptime_preserves_zero(monitoring_payload, value, expected):
    monitoring_payload["metrics"]["uptime_percent"] = value
    result = dashboard_live.live_payload("onekore", "metrics")
    assert result["uptimePercent"] == expected
    assert result["uptimeState"] == "REPORTED"
    sla = dashboard_live.live_payload("ops-dashboard", "sla/overview")
    assert sla["slaActual"] == f"{expected}%"
    assert sla["slaActualState"] == "REPORTED"


@pytest.mark.parametrize("value", [0, "0"])
def test_reported_metric_zeros_are_preserved(monitoring_payload, value):
    monitoring_payload["metrics"].update(
        {
            "throughput_per_minute": value,
            "avg_latency_ms": value,
            "error_rate": value,
        }
    )
    result = dashboard_live.live_payload("onekore", "metrics")
    assert result["transactionThroughput"] == 0.0
    assert result["settlementLatencyMs"] == 0.0
    assert result["errorRate"] == 0.0
    assert result["uptimePercent"] is None


@pytest.mark.parametrize("value", [None, "", "invalid", True, -1, "NaN", "Infinity"])
def test_invalid_metrics_are_not_zero(monitoring_payload, value):
    monitoring_payload["metrics"].update(
        {
            "throughput_per_minute": value,
            "avg_latency_ms": value,
            "error_rate": value,
        }
    )
    result = dashboard_live.live_payload("onekore", "metrics")
    assert result["transactionThroughput"] is None
    assert result["settlementLatencyMs"] is None
    assert result["errorRate"] is None


@pytest.mark.parametrize("uptime", [None, 0, 100])
def test_uptime_is_not_liquidity_evidence(monitoring_payload, uptime):
    monitoring_payload["metrics"]["uptime_percent"] = uptime
    result = dashboard_live.live_payload("treasury-hub", "liquidity")
    assert result["liquidityRatio"] is None
    assert result["state"] == "UNKNOWN"
    assert result["reason"]