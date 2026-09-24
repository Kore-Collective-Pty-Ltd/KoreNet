"""tenant-platform — domain unit tests (event-sourced Tenant aggregate)."""

from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

import pytest  # noqa: E402

import domain  # noqa: E402
from domain import IsolationModel, PlanTier, Tenant, TenantError, TenantStatus  # noqa: E402

CID = "test-correlation"


def _register(**over) -> Tenant:
    kw = dict(slug="acme-bank", display_name="Acme Bank", owner_kore_id="kore:owner",
              correlation_id=CID)
    kw.update(over)
    t, _ = Tenant.register(**kw)
    return t


def test_register_defaults_starter_quotas_and_pending():
    t = _register()
    assert t.status is TenantStatus.PENDING
    assert t.plan is PlanTier.STARTER
    assert t.isolation is IsolationModel.POOL
    assert t.quotas == domain._PLAN_QUOTAS[PlanTier.STARTER]
    assert t.version == 1


@pytest.mark.parametrize("bad", ["", "a", "-lead", "trail-", "UPPER", "has space", "x" * 60])
def test_register_rejects_bad_slug(bad):
    with pytest.raises(TenantError):
        _register(slug=bad)


def test_register_rejects_bad_plan_isolation_residency():
    with pytest.raises(TenantError):
        _register(plan="platinum")
    with pytest.raises(TenantError):
        _register(isolation="teleport")
    with pytest.raises(TenantError):
        _register(residency="mars-central")


def test_activate_only_from_pending():
    t = _register()
    t.activate(correlation_id=CID)
    assert t.status is TenantStatus.ACTIVE
    with pytest.raises(TenantError):
        t.activate(correlation_id=CID)


def test_change_plan_updates_quotas():
    t = _register()
    t.activate(correlation_id=CID)
    t.change_plan(plan="sovereign", correlation_id=CID)
    assert t.plan is PlanTier.SOVEREIGN
    assert t.quotas == domain._PLAN_QUOTAS[PlanTier.SOVEREIGN]


def test_set_quota_rejects_float_bool_and_negative():
    t = _register()
    for bad in ({"users": 1.5}, {"users": True}, {"users": -1}):
        with pytest.raises(TenantError):
            t.set_quota(quotas=bad, correlation_id=CID)
    t.set_quota(quotas={"users": 42}, correlation_id=CID)
    assert t.quotas["users"] == 42


def test_toggle_feature_and_requires_name():
    t = _register()
    t.toggle_feature(feature="swift-bridge", enabled=True, correlation_id=CID)
    assert t.features["swift-bridge"] is True
    with pytest.raises(TenantError):
        t.toggle_feature(feature="  ", enabled=True, correlation_id=CID)


def test_set_residency_valid_and_invalid():
    t = _register()
    t.set_residency(residency="za-north", correlation_id=CID)
    assert t.residency == "za-north"
    with pytest.raises(TenantError):
        t.set_residency(residency="atlantis", correlation_id=CID)


def test_suspend_reactivate_cycle():
    t = _register()
    t.activate(correlation_id=CID)
    t.suspend(reason="billing", correlation_id=CID)
    assert t.status is TenantStatus.SUSPENDED
    with pytest.raises(TenantError):
        t.change_plan(plan="growth", correlation_id=CID)  # not live
    t.reactivate(correlation_id=CID)
    assert t.status is TenantStatus.ACTIVE


def test_reactivate_only_from_suspended():
    t = _register()
    t.activate(correlation_id=CID)
    with pytest.raises(TenantError):
        t.reactivate(correlation_id=CID)


def test_deactivate_is_terminal():
    t = _register()
    t.activate(correlation_id=CID)
    t.deactivate(reason="offboarded", correlation_id=CID)
    assert t.status is TenantStatus.DEACTIVATED
    with pytest.raises(TenantError):
        t.deactivate(reason="again", correlation_id=CID)
    with pytest.raises(TenantError):
        t.set_residency(residency="eu-west", correlation_id=CID)


def test_propose_provisioning_is_propose_only_and_gated():
    t = _register(isolation="silo")
    t.activate(correlation_id=CID)
    evt = t.propose_provisioning(runbook_id="RB-TENANT-PROVISION-001", correlation_id=CID)
    assert evt.runbook_id == "RB-TENANT-PROVISION-001"
    assert evt.plan["namespace"] == "tenant-acme-bank"
    assert evt.plan["isolation"] == "silo"
    assert t.provisioning_runbook == "RB-TENANT-PROVISION-001"
    # deactivated tenants cannot be provisioned
    t.deactivate(reason="x", correlation_id=CID)
    with pytest.raises(TenantError):
        t.propose_provisioning(runbook_id="RB-TENANT-PROVISION-001", correlation_id=CID)


def test_rehydrate_from_event_stream_matches_live_aggregate():
    t = _register()
    events = []
    t2, reg = Tenant.register(slug="rehydrate-co", display_name="Rehydrate Co",
                              owner_kore_id="kore:o", correlation_id=CID)
    events.append(reg)
    events.append(t2.activate(correlation_id=CID))
    events.append(t2.change_plan(plan="enterprise", correlation_id=CID))
    events.append(t2.toggle_feature(feature="ncd", enabled=True, correlation_id=CID))
    rebuilt = Tenant.rehydrate(t2.aggregate_id, events)
    assert rebuilt.snapshot() == t2.snapshot()


def test_event_envelope_shape():
    t, reg = Tenant.register(slug="env-co", display_name="Env Co",
                             owner_kore_id="kore:o", correlation_id=CID)
    env = reg.envelope()
    assert env["eventType"] == "korenet.tenant.tenant_registered.v1"
    assert env["source"] == "tenant-platform"
    assert env["correlationId"] == CID
    assert env["payload"]["slug"] == "env-co"
