"""Tests for the Wave 15 reference cluster: #48 drift-response policy engine
and #50 golden-path guarded inference gateway."""

from __future__ import annotations

import pytest

from korenet_infrastructure.sovereign_crypto_core import (
    DriftDecision,
    DriftPolicy,
    DriftResponseBand,
    DriftResponseEngine,
    DriftResponseError,
    GatewayVerdict,
    GoldenPathError,
    GuardedInferenceGateway,
    MetricsRegistry,
    ResponseAction,
    default_drift_policy,
)

# --------------------------------------------------------------------------- #
# #48 drift_response — DriftBand / DriftPolicy validation
# --------------------------------------------------------------------------- #


def test_drift_band_requires_name():
    with pytest.raises(DriftResponseError):
        DriftResponseBand("", 0, 10, ResponseAction.MONITOR)


def test_drift_band_lower_must_not_exceed_upper():
    with pytest.raises(DriftResponseError):
        DriftResponseBand("bad", 100, 50, ResponseAction.MONITOR)


def test_drift_band_rejects_bool_bounds():
    with pytest.raises(DriftResponseError):
        DriftResponseBand("bad", True, 10, ResponseAction.MONITOR)  # type: ignore[arg-type]


def test_drift_band_rejects_non_action():
    with pytest.raises(DriftResponseError):
        DriftResponseBand("bad", 0, 10, "MONITOR")  # type: ignore[arg-type]


def test_policy_requires_at_least_one_band():
    with pytest.raises(DriftResponseError):
        DriftPolicy([])


def test_policy_must_start_at_zero():
    with pytest.raises(DriftResponseError):
        DriftPolicy([DriftResponseBand("a", 1, 10_000, ResponseAction.MONITOR)])


def test_policy_must_end_at_max():
    with pytest.raises(DriftResponseError):
        DriftPolicy([DriftResponseBand("a", 0, 9_999, ResponseAction.MONITOR)])


def test_policy_rejects_gap():
    with pytest.raises(DriftResponseError):
        DriftPolicy(
            [
                DriftResponseBand("a", 0, 4_999, ResponseAction.MONITOR),
                DriftResponseBand("b", 5_001, 10_000, ResponseAction.HALT),
            ]
        )


def test_policy_rejects_overlap():
    with pytest.raises(DriftResponseError):
        DriftPolicy(
            [
                DriftResponseBand("a", 0, 5_000, ResponseAction.MONITOR),
                DriftResponseBand("b", 5_000, 10_000, ResponseAction.HALT),
            ]
        )


def test_default_policy_tiles_range():
    policy = default_drift_policy()
    assert policy.bands[0].lower == 0
    assert policy.bands[-1].upper == 10_000
    assert len(policy.bands) == 5


def test_classify_returns_expected_band():
    policy = default_drift_policy()
    assert policy.classify(0).action is ResponseAction.MONITOR
    assert policy.classify(2_500).action is ResponseAction.THROTTLE
    assert policy.classify(10_000).action is ResponseAction.HALT


def test_classify_rejects_out_of_range():
    policy = default_drift_policy()
    with pytest.raises(DriftResponseError):
        policy.classify(10_001)
    with pytest.raises(DriftResponseError):
        policy.classify(-1)


def test_classify_rejects_bool_score():
    policy = default_drift_policy()
    with pytest.raises(DriftResponseError):
        policy.classify(True)  # type: ignore[arg-type]


def test_policy_to_dict_round_trip_shape():
    policy = default_drift_policy()
    d = policy.to_dict()
    assert len(d["bands"]) == 5
    assert d["bands"][0]["action"] == "MONITOR"


# --------------------------------------------------------------------------- #
# #48 drift_response — DriftResponseEngine hysteresis
# --------------------------------------------------------------------------- #


def test_engine_rejects_bad_dwell():
    with pytest.raises(DriftResponseError):
        DriftResponseEngine(default_drift_policy(), deescalation_dwell=0)
    with pytest.raises(DriftResponseError):
        DriftResponseEngine(default_drift_policy(), deescalation_dwell=True)  # type: ignore[arg-type]


def test_engine_rejects_non_policy():
    with pytest.raises(DriftResponseError):
        DriftResponseEngine("nope")  # type: ignore[arg-type]


def test_engine_escalates_immediately():
    eng = DriftResponseEngine(default_drift_policy(), deescalation_dwell=3)
    d = eng.observe(8_500)  # critical -> HALT
    assert d.effective_action is ResponseAction.HALT
    assert d.escalated is True
    assert eng.effective_action is ResponseAction.HALT


def test_engine_holds_until_dwell_earned():
    eng = DriftResponseEngine(default_drift_policy(), deescalation_dwell=3)
    eng.observe(8_500)  # HALT
    # Calmer readings but not yet enough consecutive to de-escalate.
    d1 = eng.observe(0)
    d2 = eng.observe(0)
    assert d1.effective_action is ResponseAction.HALT
    assert d1.held is True
    assert d2.effective_action is ResponseAction.HALT
    # Third consecutive calmer reading earns the de-escalation.
    d3 = eng.observe(0)
    assert d3.effective_action is ResponseAction.MONITOR
    assert d3.held is False


def test_engine_single_spike_resets_dwell():
    eng = DriftResponseEngine(default_drift_policy(), deescalation_dwell=3)
    eng.observe(8_500)  # HALT
    eng.observe(0)  # calmer 1
    eng.observe(0)  # calmer 2
    eng.observe(8_500)  # spike -> stays HALT, resets counter
    # Need a fresh run of 3 calmer observations again.
    assert eng.observe(0).effective_action is ResponseAction.HALT
    assert eng.observe(0).effective_action is ResponseAction.HALT
    assert eng.observe(0).effective_action is ResponseAction.MONITOR


def test_engine_steady_state_no_change():
    eng = DriftResponseEngine(default_drift_policy(), deescalation_dwell=2)
    eng.observe(2_500)  # THROTTLE
    d = eng.observe(2_800)  # still THROTTLE band
    assert d.effective_action is ResponseAction.THROTTLE
    assert d.escalated is False
    assert d.held is False


def test_engine_reset_returns_to_monitor():
    eng = DriftResponseEngine(default_drift_policy())
    eng.observe(9_000)
    eng.reset()
    assert eng.effective_action is ResponseAction.MONITOR
    snap = eng.snapshot()
    assert snap["effective_action"] == "MONITOR"
    assert snap["observation_index"] == 0


def test_engine_is_deterministic_across_instances():
    stream = [100, 2_500, 9_000, 0, 0, 4_500, 4_500, 0, 0, 0]
    a = DriftResponseEngine(default_drift_policy(), deescalation_dwell=3)
    b = DriftResponseEngine(default_drift_policy(), deescalation_dwell=3)
    da = [a.observe(s).to_dict() for s in stream]
    db = [b.observe(s).to_dict() for s in stream]
    assert da == db


def test_engine_fail_closed_on_bad_score():
    eng = DriftResponseEngine(default_drift_policy())
    with pytest.raises(DriftResponseError):
        eng.observe(20_000)


def test_decision_to_dict_shape():
    eng = DriftResponseEngine(default_drift_policy())
    d = eng.observe(2_500)
    assert isinstance(d, DriftDecision)
    keys = set(d.to_dict())
    assert {"score", "band", "raw_action", "effective_action", "escalated"} <= keys


# --------------------------------------------------------------------------- #
# #50 golden_path — GuardedInferenceGateway
# --------------------------------------------------------------------------- #


def test_gateway_requires_namespace():
    with pytest.raises(GoldenPathError):
        GuardedInferenceGateway(namespace="")


def test_gateway_admits_low_drift():
    gw = GuardedInferenceGateway()
    v = gw.guard("req-1", 100)
    assert isinstance(v, GatewayVerdict)
    assert v.admitted is True
    assert v.degraded is False
    assert v.posture is ResponseAction.MONITOR


def test_gateway_refuses_quarantine_and_above():
    gw = GuardedInferenceGateway()
    v = gw.guard("req-1", 7_000)  # severe -> QUARANTINE
    assert v.admitted is False
    assert v.posture is ResponseAction.QUARANTINE


def test_gateway_marks_degraded_admits():
    gw = GuardedInferenceGateway()
    v = gw.guard("req-1", 4_500)  # degraded band -> DEGRADE, still admitted
    assert v.admitted is True
    assert v.degraded is True


def test_gateway_requires_request_id():
    gw = GuardedInferenceGateway()
    with pytest.raises(GoldenPathError):
        gw.guard("", 100)


def test_gateway_fail_closed_on_bad_score():
    gw = GuardedInferenceGateway()
    with pytest.raises(DriftResponseError):
        gw.guard("req-1", 99_999)


def test_gateway_records_metrics():
    reg = MetricsRegistry()
    gw = GuardedInferenceGateway(namespace="infA", registry=reg)
    gw.guard("r1", 100)
    gw.guard("r2", 4_500)
    gw.guard("r3", 9_000)
    assert reg.counter_value("infA_requests_total") == 3
    assert reg.counter_value("infA_admitted_total") == 2
    assert reg.counter_value("infA_refused_total") == 1
    assert reg.counter_value("infA_degraded_total") == 1


def test_gateway_posture_ratchets_and_holds():
    gw = GuardedInferenceGateway(deescalation_dwell=3)
    gw.guard("r1", 9_000)  # HALT
    v = gw.guard("r2", 100)  # calmer but held
    assert v.posture is ResponseAction.HALT
    assert v.admitted is False  # HALT >= QUARANTINE floor


def test_gateway_duplicate_namespace_on_same_registry_fails():
    reg = MetricsRegistry()
    GuardedInferenceGateway(namespace="dup", registry=reg)
    with pytest.raises(Exception):
        GuardedInferenceGateway(namespace="dup", registry=reg)


def test_gateway_snapshot_is_deterministic():
    gw1 = GuardedInferenceGateway(namespace="s")
    gw2 = GuardedInferenceGateway(namespace="s")
    for s in (100, 4_500, 9_000, 0, 0, 0):
        gw1.guard("x", s)
        gw2.guard("x", s)
    assert gw1.snapshot() == gw2.snapshot()


def test_verdict_to_dict_shape():
    gw = GuardedInferenceGateway()
    v = gw.guard("req-1", 100)
    d = v.to_dict()
    assert d["request_id"] == "req-1"
    assert d["admitted"] is True
    assert "decision" in d
