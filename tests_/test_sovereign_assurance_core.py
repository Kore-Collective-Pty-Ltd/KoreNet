"""Wave 14 — assurance / observability cluster tests (#36, #37, #47)."""

from __future__ import annotations

import pytest

from korenet_infrastructure.sovereign_crypto_core import (
    Gen,
    Invariant,
    MetricKind,
    MetricsRegistry,
    ModelCheckerError,
    ObservabilityError,
    PropertyHarnessError,
    TransitionSystem,
    assert_invariants,
    assert_property,
    booleans,
    check_invariants,
    check_property,
    integers,
    lists,
    sampled_from,
)

# --------------------------------------------------------------------------- #
# #37 property / fuzz harness
# --------------------------------------------------------------------------- #


def test_property_passes_for_true_predicate():
    r = check_property(lambda x: x >= 0, integers(0, 1000), seed=1, max_cases=200)
    assert r.passed is True
    assert r.cases_run == 200
    assert r.counterexample is None


def test_property_finds_and_shrinks_counterexample():
    # Property "x < 50" fails for large values; shrink toward minimal failure 50.
    r = check_property(lambda x: x < 50, integers(0, 1000), seed=7, max_cases=500)
    assert r.passed is False
    assert r.shrunk_counterexample == 50


def test_property_determinism_same_seed_same_result():
    a = check_property(lambda x: x < 50, integers(0, 1000), seed=123, max_cases=300)
    b = check_property(lambda x: x < 50, integers(0, 1000), seed=123, max_cases=300)
    assert a.counterexample == b.counterexample
    assert a.shrunk_counterexample == b.shrunk_counterexample
    assert a.cases_run == b.cases_run


def test_property_raising_predicate_is_a_failure():
    def prop(x: int) -> bool:
        if x > 100:
            raise ValueError("boom")
        return True

    r = check_property(prop, integers(0, 1000), seed=3, max_cases=500)
    assert r.passed is False
    assert "ValueError" in (r.error or "")


def test_property_non_bool_return_fails_closed():
    with pytest.raises(PropertyHarnessError):
        check_property(lambda x: x, integers(0, 10), seed=1, max_cases=5)


def test_assert_property_raises_on_falsified():
    with pytest.raises(PropertyHarnessError):
        assert_property(lambda x: x < 5, integers(0, 1000), seed=2, max_cases=200)


def test_assert_property_returns_result_on_pass():
    r = assert_property(lambda x: True, integers(0, 10), seed=1, max_cases=10)
    assert r.passed is True


def test_lists_generator_shrinks_toward_shorter():
    # "sum of list < 10" — shrink should minimise list length/elements.
    r = check_property(
        lambda xs: sum(xs) < 10,
        lists(integers(0, 20), min_len=0, max_len=8),
        seed=9,
        max_cases=500,
    )
    assert r.passed is False
    assert sum(r.shrunk_counterexample) >= 10
    # Minimal failing list should be a single element >= 10.
    assert len(r.shrunk_counterexample) == 1


def test_booleans_generator_shrinks_to_false():
    r = check_property(lambda b: b is False, booleans(), seed=5, max_cases=200)
    assert r.passed is False
    assert r.shrunk_counterexample is True


def test_sampled_from_shrinks_to_earliest():
    r = check_property(
        lambda v: v == "a", sampled_from(["a", "b", "c"]), seed=4, max_cases=200
    )
    assert r.passed is False
    # earliest failing option is "b"
    assert r.shrunk_counterexample == "b"


def test_integers_invalid_bounds_fail_closed():
    with pytest.raises(PropertyHarnessError):
        integers(10, 5)


def test_sampled_from_empty_fails_closed():
    with pytest.raises(PropertyHarnessError):
        sampled_from([])


def test_check_property_bad_seed_and_bounds_fail_closed():
    with pytest.raises(PropertyHarnessError):
        check_property(lambda x: True, integers(0, 1), seed=1, max_cases=0)
    with pytest.raises(PropertyHarnessError):
        check_property(lambda x: True, integers(0, 1), seed=True, max_cases=1)
    with pytest.raises(PropertyHarnessError):
        check_property(lambda x: True, "not a gen", seed=1, max_cases=1)


# --------------------------------------------------------------------------- #
# #36 bounded model checker
# --------------------------------------------------------------------------- #


def _counter_system(bound: int, cap: int) -> TransitionSystem:
    """A counter 0..bound; invariant asserts value <= cap."""

    def transition(s: int):
        return [s + 1] if s < bound else []

    return TransitionSystem(
        initial_states=(0,),
        transition=transition,
        invariants=(Invariant("within_cap", lambda s: s <= cap),),
    )


def test_model_checker_proves_holding_invariant():
    r = check_invariants(_counter_system(bound=5, cap=10))
    assert r.holds is True
    assert r.exhaustive is True
    assert r.states_explored == 6  # 0..5


def test_model_checker_finds_violation_with_trace():
    r = check_invariants(_counter_system(bound=5, cap=3))
    assert r.holds is False
    assert r.exhaustive is True
    assert r.violated_invariant == "within_cap"
    # trace goes 0 -> 1 -> 2 -> 3 -> 4 (first > 3)
    assert r.counterexample_trace[0] == 0
    assert r.counterexample_trace[-1] == 4


def test_model_checker_initial_state_violation():
    sys = TransitionSystem(
        initial_states=(100,),
        transition=lambda s: [],
        invariants=(Invariant("small", lambda s: s < 10),),
    )
    r = check_invariants(sys)
    assert r.holds is False
    assert r.counterexample_trace == (100,)


def test_model_checker_max_states_fails_closed():
    # Unbounded counter, tiny state budget -> cannot certify.
    sys = TransitionSystem(
        initial_states=(0,),
        transition=lambda s: [s + 1],
        invariants=(Invariant("always_true", lambda s: True),),
    )
    r = check_invariants(sys, max_states=5)
    assert r.holds is False
    assert r.exhaustive is False


def test_model_checker_max_depth_fails_closed():
    sys = TransitionSystem(
        initial_states=(0,),
        transition=lambda s: [s + 1],
        invariants=(Invariant("always_true", lambda s: True),),
    )
    r = check_invariants(sys, max_depth=3, max_states=1000)
    assert r.holds is False
    assert r.exhaustive is False


def test_model_checker_raising_invariant_is_violation():
    def bad(s: int) -> bool:
        if s == 3:
            raise RuntimeError("kaboom")
        return True

    sys = TransitionSystem(
        initial_states=(0,),
        transition=lambda s: [s + 1] if s < 5 else [],
        invariants=(Invariant("bad", bad),),
    )
    r = check_invariants(sys)
    assert r.holds is False
    assert "raised" in (r.violated_invariant or "")


def test_model_checker_cycle_terminates():
    # a <-> b cycle; must not loop forever thanks to visited set.
    def transition(s: str):
        return ["b"] if s == "a" else ["a"]

    sys = TransitionSystem(
        initial_states=("a",),
        transition=transition,
        invariants=(Invariant("is_letter", lambda s: s in ("a", "b")),),
    )
    r = check_invariants(sys)
    assert r.holds is True
    assert r.states_explored == 2


def test_model_checker_transition_raise_fails_closed():
    def transition(s: int):
        raise ValueError("no successors")

    sys = TransitionSystem(
        initial_states=(0,),
        transition=transition,
        invariants=(Invariant("t", lambda s: True),),
    )
    with pytest.raises(ModelCheckerError):
        check_invariants(sys)


def test_model_checker_non_hashable_state_fails_closed():
    sys = TransitionSystem(
        initial_states=([1, 2],),  # list is unhashable
        transition=lambda s: [],
        invariants=(Invariant("t", lambda s: True),),
    )
    with pytest.raises(ModelCheckerError):
        check_invariants(sys)


def test_transition_system_validation_fails_closed():
    with pytest.raises(ModelCheckerError):
        TransitionSystem(
            initial_states=(),
            transition=lambda s: [],
            invariants=(Invariant("t", lambda s: True),),
        )
    with pytest.raises(ModelCheckerError):
        TransitionSystem(
            initial_states=(0,),
            transition=lambda s: [],
            invariants=(),
        )


def test_assert_invariants_raises_on_violation():
    with pytest.raises(ModelCheckerError):
        assert_invariants(_counter_system(bound=5, cap=2))


def test_assert_invariants_raises_when_bound_exhausted():
    sys = TransitionSystem(
        initial_states=(0,),
        transition=lambda s: [s + 1],
        invariants=(Invariant("t", lambda s: True),),
    )
    with pytest.raises(ModelCheckerError):
        assert_invariants(sys, max_states=3)


def test_assert_invariants_passes_when_proven():
    r = assert_invariants(_counter_system(bound=4, cap=100))
    assert r.holds is True


# --------------------------------------------------------------------------- #
# #47 observability metrics
# --------------------------------------------------------------------------- #


def test_counter_registration_and_increment():
    reg = MetricsRegistry()
    reg.register_counter("payments_total", "count of payments")
    reg.inc_counter("payments_total")
    reg.inc_counter("payments_total", 4)
    assert reg.counter_value("payments_total") == 5


def test_counter_negative_increment_fails_closed():
    reg = MetricsRegistry()
    reg.register_counter("c")
    with pytest.raises(ObservabilityError):
        reg.inc_counter("c", -1)


def test_unknown_counter_fails_closed():
    reg = MetricsRegistry()
    with pytest.raises(ObservabilityError):
        reg.inc_counter("nope")
    with pytest.raises(ObservabilityError):
        reg.counter_value("nope")


def test_duplicate_registration_fails_closed():
    reg = MetricsRegistry()
    reg.register_counter("dup")
    with pytest.raises(ObservabilityError):
        reg.register_counter("dup")
    with pytest.raises(ObservabilityError):
        reg.register_gauge("dup")


def test_gauge_set_inc_dec():
    reg = MetricsRegistry()
    reg.register_gauge("inflight")
    reg.set_gauge("inflight", 10)
    reg.inc_gauge("inflight", 5)
    reg.dec_gauge("inflight", 3)
    assert reg.gauge_value("inflight") == 12


def test_unknown_gauge_fails_closed():
    reg = MetricsRegistry()
    with pytest.raises(ObservabilityError):
        reg.set_gauge("x", 1)


def test_histogram_cumulative_buckets():
    reg = MetricsRegistry()
    reg.register_histogram("latency_ms", bounds=(10, 100, 1000))
    for v in (5, 50, 50, 500, 5000):
        reg.observe_histogram("latency_ms", v)
    snap = {s.name: s for s in reg.snapshot()}["latency_ms"]
    assert snap.kind is MetricKind.HISTOGRAM
    assert snap.sample_count == 5
    assert snap.sample_sum == 5 + 50 + 50 + 500 + 5000
    buckets = dict(snap.buckets)
    # le<=10: {5} -> 1 ; le<=100: +{50,50} -> 3 ; le<=1000: +{500} -> 4 ; +Inf -> 5
    assert buckets["10"] == 1
    assert buckets["100"] == 3
    assert buckets["1000"] == 4
    assert buckets["+Inf"] == 5


def test_histogram_requires_bounds_fail_closed():
    reg = MetricsRegistry()
    with pytest.raises(ObservabilityError):
        reg.register_histogram("h", bounds=())


def test_histogram_bounds_must_increase():
    reg = MetricsRegistry()
    with pytest.raises(ObservabilityError):
        reg.register_histogram("h", bounds=(100, 100))
    with pytest.raises(ObservabilityError):
        reg.register_histogram("h2", bounds=(100, 10))


def test_unknown_histogram_fails_closed():
    reg = MetricsRegistry()
    with pytest.raises(ObservabilityError):
        reg.observe_histogram("nope", 1)


def test_snapshot_is_deterministically_ordered():
    reg = MetricsRegistry()
    reg.register_gauge("z_gauge")
    reg.register_counter("b_counter")
    reg.register_counter("a_counter")
    reg.inc_counter("a_counter", 2)
    snap = reg.snapshot()
    # sorted by (kind, name): COUNTER before GAUGE, names ascending
    names = [(s.kind.value, s.name) for s in snap]
    assert names == sorted(names)
    assert names[0] == ("COUNTER", "a_counter")


def test_registry_to_dict_shape():
    reg = MetricsRegistry()
    reg.register_counter("c")
    reg.inc_counter("c", 3)
    reg.register_histogram("h", bounds=(1, 2))
    reg.observe_histogram("h", 1)
    d = reg.to_dict()
    assert "metrics" in d
    c = next(m for m in d["metrics"] if m["name"] == "c")
    assert c["kind"] == "COUNTER" and c["value"] == 3
    h = next(m for m in d["metrics"] if m["name"] == "h")
    assert h["kind"] == "HISTOGRAM"
    assert h["count"] == 1 and h["sum"] == 1
    assert {b["le"] for b in h["buckets"]} == {"1", "2", "+Inf"}


def test_metric_name_required_fail_closed():
    reg = MetricsRegistry()
    with pytest.raises(ObservabilityError):
        reg.register_counter("")
