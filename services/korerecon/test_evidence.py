from copy import deepcopy
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from decimal import localcontext

import pytest

from evidence import ReconciliationRecord, ReconciliationRequest, SourceSnapshot, compare_snapshots
from matching import ReconError, reconcile
from money import Money


def request(internal=None, external=None):
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    end = start + timedelta(days=1)
    source = SourceSnapshot("tenant", "entity", "source", "internal-record", start, end,
                            end, True, "USD", (ReconciliationRecord("i1", "key", "10.00"),))
    return ReconciliationRequest("correlation", "cause", "tenant", "entity", "USD", end,
                                 "0.01", "policy-v1",
                                 replace(source, records=internal) if internal is not None else source,
                                 replace(source, source_system="other", evidence_reference="external-record",
                                         records=external if external is not None else (ReconciliationRecord("e1", "key", "10.00"),)))


@pytest.mark.parametrize("internal,external", [
    (("i1", "key", "10.00"), ("e1", "key", "10.00")),
    (("i1", "key", "10.00"), ("e1", "key", "10.01")),
    (("i1", "key", "10.00"), ("e1", "key", "10.02")),
    (("i1", "key", "-10.00"), ("e1", "different", "-10.00")),
])
def test_adapter_preserves_complete_matching_result(internal, external):
    comparison = request((ReconciliationRecord(*internal),), (ReconciliationRecord(*external),))
    before = deepcopy(comparison)
    actual = compare_snapshots(comparison)
    def record(values):
        return {"id": values[0], "key": values[1], "amount": Money.of(values[2], "USD")}
    expected = reconcile([record(internal)], [record(external)], Money.of("0.01", "USD"), "USD")
    assert actual["result"] == expected
    assert comparison == before
    assert actual["provenance"] == "caller-supplied-unverified"
    for field in ("sourceAuthenticityVerified", "sourceCompletenessVerified", "tolerancePolicyVerified", "settlementVerified"):
        assert actual[field] is False
    assert actual["correlationId"] == comparison.correlation_id


@pytest.mark.parametrize("side", ["internal", "external"])
@pytest.mark.parametrize("change", [
    {"complete": False}, {"complete": 1}, {"organization_id": "different"},
    {"entity_id": "different"}, {"currency": "EUR"}, {"source_system": ""},
    {"evidence_reference": ""}, {"observed_at_utc": datetime(2025, 1, 1, tzinfo=timezone.utc)},
    {"observed_at_utc": datetime(2027, 1, 1, tzinfo=timezone.utc)},
    {"window_start_utc": datetime(2026, 1, 1)}, {"records": []},
])
def test_invalid_source_context_fails_closed(side, change):
    comparison = request()
    comparison = replace(comparison, **{side: replace(getattr(comparison, side), **change)})
    with pytest.raises(ReconError):
        compare_snapshots(comparison)


def test_same_evidence_and_different_windows_are_rejected():
    comparison = request()
    with pytest.raises(ReconError, match="Distinct"):
        compare_snapshots(replace(comparison, external=replace(comparison.external, evidence_reference="internal-record")))
    with pytest.raises(ReconError, match="windows must match"):
        compare_snapshots(replace(comparison, external=replace(comparison.external,
            window_start_utc=comparison.external.window_start_utc - timedelta(days=1))))


@pytest.mark.parametrize("amount", [1.0, "NaN", "Infinity", "1e2", " 1.00", "0.001", "9" * 129])
def test_invalid_or_excessive_amounts_are_not_coerced(amount):
    with pytest.raises(ReconError):
        compare_snapshots(request((ReconciliationRecord("i", "key", amount),)))


def test_duplicates_empty_and_missing_side_follow_matcher_contract():
    duplicate = ReconciliationRecord("duplicate", "key", "1.00")
    with pytest.raises(ReconError, match="duplicate"):
        compare_snapshots(request((duplicate, duplicate)))
    with pytest.raises(ReconError, match="both inputs are empty"):
        compare_snapshots(request((), ()))
    assert compare_snapshots(request(external=()))["result"]["breaks"][0]["reason"] == "MISSING_IN_EXTERNAL"
    assert compare_snapshots(request(internal=()))["result"]["breaks"][0]["reason"] == "MISSING_IN_INTERNAL"


def test_large_amounts_and_permutations_preserve_results_at_low_precision():
    internal = (ReconciliationRecord("i2", "K", "1.00"), ReconciliationRecord("i1", "K", "9" * 90 + ".00"))
    external = (ReconciliationRecord("e2", "K", "1.00"), ReconciliationRecord("e1", "K", "9" * 90 + ".00"))
    with localcontext() as context:
        context.prec = 2
        expected = compare_snapshots(request(internal, external))
        assert expected == compare_snapshots(request(tuple(reversed(internal)), tuple(reversed(external))))
        assert expected["result"]["summary"]["matchedTotal"]["amount"] == "1" + "0" * 90 + ".00"