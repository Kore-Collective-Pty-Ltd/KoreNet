"""Tests for the deterministic time-series forecasting engine (capability #27)."""

from __future__ import annotations

import copy

import pytest

from forecast import (
    FORECAST_METHODS,
    FORECAST_TRENDS,
    Forecaster,
    ForecastError,
)


# -- construction / config validation -------------------------------------


def test_default_construction_ok():
    f = Forecaster()
    assert isinstance(f, Forecaster)


@pytest.mark.parametrize("bad", [0.0, -0.1, 1.5, float("nan")])
def test_rejects_bad_alpha(bad):
    with pytest.raises(ForecastError):
        Forecaster(alpha=bad)


@pytest.mark.parametrize("bad", [0.0, -0.5, 2.0])
def test_rejects_bad_beta(bad):
    with pytest.raises(ForecastError):
        Forecaster(beta=bad)


def test_alpha_beta_upper_bound_inclusive():
    f = Forecaster(alpha=1.0, beta=1.0)
    assert isinstance(f, Forecaster)


@pytest.mark.parametrize("bad", [0.0, -1.0])
def test_rejects_bad_interval_z(bad):
    with pytest.raises(ForecastError):
        Forecaster(interval_z=bad)


@pytest.mark.parametrize("bad", [0, -3, 1001])
def test_rejects_bad_default_horizon(bad):
    with pytest.raises(ForecastError):
        Forecaster(default_horizon=bad)


def test_rejects_bool_default_horizon():
    with pytest.raises(ForecastError):
        Forecaster(default_horizon=True)


@pytest.mark.parametrize("bad", [1, 0, -2])
def test_rejects_bad_min_points(bad):
    with pytest.raises(ForecastError):
        Forecaster(min_points=bad)


def test_rejects_bool_min_points():
    with pytest.raises(ForecastError):
        Forecaster(min_points=True)


# -- fail-closed input validation -----------------------------------------


def test_empty_series_raises():
    with pytest.raises(ForecastError):
        Forecaster().forecast("m", [])


@pytest.mark.parametrize("bad_metric", ["", "   ", 123, None])
def test_bad_metric_raises(bad_metric):
    with pytest.raises(ForecastError):
        Forecaster().forecast(bad_metric, [1, 2, 3])


def test_bad_method_raises():
    with pytest.raises(ForecastError):
        Forecaster().forecast("m", [1, 2, 3], method="arima")


@pytest.mark.parametrize("bad", [float("nan"), float("inf")])
def test_non_finite_value_raises(bad):
    with pytest.raises(ForecastError):
        Forecaster().forecast("m", [1, 2, bad])


def test_bool_value_raises():
    with pytest.raises(ForecastError):
        Forecaster().forecast("m", [1, 2, True])


def test_dict_missing_value_raises():
    with pytest.raises(ForecastError):
        Forecaster().forecast("m", [{"value": 1}, {"timestamp": "t"}])


@pytest.mark.parametrize("bad", [0, -1, 1001, True, 2.5])
def test_bad_horizon_raises(bad):
    with pytest.raises(ForecastError):
        Forecaster().forecast("m", [1, 2, 3], horizon=bad)


# -- insufficient data (fail-safe) ----------------------------------------


def test_insufficient_data_flagged():
    report = Forecaster(min_points=4).forecast("m", [10, 11, 12])
    assert report["sufficientData"] is False
    assert report["forecast"] == []
    assert report["model"] is None
    assert report["residual"] is None
    assert report["pointCount"] == 3
    # History is still echoed even below the threshold.
    assert len(report["history"]) == 3


# -- linear trend ----------------------------------------------------------


def test_linear_perfect_upward_line():
    # y = 2x + 5 exactly -> slope 2, intercept 5, zero residual.
    values = [5, 7, 9, 11, 13]
    report = Forecaster().forecast("m", values, horizon=3, method="linear")
    assert report["method"] == "linear"
    assert report["sufficientData"] is True
    assert report["model"]["slope"] == 2.0
    assert report["model"]["intercept"] == 5.0
    assert report["residual"]["rmse"] == 0.0
    assert report["trendDirection"] == "UP"
    steps = report["forecast"]
    assert [p["step"] for p in steps] == [1, 2, 3]
    # Next values continue the line: x=5,6,7 -> 15,17,19.
    assert [p["value"] for p in steps] == [15.0, 17.0, 19.0]
    # Zero residual -> zero-width band -> bounds equal the point value.
    assert steps[0]["lower"] == steps[0]["value"] == steps[0]["upper"]


def test_linear_downward_trend():
    values = [20, 18, 16, 14, 12]
    report = Forecaster().forecast("m", values, method="linear")
    assert report["model"]["slope"] == -2.0
    assert report["trendDirection"] == "DOWN"
    assert report["forecast"][0]["value"] == 10.0


def test_linear_flat_series_is_flat():
    report = Forecaster().forecast("m", [7, 7, 7, 7, 7], method="linear")
    assert report["model"]["slope"] == 0.0
    assert report["trendDirection"] == "FLAT"
    assert report["forecast"][0]["value"] == 7.0


def test_linear_band_widens_with_noise():
    # Noisy but roughly flat -> non-zero residual -> non-zero band.
    report = Forecaster().forecast("m", [10, 12, 9, 11, 8, 13], method="linear")
    band = report["residual"]["band"]
    assert band > 0
    p = report["forecast"][0]
    assert p["upper"] > p["value"] > p["lower"]
    assert round(p["upper"] - p["value"], 6) == band


def test_default_horizon_used_when_unspecified():
    report = Forecaster().forecast("m", [1, 2, 3, 4])
    assert report["horizon"] == 5
    assert len(report["forecast"]) == 5


# -- holt linear -----------------------------------------------------------


def test_holt_tracks_linear_ramp():
    values = [10, 12, 14, 16, 18, 20]
    report = Forecaster().forecast("m", values, horizon=2, method="holt")
    assert report["method"] == "holt"
    assert report["trendDirection"] == "UP"
    fc = report["forecast"]
    # Holt on a clean ramp projects the next values close to continuation (22, 24).
    assert fc[0]["value"] == pytest.approx(22.0, abs=1.0)
    assert fc[1]["value"] > fc[0]["value"]


def test_holt_downward_trend_direction():
    values = [50, 45, 40, 35, 30]
    report = Forecaster().forecast("m", values, method="holt")
    assert report["trendDirection"] == "DOWN"
    assert report["model"]["trend"] < 0


def test_holt_first_point_excluded_from_residuals():
    values = [10, 12, 14, 16]
    report = Forecaster().forecast("m", values, method="holt")
    # First history point has a fitted value but a residual echoing itself.
    assert report["history"][0]["fitted"] == 10.0
    assert report["history"][0]["residual"] == 0.0
    # Residual summary reflects the n-1 one-step residuals only.
    assert report["residual"]["rmse"] >= 0.0


# -- determinism, metadata, constants -------------------------------------


def test_determinism_ignoring_timestamp():
    values = [3, 6, 9, 12, 15]
    a = Forecaster().forecast("m", values, horizon=4)
    b = Forecaster().forecast("m", values, horizon=4)
    a.pop("generatedAt")
    b.pop("generatedAt")
    assert a == b


def test_dict_points_preserve_metadata():
    points = [
        {"value": 10, "timestamp": "t0", "label": "a"},
        {"value": 20, "timestamp": "t1", "label": "b"},
        {"value": 30, "timestamp": "t2", "label": "c"},
    ]
    report = Forecaster().forecast("m", points)
    assert report["history"][1]["timestamp"] == "t1"
    assert report["history"][1]["label"] == "b"


def test_points_input_not_mutated():
    points = [{"value": 1}, {"value": 2}, {"value": 3}]
    snapshot = copy.deepcopy(points)
    Forecaster().forecast("m", points)
    assert points == snapshot


def test_exposed_constants():
    assert FORECAST_METHODS == ("linear", "holt")
    assert set(FORECAST_TRENDS) == {"UP", "DOWN", "FLAT"}
