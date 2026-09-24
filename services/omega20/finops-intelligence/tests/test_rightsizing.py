"""Tests for rightsizing and idle-resource analysis."""

from __future__ import annotations

from decimal import Decimal

from fin.models import RightsizeAction
from fin.rightsizing import analyze_rightsizing


def test_deallocate_idle(settings, resources):
    recs, idle = analyze_rightsizing(resources, settings)
    by_id = {r.resource_id: r for r in recs}
    assert by_id["vm-idle"].action == RightsizeAction.DEALLOCATE
    # Full monthly cost reclaimed.
    assert by_id["vm-idle"].est_monthly_saving == Decimal("200.00")


def test_downsize_low_util(settings, resources):
    recs, _ = analyze_rightsizing(resources, settings)
    by_id = {r.resource_id: r for r in recs}
    assert by_id["vm-low"].action == RightsizeAction.DOWNSIZE
    # ~50% of monthly cost.
    assert by_id["vm-low"].est_monthly_saving == Decimal("200.00")


def test_healthy_kept(settings, resources):
    recs, _ = analyze_rightsizing(resources, settings)
    ids = {r.resource_id for r in recs}
    assert "vm-busy" not in ids  # KEEP is not surfaced as a recommendation


def test_idle_resource_surfaced(settings, resources):
    _, idle = analyze_rightsizing(resources, settings)
    ids = {i.resource_id for i in idle}
    assert "vm-idle" in ids
    idle_res = next(i for i in idle if i.resource_id == "vm-idle")
    assert idle_res.idle_fraction >= 0.95
    assert idle_res.est_monthly_waste > 0


def test_min_saving_threshold(settings):
    from fin.models import ResourceUsage

    # $2/mo saving is below the $5 default threshold -> not surfaced.
    r = ResourceUsage(
        resourceId="tiny",
        sku="B1s",
        monthlyCost=Decimal("4"),
        cpuUtilP95=0.1,
        memUtilP95=0.1,
        idleHours=0,
        hoursInMonth=730,
    )
    recs, _ = analyze_rightsizing([r], settings)
    assert recs == []


def test_recs_sorted_by_saving(settings, resources):
    recs, _ = analyze_rightsizing(resources, settings)
    savings = [r.est_monthly_saving for r in recs]
    assert savings == sorted(savings, reverse=True)
