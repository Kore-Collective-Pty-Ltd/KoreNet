"""Tests for the cross-metric correlation analysis engine (capability #28)."""

from __future__ import annotations

import copy

import pytest

from correlation import (
    CORRELATION_DIRECTIONS,
    CORRELATION_METHODS,
    CORRELATION_STRENGTHS,
    CorrelationAnalyzer,
    CorrelationError,
)


# -- construction / config validation -------------------------------------


def test_default_construction_ok():
    assert isinstance(CorrelationAnalyzer(), CorrelationAnalyzer)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"weak": 0.0},
        {"weak": 1.0},
        {"moderate": -0.1},
        {"very_strong": 1.5},
    ],
)
def test_rejects_out_of_range_thresholds(kwargs):
    with pytest.raises(CorrelationError):
        CorrelationAnalyzer(**kwargs)


def test_rejects_non_increasing_thresholds():
    with pytest.raises(CorrelationError):
        CorrelationAnalyzer(weak=0.5, moderate=0.5)


@pytest.mark.parametrize("bad", [1, 0, -3])
def test_rejects_bad_min_points(bad):
    with pytest.raises(CorrelationError):
        CorrelationAnalyzer(min_points=bad)


def test_rejects_bool_min_points():
    with pytest.raises(CorrelationError):
        CorrelationAnalyzer(min_points=True)


# -- fail-closed input validation -----------------------------------------


def test_requires_two_series():
    with pytest.raises(CorrelationError):
        CorrelationAnalyzer().analyze({"a": [1, 2, 3]})


def test_rejects_unequal_lengths():
    with pytest.raises(CorrelationError):
        CorrelationAnalyzer().analyze({"a": [1, 2, 3], "b": [1, 2]})


def test_rejects_empty_series():
    with pytest.raises(CorrelationError):
        CorrelationAnalyzer().analyze({"a": [], "b": []})


def test_rejects_bad_method():
    with pytest.raises(CorrelationError):
        CorrelationAnalyzer().analyze({"a": [1, 2, 3], "b": [3, 2, 1]}, method="kendall")


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), True])
def test_rejects_non_finite_or_bool_value(bad):
    with pytest.raises(CorrelationError):
        CorrelationAnalyzer().analyze({"a": [1, 2, bad], "b": [3, 2, 1]})


def test_rejects_blank_series_name():
    with pytest.raises(CorrelationError):
        CorrelationAnalyzer().analyze({"a": [1, 2, 3], "  ": [3, 2, 1]})


def test_rejects_dict_point_missing_value():
    with pytest.raises(CorrelationError):
        CorrelationAnalyzer().analyze(
            {"a": [{"value": 1}, {"ts": 2}, {"value": 3}], "b": [1, 2, 3]}
        )


def test_rejects_non_mapping_series():
    with pytest.raises(CorrelationError):
        CorrelationAnalyzer().analyze([[1, 2, 3], [3, 2, 1]])


# -- insufficient data (fail-safe) ----------------------------------------


def test_insufficient_data_flagged():
    report = CorrelationAnalyzer(min_points=4).analyze({"a": [1, 2, 3], "b": [3, 2, 1]})
    assert report["sufficientData"] is False
    assert report["pairs"] == []
    assert report["strongestPair"] is None
    assert report["maxAbsCoefficient"] == 0.0
    assert report["seriesCount"] == 2


# -- pearson --------------------------------------------------------------


def test_perfect_positive_pearson():
    report = CorrelationAnalyzer().analyze(
        {"x": [1, 2, 3, 4, 5], "y": [2, 4, 6, 8, 10]}
    )
    assert report["method"] == "pearson"
    pair = report["pairs"][0]
    assert pair["coefficient"] == 1.0
    assert pair["strength"] == "VERY_STRONG"
    assert pair["direction"] == "POSITIVE"
    assert pair["defined"] is True
    assert report["strongestPair"]["coefficient"] == 1.0


def test_perfect_negative_pearson():
    report = CorrelationAnalyzer().analyze(
        {"x": [1, 2, 3, 4, 5], "y": [10, 8, 6, 4, 2]}
    )
    pair = report["pairs"][0]
    assert pair["coefficient"] == -1.0
    assert pair["direction"] == "NEGATIVE"
    assert pair["strength"] == "VERY_STRONG"


def test_uncorrelated_is_weak_or_none():
    # y deviations orthogonal to x deviations -> exactly zero covariance.
    report = CorrelationAnalyzer().analyze(
        {"x": [1, 2, 3, 4], "y": [1, 2, 2, 1]}
    )
    pair = report["pairs"][0]
    assert pair["coefficient"] == 0.0
    assert pair["strength"] == "NONE"
    assert pair["direction"] == "NONE"


def test_constant_series_yields_undefined():
    report = CorrelationAnalyzer().analyze(
        {"flat": [5, 5, 5, 5], "y": [1, 2, 3, 4]}
    )
    pair = report["pairs"][0]
    assert pair["defined"] is False
    assert pair["coefficient"] is None
    assert pair["strength"] == "NONE"
    # An undefined pair is excluded from the roster / strongest.
    assert report["strongestPair"] is None


# -- spearman -------------------------------------------------------------


def test_spearman_perfect_monotonic_nonlinear():
    # y = x**3 is perfectly monotonic but non-linear; Spearman = 1.0.
    report = CorrelationAnalyzer().analyze(
        {"x": [1, 2, 3, 4, 5], "y": [1, 8, 27, 64, 125]}, method="spearman"
    )
    assert report["method"] == "spearman"
    pair = report["pairs"][0]
    assert pair["coefficient"] == 1.0
    assert pair["strength"] == "VERY_STRONG"


def test_spearman_handles_ties():
    report = CorrelationAnalyzer().analyze(
        {"x": [1, 2, 2, 3], "y": [1, 2, 2, 3]}, method="spearman"
    )
    pair = report["pairs"][0]
    assert pair["coefficient"] == 1.0


# -- roster ordering & multi-series ---------------------------------------


def test_roster_sorted_by_abs_coefficient_desc():
    report = CorrelationAnalyzer().analyze(
        {
            "a": [1, 2, 3, 4, 5],
            "b": [2, 4, 6, 8, 10],   # perfectly correlated with a
            "c": [5, 3, 4, 1, 2],    # weakly related
        }
    )
    roster = report["roster"]
    abs_vals = [p["absCoefficient"] for p in roster]
    assert abs_vals == sorted(abs_vals, reverse=True)
    # Three series -> three unordered pairs.
    assert len(report["pairs"]) == 3
    top = report["strongestPair"]
    assert {top["a"], top["b"]} == {"a", "b"}


def test_pairs_sorted_by_name():
    report = CorrelationAnalyzer().analyze(
        {"zebra": [1, 2, 3], "alpha": [3, 2, 1], "mid": [1, 3, 2]}
    )
    assert report["series"] == ["alpha", "mid", "zebra"]
    first = report["pairs"][0]
    assert (first["a"], first["b"]) == ("alpha", "mid")


# -- determinism, metadata, constants -------------------------------------


def test_determinism_ignoring_generatedat():
    data = {"x": [1, 2, 3, 4], "y": [4, 3, 2, 1]}
    a = CorrelationAnalyzer().analyze(data)
    b = CorrelationAnalyzer().analyze(data)
    a.pop("generatedAt")
    b.pop("generatedAt")
    assert a == b


def test_dict_points_accepted():
    report = CorrelationAnalyzer().analyze(
        {
            "x": [{"value": 1}, {"value": 2}, {"value": 3}],
            "y": [{"value": 2}, {"value": 4}, {"value": 6}],
        }
    )
    assert report["pairs"][0]["coefficient"] == 1.0


def test_input_not_mutated():
    data = {"x": [1, 2, 3], "y": [3, 2, 1]}
    snapshot = copy.deepcopy(data)
    CorrelationAnalyzer().analyze(data)
    assert data == snapshot


def test_exposed_constants():
    assert CORRELATION_METHODS == ("pearson", "spearman")
    assert CORRELATION_STRENGTHS == ("NONE", "WEAK", "MODERATE", "STRONG", "VERY_STRONG")
    assert set(CORRELATION_DIRECTIONS) == {"POSITIVE", "NEGATIVE", "NONE"}
