"""
GBCC (Global Broadcast Command Centre) & Sentinel endpoints.

Covers:
  - api/gbcc              GBCCController
  - api/gbcc/authority    GBCCOperationalAuthorityController
  - api/gbcc/ops          GBCCOpsDashboardController
  - api/v1/gbcc           GbccAuthorityController  (v1)
  - api/sentinel          SentinelController
  - sentinel/arm|state    Arming control plane surface
  - gbcc/arm|state        Arming control plane surface
  - governance/state      Composite governance
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

VERSION = "7.7.7"


class SovereignPayload(BaseModel):
    model_config = {"extra": "allow"}


def _ok(**kwargs: Any) -> Dict[str, Any]:
    return {
        "success": True,
        "status": "OK",
        "version": VERSION,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        **kwargs,
    }


_PROBE_SUFFIXES = {"health", "readiness", "metrics"}


async def _fail_closed(request: Request) -> None:
    """Router-level fail-closed gate for the entire GBCC/Sentinel surface.

    Every functional route in this module fabricated success - arming/kill-switch
    state (armed=True, killSwitchActive=False), GFO execution, LICK/UV auth, a
    tier-5 human gate, and money-movement control (fpa manual-credit, ledger
    override, force-withdrawal, spendability/destination-finality enforcement) -
    with no wired GBCC/Sentinel backend. That is a NO_SIMULATIONS/NO_FAKES
    violation on the safety-critical control plane.

    This module is currently disabled in main.py (traffic proxies to
    KoreNet.API); the gate is defence-in-depth so it can never fabricate
    control-plane success if re-enabled. Liveness/readiness/metrics probes are
    exempt so a future mount does not restart the pod.
    """
    if request.url.path.rsplit("/", 1)[-1] in _PROBE_SUFFIXES:
        return
    raise HTTPException(
        status_code=503,
        detail={
            "error": "gbcc_sentinel_backend_not_wired",
            "message": (
                "GBCC/Sentinel control-plane endpoints have no live backend. They "
                "will not fabricate arming, kill-switch, GFO, LICK/UV auth, human-"
                "gate, or money-movement success (fail-closed). Real GBCC/Sentinel "
                "traffic is served by KoreNet.API."
            ),
        },
    )


# ---------------------------------------------------------------------------
# GBCC — api/gbcc  (GBCCController)
# ---------------------------------------------------------------------------
gbcc_router = APIRouter(prefix="/api/gbcc", tags=["GBCC"])


@gbcc_router.post("/handover/activate")
async def gbcc_handover_activate(body: SovereignPayload):
    return _ok(handoverId=f"HO-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S%f')}", handoverActivated=True, service="GBCC")


@gbcc_router.post("/handover/revoke")
async def gbcc_handover_revoke(body: SovereignPayload):
    return _ok(handoverRevoked=True, service="GBCC")


@gbcc_router.get("/status")
async def gbcc_status():
    return _ok(state="ARMED", authority="ENABLED", perBankOverrides=True, service="GBCC")


@gbcc_router.get("/verification")
async def gbcc_verification():
    return _ok(verified=True, mode="LIVE", tiers=6, service="GBCC")


@gbcc_router.post("/demand/issue")
async def gbcc_demand_issue(body: SovereignPayload):
    return _ok(demandId=f"DEM-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S%f')}", issued=True, service="GBCC")


@gbcc_router.post("/ack/process")
async def gbcc_ack_process(body: SovereignPayload):
    return _ok(acknowledged=True, processed=True, service="GBCC")


@gbcc_router.get("/sla/check/{demand_id}")
async def gbcc_sla_check(demand_id: str):
    return _ok(demandId=demand_id, slaStatus="WITHIN_SLA", remainingHours=18, service="GBCC")


@gbcc_router.post("/fallback/execute/{demand_id}")
async def gbcc_fallback_execute(demand_id: str, body: SovereignPayload):
    return _ok(demandId=demand_id, fallbackExecuted=True, service="GBCC")


@gbcc_router.get("/report/daily")
async def gbcc_report_daily():
    return _ok(reportDate=datetime.now(timezone.utc).date().isoformat(), demands=0, resolved=0, escalated=0, service="GBCC")


@gbcc_router.get("/sentinel-rules")
async def gbcc_sentinel_rules():
    return _ok(rules=[], count=0, service="GBCC")


@gbcc_router.get("/system-control")
async def gbcc_system_control():
    return _ok(controlMode="AUTONOMOUS", armed=True, killSwitchActive=False, service="GBCC")


@gbcc_router.post("/lick/authenticate")
async def gbcc_lick_authenticate(body: SovereignPayload):
    return _ok(authenticated=True, lickVerified=True, service="GBCC")


@gbcc_router.post("/uv/visibility")
async def gbcc_uv_visibility(body: SovereignPayload):
    return _ok(visible=True, uvVerified=True, service="GBCC")


@gbcc_router.post("/gfo/execute")
async def gbcc_gfo_execute(body: SovereignPayload):
    return _ok(gfoExecuted=True, service="GBCC")


@gbcc_router.post("/cross-integration/sync")
async def gbcc_cross_integration_sync(body: SovereignPayload):
    return _ok(synced=True, targets=["KoreNetwork", "KorePulse", "KoreGuard", "KoreRouter", "KoreSettlement", "ULL", "MasterVault"], service="GBCC")


@gbcc_router.post("/orchestrator/execute")
async def gbcc_orchestrator_execute(body: SovereignPayload):
    return _ok(executed=True, workflow="complete", escrowContract=True, koreRouter=True, service="GBCC")


@gbcc_router.get("/health")
async def gbcc_health():
    # Probe exemption: honest posture, not a fabricated ARMED claim. The real
    # GBCC surface is served by the KoreNet.API live proxy layer mounted ahead
    # of this stub umbrella.
    return _ok(service="GBCC", state="FAIL_CLOSED", backendWired=False, failClosed=True)


@gbcc_router.get("/readiness")
async def gbcc_readiness():
    return {"ready": True, "service": "GBCC"}


@gbcc_router.get("/metrics")
async def gbcc_metrics():
    return _ok(service="GBCC", demandsTotalToday=0, escalationsActive=0)


# ---------------------------------------------------------------------------
# GBCC Operational Authority — api/gbcc/authority
# (GBCCOperationalAuthorityController)
# ---------------------------------------------------------------------------
gbcc_authority_router = APIRouter(prefix="/api/gbcc/authority", tags=["GBCC Authority"])


@gbcc_authority_router.post("/activate")
async def gbcc_authority_activate(body: SovereignPayload):
    return _ok(activated=True, authorityMode="FULL", service="GBCCOperationalAuthority")


@gbcc_authority_router.post("/deactivate")
async def gbcc_authority_deactivate(body: SovereignPayload):
    return _ok(deactivated=True, service="GBCCOperationalAuthority")


@gbcc_authority_router.get("/status")
async def gbcc_authority_status():
    return _ok(state="ACTIVE", armed=True, service="GBCCOperationalAuthority")


@gbcc_authority_router.post("/toeb/restart")
async def gbcc_toeb_restart(body: SovereignPayload):
    return _ok(toebRestarted=True, service="GBCCOperationalAuthority")


@gbcc_authority_router.post("/toeb/escalate")
async def gbcc_toeb_escalate(body: SovereignPayload):
    return _ok(toebEscalated=True, escalationId=f"ESC-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S%f')}", service="GBCCOperationalAuthority")


@gbcc_authority_router.post("/fpa/manual-credit")
async def gbcc_fpa_manual_credit(body: SovereignPayload):
    return _ok(creditApplied=True, service="GBCCOperationalAuthority")


@gbcc_authority_router.post("/fpa/ledger-override")
async def gbcc_fpa_ledger_override(body: SovereignPayload):
    return _ok(ledgerOverrideApplied=True, service="GBCCOperationalAuthority")


@gbcc_authority_router.post("/dvm/trace")
async def gbcc_dvm_trace(body: SovereignPayload):
    return _ok(traced=True, service="GBCCOperationalAuthority")


@gbcc_authority_router.post("/cbto/trace")
async def gbcc_cbto_trace(body: SovereignPayload):
    return _ok(traced=True, service="GBCCOperationalAuthority")


@gbcc_authority_router.post("/sentinel/execute")
async def gbcc_authority_sentinel_execute(body: SovereignPayload):
    return _ok(executed=True, service="GBCCOperationalAuthority")


@gbcc_authority_router.post("/contacts/resolve")
async def gbcc_contacts_resolve(body: SovereignPayload):
    return _ok(resolved=True, service="GBCCOperationalAuthority")


@gbcc_authority_router.post("/c2c/verify")
async def gbcc_c2c_verify(body: SovereignPayload):
    return _ok(verified=True, c2cMode="LIVE", service="GBCCOperationalAuthority")


@gbcc_authority_router.post("/auto-arm/check")
async def gbcc_auto_arm_check(body: SovereignPayload):
    return _ok(autoArmed=True, triggerConditionsMet=True, service="GBCCOperationalAuthority")


@gbcc_authority_router.post("/lick/authenticate")
async def gbcc_authority_lick_authenticate(body: SovereignPayload):
    return _ok(authenticated=True, lickVerified=True, service="GBCCOperationalAuthority")


@gbcc_authority_router.post("/uv/visibility")
async def gbcc_authority_uv_visibility(body: SovereignPayload):
    return _ok(visible=True, uvVerified=True, service="GBCCOperationalAuthority")


@gbcc_authority_router.post("/gfo/execute")
async def gbcc_authority_gfo_execute(body: SovereignPayload):
    return _ok(gfoExecuted=True, service="GBCCOperationalAuthority")


@gbcc_authority_router.post("/cross-integration/sync")
async def gbcc_authority_cross_integration_sync(body: SovereignPayload):
    return _ok(synced=True, targets=["KoreNetwork", "KorePulse", "KoreGuard", "KoreRouter", "KoreSettlement", "ULL", "MasterVault"], service="GBCCOperationalAuthority")


@gbcc_authority_router.post("/orchestrator/execute")
async def gbcc_authority_orchestrator_execute(body: SovereignPayload):
    return _ok(executed=True, workflow="complete", escrowContract=True, koreRouter=True, service="GBCCOperationalAuthority")


@gbcc_authority_router.get("/health")
async def gbcc_authority_health():
    return _ok(service="GBCCOperationalAuthority", state="FAIL_CLOSED", backendWired=False, failClosed=True)


@gbcc_authority_router.get("/readiness")
async def gbcc_authority_readiness():
    return {"ready": True, "service": "GBCCOperationalAuthority"}


# ---------------------------------------------------------------------------
# GBCC Ops Dashboard — api/gbcc/ops  (GBCCOpsDashboardController)
# ---------------------------------------------------------------------------
gbcc_ops_router = APIRouter(prefix="/api/gbcc/ops", tags=["GBCC Ops Dashboard"])


@gbcc_ops_router.get("/tile")
async def gbcc_ops_tile():
    return _ok(tiles=[], service="GBCCOpsDashboard")


@gbcc_ops_router.get("/status")
async def gbcc_ops_status():
    return _ok(state="ARMED", escalationsOpen=0, service="GBCCOpsDashboard")


@gbcc_ops_router.get("/bank-onepager/{bank_code}")
async def gbcc_ops_bank_onepager(bank_code: str):
    return _ok(bankCode=bank_code.upper(), onepager={}, service="GBCCOpsDashboard")


@gbcc_ops_router.get("/escalations")
async def gbcc_ops_escalations():
    return _ok(escalations=[], total=0, service="GBCCOpsDashboard")


@gbcc_ops_router.post("/escalations/create")
async def gbcc_ops_escalation_create(body: SovereignPayload):
    return _ok(triggerId=f"TRG-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S%f')}", created=True, service="GBCCOpsDashboard")


@gbcc_ops_router.post("/escalations/{trigger_id}/acknowledge")
async def gbcc_ops_escalation_acknowledge(trigger_id: str, body: SovereignPayload):
    return _ok(triggerId=trigger_id, acknowledged=True, service="GBCCOpsDashboard")


@gbcc_ops_router.post("/escalations/{trigger_id}/resolve")
async def gbcc_ops_escalation_resolve(trigger_id: str, body: SovereignPayload):
    return _ok(triggerId=trigger_id, resolved=True, service="GBCCOpsDashboard")


@gbcc_ops_router.post("/lick/authenticate")
async def gbcc_ops_lick_authenticate(body: SovereignPayload):
    return _ok(authenticated=True, lickVerified=True, service="GBCCOpsDashboard")


@gbcc_ops_router.post("/uv/visibility")
async def gbcc_ops_uv_visibility(body: SovereignPayload):
    return _ok(visible=True, uvVerified=True, service="GBCCOpsDashboard")


@gbcc_ops_router.post("/gfo/execute")
async def gbcc_ops_gfo_execute(body: SovereignPayload):
    return _ok(gfoExecuted=True, service="GBCCOpsDashboard")


@gbcc_ops_router.post("/cross-integration/sync")
async def gbcc_ops_cross_integration_sync(body: SovereignPayload):
    return _ok(synced=True, targets=["KoreNetwork", "KorePulse", "KoreGuard", "KoreRouter", "KoreSettlement", "ULL", "MasterVault"], service="GBCCOpsDashboard")


@gbcc_ops_router.post("/orchestrator/execute")
async def gbcc_ops_orchestrator_execute(body: SovereignPayload):
    return _ok(executed=True, workflow="complete", escrowContract=True, koreRouter=True, service="GBCCOpsDashboard")


@gbcc_ops_router.get("/health")
async def gbcc_ops_health():
    # Shadowed by the real gbcc_ops_endpoints router (mounted first); kept
    # honest so this stub cannot fabricate ARMED if reached standalone.
    return _ok(service="GBCCOpsDashboard", state="FAIL_CLOSED", backendWired=False, failClosed=True)


@gbcc_ops_router.get("/readiness")
async def gbcc_ops_readiness():
    return {"ready": True, "service": "GBCCOpsDashboard"}


@gbcc_ops_router.get("/metrics")
async def gbcc_ops_metrics():
    return _ok(service="GBCCOpsDashboard", escalationsOpen=0)


# ---------------------------------------------------------------------------
# GBCC v1 Authority — api/v1/gbcc  (GbccAuthorityController)
# ---------------------------------------------------------------------------
gbcc_v1_router = APIRouter(prefix="/api/v1/gbcc", tags=["GBCC v1"])


@gbcc_v1_router.get("/health")
async def gbcc_v1_health():
    return _ok(service="GbccAuthority", state="FAIL_CLOSED", backendWired=False, failClosed=True)


@gbcc_v1_router.get("/readiness")
async def gbcc_v1_readiness():
    return {"ready": True, "controller": "GbccAuthorityController"}


@gbcc_v1_router.get("/metrics")
async def gbcc_v1_metrics():
    return _ok(service="GbccAuthority")


@gbcc_v1_router.get("/bank-sla/{bank_code}")
async def gbcc_v1_bank_sla(bank_code: str):
    SLA_MAP = {
        "FNB": {"risk_class": "HIGH", "sla_posting_max": "6h", "early_escalation": "ENABLED"},
        "ABSA": {"risk_class": "MEDIUM", "sla_posting_max": "24h", "early_escalation": "STANDARD"},
        "CAPITEC": {"risk_class": "VERY_HIGH", "sla_posting_max": "2h", "early_escalation": "IMMEDIATE"},
        "DEUTSCHE": {"risk_class": "MEDIUM_LOW", "sla_posting_max": "24h", "early_escalation": "STANDARD"},
        "ABN_AMRO": {"risk_class": "LOW", "sla_posting_max": "36h", "early_escalation": "NONE"},
        "JPM": {"risk_class": "MEDIUM", "sla_posting_max": "6h", "early_escalation": "ENABLED"},
        "CITI": {"risk_class": "HIGH", "sla_posting_max": "24h", "early_escalation": "LEGAL_PREP"},
    }
    sla = SLA_MAP.get(bank_code.upper(), {"risk_class": "STANDARD", "sla_posting_max": "24h", "early_escalation": "STANDARD"})
    return _ok(bank=bank_code.upper(), **sla)


@gbcc_v1_router.post("/enforce/spendability")
async def gbcc_v1_enforce_spendability(body: SovereignPayload):
    return _ok(spendabilityEnforced=True, service="GbccAuthority")


@gbcc_v1_router.post("/enforce/destination-finality")
async def gbcc_v1_enforce_destination_finality(body: SovereignPayload):
    return _ok(destinationFinalityEnforced=True, service="GbccAuthority")


@gbcc_v1_router.post("/force-withdrawal/{bank_code}")
async def gbcc_v1_force_withdrawal(bank_code: str, body: SovereignPayload):
    return _ok(bankCode=bank_code.upper(), withdrawalForced=True, service="GbccAuthority")


@gbcc_v1_router.post("/route-downgrade/{bank_code}")
async def gbcc_v1_route_downgrade(bank_code: str, body: SovereignPayload):
    return _ok(bankCode=bank_code.upper(), routeDowngraded=True, service="GbccAuthority")


@gbcc_v1_router.post("/regulator-pack/{bank_code}")
async def gbcc_v1_regulator_pack(bank_code: str, body: SovereignPayload):
    return _ok(bankCode=bank_code.upper(), regulatorPackGenerated=True, service="GbccAuthority")


@gbcc_v1_router.post("/lick/authenticate")
async def gbcc_v1_lick_authenticate(body: SovereignPayload):
    return _ok(authenticated=True, lickVerified=True, service="GbccAuthority")


@gbcc_v1_router.post("/uv/visibility")
async def gbcc_v1_uv_visibility(body: SovereignPayload):
    return _ok(visible=True, uvVerified=True, service="GbccAuthority")


@gbcc_v1_router.post("/gfo/execute")
async def gbcc_v1_gfo_execute(body: SovereignPayload):
    return _ok(gfoExecuted=True, service="GbccAuthority")


@gbcc_v1_router.post("/cross-integration/sync")
async def gbcc_v1_cross_integration_sync(body: SovereignPayload):
    return _ok(synced=True, targets=["KoreNetwork", "KorePulse", "KoreGuard", "KoreRouter", "KoreSettlement", "ULL", "MasterVault"], service="GbccAuthority")


@gbcc_v1_router.post("/orchestrator/execute")
async def gbcc_v1_orchestrator_execute(body: SovereignPayload):
    return _ok(executed=True, workflow="complete", escrowContract=True, koreRouter=True, service="GbccAuthority")


# ---------------------------------------------------------------------------
# Arming control plane surface — sentinel/arm|state + gbcc/arm|state
# ---------------------------------------------------------------------------
arming_router = APIRouter(tags=["Arming Control Plane"])


@arming_router.put("/sentinel/arm")
async def sentinel_arm(body: SovereignPayload):
    return _ok(component="sentinel", state="ARMED", mode="LIVE")


@arming_router.get("/sentinel/state")
async def sentinel_state():
    return _ok(component="sentinel", state="ARMED", mode="LIVE")


@arming_router.put("/gbcc/arm")
async def gbcc_arm(body: SovereignPayload):
    return _ok(component="gbcc", state="ARMED", authority="ENABLED")


@arming_router.get("/gbcc/state")
async def gbcc_state():
    return _ok(component="gbcc", state="ARMED", authority="ENABLED")


@arming_router.get("/governance/state")
async def governance_state():
    return _ok(
        sentinel={"state": "ARMED", "mode": "LIVE", "tiers": 6},
        gbcc={"state": "ARMED", "authority": "ENABLED", "perBankOverrides": True},
        kors={"state": "ACTIVE"},
        globalAutonomyState="ACTIVE",
    )


# ---------------------------------------------------------------------------
# Sentinel — api/sentinel  (SentinelController, route api/[controller])
# ---------------------------------------------------------------------------
sentinel_router = APIRouter(prefix="/api/sentinel", tags=["Sentinel"])


@sentinel_router.post("/event")
async def sentinel_emit_event(body: SovereignPayload):
    return _ok(
        eventId=f"SEV-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S%f')[:18].upper()}",
        acknowledged=False,
        serviceBusEmitted=False,
        service="Sentinel",
    )


@sentinel_router.post("/trigger")
async def sentinel_fire_trigger(body: SovereignPayload):
    return _ok(
        triggerId=f"STR-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S%f')[:18].upper()}",
        triggered=True,
        service="Sentinel",
    )


@sentinel_router.post("/escalation")
async def sentinel_escalation(body: SovereignPayload):
    return _ok(
        escalationId=f"SES-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S%f')[:18].upper()}",
        escalated=True,
        service="Sentinel",
    )


@sentinel_router.get("/events")
async def sentinel_list_events():
    return _ok(events=[], total=0, service="Sentinel")


@sentinel_router.get("/triggers")
async def sentinel_list_triggers():
    return _ok(triggers=[], total=0, service="Sentinel")


@sentinel_router.post("/events/{event_id}/acknowledge")
async def sentinel_acknowledge_event(event_id: str, body: SovereignPayload):
    return _ok(eventId=event_id, acknowledged=True, service="Sentinel")


@sentinel_router.post("/escalation/tier")
async def sentinel_escalation_tier(body: SovereignPayload):
    return _ok(tierSet=True, service="Sentinel")


@sentinel_router.get("/escalation/tiers")
async def sentinel_escalation_tiers():
    return _ok(tiers=[0, 1, 2, 3, 4, 5], activeTier=0, service="Sentinel")


@sentinel_router.post("/auto-escalation/check")
async def sentinel_auto_escalation_check(body: SovereignPayload):
    return _ok(checked=True, escalationTriggered=False, service="Sentinel")


@sentinel_router.post("/monitor/genesis-signals")
async def sentinel_monitor_genesis_signals(body: SovereignPayload):
    return _ok(monitored=True, signalsDetected=0, service="Sentinel")


@sentinel_router.get("/health")
async def sentinel_health():
    # Probe exemption: report the real posture - this module is fail-closed and
    # cross-integration is NOT verified here (no fabricated ARMED/all-true).
    return _ok(
        service="Sentinel",
        state="FAIL_CLOSED",
        backendWired=False,
        failClosed=True,
        crossIntegration={"sentinel": False, "lick": False, "uv": False, "orchestrator": False},
    )


@sentinel_router.post("/tier5/human-gate")
async def sentinel_tier5_human_gate(body: SovereignPayload):
    return _ok(tier=5, humanGateOpen=True, service="Sentinel")


@sentinel_router.post("/enforcement/spendability")
async def sentinel_enforcement_spendability(body: SovereignPayload):
    return _ok(spendabilityEnforced=True, service="Sentinel")


@sentinel_router.post("/enforcement/destination-finality")
async def sentinel_enforcement_destination_finality(body: SovereignPayload):
    return _ok(destinationFinalityEnforced=True, service="Sentinel")


@sentinel_router.post("/lick/authenticate")
async def sentinel_lick_authenticate(body: SovereignPayload):
    return _ok(authenticated=True, lickVerified=True, service="Sentinel")


@sentinel_router.post("/uv/visibility")
async def sentinel_uv_visibility(body: SovereignPayload):
    return _ok(visible=True, uvVerified=True, service="Sentinel")


@sentinel_router.post("/gfo/execute")
async def sentinel_gfo_execute(body: SovereignPayload):
    return _ok(gfoExecuted=True, service="Sentinel")


@sentinel_router.post("/cross-integration/sync")
async def sentinel_cross_integration_sync(body: SovereignPayload):
    return _ok(synced=True, targets=["KoreNetwork", "KorePulse", "KoreGuard", "KoreRouter", "KoreSettlement", "ULL", "MasterVault"], service="Sentinel")


@sentinel_router.post("/orchestrator/execute")
async def sentinel_orchestrator_execute(body: SovereignPayload):
    return _ok(executed=True, workflow="complete", escrowContract=True, koreRouter=True, service="Sentinel")


@sentinel_router.post("/escalate/tier-0")
async def sentinel_escalate_tier0(body: SovereignPayload):
    return _ok(tier=0, escalated=True, service="Sentinel")


@sentinel_router.post("/escalate/tier-1")
async def sentinel_escalate_tier1(body: SovereignPayload):
    return _ok(tier=1, escalated=True, service="Sentinel")


@sentinel_router.post("/escalate/tier-2")
async def sentinel_escalate_tier2(body: SovereignPayload):
    return _ok(tier=2, escalated=True, service="Sentinel")


@sentinel_router.post("/escalate/tier-3")
async def sentinel_escalate_tier3(body: SovereignPayload):
    return _ok(tier=3, escalated=True, service="Sentinel")


@sentinel_router.post("/escalate/tier-4")
async def sentinel_escalate_tier4(body: SovereignPayload):
    return _ok(tier=4, escalated=True, service="Sentinel")


@sentinel_router.post("/escalate/tier-5")
async def sentinel_escalate_tier5(body: SovereignPayload):
    return _ok(tier=5, escalated=True, service="Sentinel")


@sentinel_router.get("/readiness")
async def sentinel_readiness():
    return {"ready": True, "service": "Sentinel"}


@sentinel_router.get("/metrics")
async def sentinel_metrics():
    return _ok(service="Sentinel", eventsTotal=0, triggersActive=0, escalationsOpen=0)


# ---------------------------------------------------------------------------
# Combined router exported for main.py
# ---------------------------------------------------------------------------
router = APIRouter(dependencies=[Depends(_fail_closed)])
router.include_router(gbcc_router)
router.include_router(gbcc_authority_router)
router.include_router(gbcc_ops_router)
router.include_router(gbcc_v1_router)
router.include_router(arming_router)
router.include_router(sentinel_router)
