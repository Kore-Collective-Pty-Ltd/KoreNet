"""Tests for feature engineering."""

from __future__ import annotations

from sie.features import (
    FEATURE_NAMES,
    FeatureContext,
    extract_features,
    feature_vector,
)


def test_feature_context_aggregates(snapshot):
    ctx = FeatureContext.from_snapshot(snapshot)
    assert ctx.total_pending == 4
    assert ctx.corridor_pending_counts["ZA-US"] == 2
    assert ctx.corridor_exception_counts["ZA-US"] == 3
    assert ctx.sla_target_minutes == 60.0


def test_extract_features_shape_and_ranges(snapshot):
    ctx = FeatureContext.from_snapshot(snapshot)
    item = snapshot.pending.items[1]  # S2 — old, retried, missing BIC
    feats = extract_features(item, ctx)
    assert set(feats.keys()) == set(FEATURE_NAMES)
    assert feats["missing_bic"] == 1.0
    assert feats["retry_pressure"] > 0
    assert -1.0 <= feats["sla_headroom"] <= 1.0
    vec = feature_vector(feats)
    assert len(vec) == len(FEATURE_NAMES)


def test_instant_rail_flag(snapshot):
    ctx = FeatureContext.from_snapshot(snapshot)
    sepa_instant = snapshot.pending.items[2]  # S3
    feats = extract_features(sepa_instant, ctx)
    assert feats["rail_is_instant"] == 1.0
