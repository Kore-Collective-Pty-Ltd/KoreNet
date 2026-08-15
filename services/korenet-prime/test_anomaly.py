"""Tests for the anomaly-detection engine (capability #26)."""

from __future__ import annotations

import math

import pytest

from anomaly import (
    ANOMALY_METHODS,
    ANOMALY_SEVERITIES,
    AnomalyDetector,
    AnomalyError,
)


# --- construction / config validation --------------------------------------


def test_default_construction_ok():
    det = AnomalyDetector()
    assert det is not None


def test_thresholds_must_be_increasing():
    with pytest.raises(AnomalyError):
        AnomalyDetector(z_low=3.0, z_medium=3.0)  # not strictly increasing
    with pytest.raises(AnomalyError):
        AnomalyDetector(z_low=4.0, z_medium=3.0)  # decreasing


def test_thresholds_must_be_positive():
    with pytest.raises(AnomalyError):
        AnomalyDetector(z_low=0.0)
    with pytest.raises(AnomalyError):
        AnomalyDetector(z_low=-1.0)


def test_ewma_alpha_bounds():
    with pytest.raises(AnomalyError):
        AnomalyDetector(ewma_alpha=0.0)
    with pytest.raises(AnomalyError):
        AnomalyDetector(ewma_alpha=1.5)
    AnomalyDetector(ewma_alpha=1.0)  # inclusive upper bound is valid


def test_min_points_validation():
    with pytest.raises(AnomalyError):
        AnomalyDetector(min_points=1)
    with pytest.raises(AnomalyError):
        AnomalyDetector(min_points=True)  # bool rejected


# --- input validation (fail-closed) ----------------------------------------


def test_empty_series_fails_closed():
    det = AnomalyDetector()
    with pytest.raises(AnomalyError):
        det.detect("latency", [])


def test_metric_must_be_non_empty_string():
    det = AnomalyDetector()
    with pytest.raises(AnomalyError):
        det.detect("", [1, 2, 3])
    with pytest.raises(AnomalyError):
        det.detect("   ", [1, 2, 3])
    with pytest.raises(AnomalyError):
        det.detect(123, [1, 2, 3])  # type: ignore[arg-type]


def test_non_finite_value_fails_closed():
    det = AnomalyDetector()
    with pytest.raises(AnomalyError):
        det.detect("m", [1.0, float("nan"), 3.0])
    with pytest.raises(AnomalyError):
        det.detect("m", [1.0, float("inf"), 3.0])


def test_bool_value_rejected():
    det = AnomalyDetector()
    with pytest.raises(AnomalyError):
        det.detect("m", [1.0, True, 3.0])


def test_dict_point_missing_value_fails_closed():
    det = AnomalyDetector()
    with pytest.raises(AnomalyError):
        det.detect("m", [{"timestamp": "t0"}, {"value": 2}, {"value": 3}])


def test_bad_method_fails_closed():
    det = AnomalyDetector()
    with pytest.raises(AnomalyError):
        det.detect("m", [1, 2, 3], method="zscore")


# --- insufficient data ------------------------------------------------------


def test_insufficient_data_flagged_no_anomalies():
    det = AnomalyDetector(min_points=3)
    res = det.detect("latency", [10, 500])  # 500 is a spike but < min_points
    assert res["sufficientData"] is False
    assert res["pointCount"] == 2
    assert res["anomalyCount"] == 0
    assert res["worstSeverity"] == "NONE"
    assert all(p["isAnomaly"] is False for p in res["points"])


# --- robust z-score detection ----------------------------------------------


def test_clean_series_has_no_anomalies():
    det = AnomalyDetector()
    # Natural spread (MAD ~6.5); no point exceeds the LOW (2.0) threshold.
    res = det.detect("latency", [100, 110, 90, 105, 95, 100, 108, 92])
    assert res["sufficientData"] is True
    assert res["anomalyCount"] == 0
    assert res["worstSeverity"] == "NONE"


def test_single_spike_detected_as_up():
    det = AnomalyDetector()
    series = [100, 101, 99, 100, 102, 98, 100, 900]
    res = det.detect("latency", series)
    assert res["anomalyCount"] >= 1
    worst = res["anomalies"][0]
    assert worst["index"] == 7
    assert worst["direction"] == "UP"
    assert worst["severity"] in ("MEDIUM", "HIGH", "CRITICAL")
    assert res["worstSeverity"] == worst["severity"]


def test_downward_dip_detected_as_down():
    det = AnomalyDetector()
    series = [100, 101, 99, 100, 102, 98, 100, -500]
    res = det.detect("balance", series)
    worst = res["anomalies"][0]
    assert worst["index"] == 7
    assert worst["direction"] == "DOWN"
    assert worst["score"] < 0


def test_constant_series_no_anomalies():
    det = AnomalyDetector()
    res = det.detect("flat", [50, 50, 50, 50, 50])
    assert res["anomalyCount"] == 0
    assert res["baseline"]["scaledMad"] == 0.0
    assert all(p["score"] == 0.0 for p in res["points"])


def test_mostly_constant_with_one_outlier_uses_mad_fallback():
    # MAD is 0 (majority identical) -> mean-abs-dev fallback still flags outlier.
    det = AnomalyDetector()
    res = det.detect("m", [10, 10, 10, 10, 10, 10, 10, 80])
    assert res["anomalyCount"] == 1
    assert res["anomalies"][0]["index"] == 7


# --- anomaly roster ordering ------------------------------------------------


def test_anomalies_sorted_by_severity_then_deviation():
    det = AnomalyDetector()
    series = [100, 101, 99, 100, 300, 100, 99, 900]
    res = det.detect("m", series)
    ranks = [ANOMALY_SEVERITIES.index(a["severity"]) for a in res["anomalies"]]
    # Non-increasing severity rank.
    assert ranks == sorted(ranks, reverse=True)
    # Within equal severity, larger absScore first.
    for i in range(len(res["anomalies"]) - 1):
        a, b = res["anomalies"][i], res["anomalies"][i + 1]
        if a["severity"] == b["severity"]:
            assert a["absScore"] >= b["absScore"]


# --- determinism ------------------------------------------------------------


def test_deterministic_output():
    det = AnomalyDetector()
    series = [100, 101, 99, 100, 102, 98, 100, 900, 100, 250]
    r1 = det.detect("m", series)
    r2 = det.detect("m", series)
    # Strip volatile timestamp.
    r1.pop("generatedAt")
    r2.pop("generatedAt")
    assert r1 == r2


# --- ewma method ------------------------------------------------------------


def test_ewma_detects_level_shift():
    det = AnomalyDetector()
    # Stable ~100 then jumps to a new level ~400.
    series = [100, 101, 99, 100, 102, 400, 401, 399, 400]
    res = det.detect("m", series, method="ewma")
    assert res["method"] == "ewma"
    # The jump point (index 5) should be the/an anomaly.
    assert any(a["index"] == 5 for a in res["anomalies"])


def test_ewma_first_point_zero_score():
    det = AnomalyDetector()
    res = det.detect("m", [100, 101, 99, 100], method="ewma")
    assert res["points"][0]["score"] == 0.0


# --- dict points with metadata ---------------------------------------------


def test_dict_points_preserve_metadata():
    det = AnomalyDetector()
    points = [
        {"value": 100, "timestamp": "t0", "label": "a"},
        {"value": 101, "timestamp": "t1"},
        {"value": 99, "timestamp": "t2"},
        {"value": 900, "timestamp": "t3", "label": "spike"},
    ]
    res = det.detect("latency", points)
    spike = next(p for p in res["points"] if p["index"] == 3)
    assert spike["timestamp"] == "t3"
    assert spike["label"] == "spike"
    assert spike["isAnomaly"] is True


def test_methods_and_severities_exposed():
    assert "robust_z" in ANOMALY_METHODS
    assert "ewma" in ANOMALY_METHODS
    assert ANOMALY_SEVERITIES[0] == "NONE"
    assert ANOMALY_SEVERITIES[-1] == "CRITICAL"
