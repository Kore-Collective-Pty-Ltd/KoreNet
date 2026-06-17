"""Full sovereign ecosystem orchestrator - vaults, payments, governance, portals, CRM, PM, banking."""

from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords

import logging
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import yaml

from korenet_infrastructure.services.fleet_health_probe import (
    probe_internal_path,
    probe_services,
    probe_summary,
)
from korenet_infrastructure.services.korechain_anchor_client import (
    anchor_payload,
    bridge_contracts,
)
from korenet_infrastructure.services.omega777_sovereign_seal import (
    GFO_CODE,
    GFO_OPERATIONS,
    OMEGA_VERSION,
    SOVEREIGN_MODE,
    lick_hash,
    triple_omega_seal,
)
from korenet_infrastructure.services.regulatory_ecosystem_service import (
    probe_control_planes,
    regulatory_dashboard,
    topology_hydration_snapshot,
    validate_regulatory,
    validations_snapshot,
)
from korenet_infrastructure.services.life_ecosystem_service import (
    life_cutover_gate_status,
    life_ladder_dashboard,
    life_ladder_snapshot,
    validate_life_ladder,
)
from korenet_infrastructure.services.sovereign_stack_orchestrator import stack_health
from korenet_infrastructure.services.ecosystem_bpm_bridge import (
    attach_monitoring,
    start_cross_integration_workflow,
    start_orchestration_workflow,
)
from korenet_infrastructure.services.vault_ecosystem_orchestrator import (
    cross_integrate as vault_cross_integrate,
    deploy_manifest as vault_deploy_manifest,
    ecosystem_health as vault_ecosystem_health,
    monitor as vault_monitor,
    orchestrate as vault_orchestrate,
    validate_ecosystem as vault_validate,
    vault_inventory,
)

logger = logging.getLogger("KoreNet.SovereignEcosystemOrchestrator")

_REPO_ROOT = Path(__file__).resolve().parents[2]
_REGISTRY_PATH = _REPO_ROOT / "config" / "fleet" / "sovereign-ecosystem-registry.yaml"

_DOMAIN_SERVICE_KEYS: Dict[str, List[str]] = {
    "vaults": ["vaults"],
    "payments": ["payments", "escrow", "atomic-settlement"],
    "governance": ["admin", "koreid", "kesf"],
    "monitoring": ["korepulse", "korevalues", "korenow"],
    "sovereign": ["omega777", "korebridge", "koreoracle"],
    "portals": ["one", "cards", "vaults", "banking", "superadmin"],
    "banking": ["banking", "banks", "payments"],
    "cryptoChain": ["korechain", "korebridge", "crypto", "cryptohost"],
    "regulatory": ["admin", "koreid", "kesf"],
    "life": ["admin", "koreid", "sentinel"],
}


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _load_registry() -> Dict[str, Any]:
    if not _REGISTRY_PATH.is_file():
        return {}
    with _REGISTRY_PATH.open(encoding="utf-8") as fh:
        return yaml.safe_load(fh) or {}


def _api_base() -> str:
    return os.environ.get("KORENET_API_URL", "http://127.0.0.1:8000").rstrip("/")


def apply_omega777_envelope(
    payload: Dict[str, Any], *, operation: str = "ECOSYSTEM"
) -> Dict[str, Any]:
    """Apply Omega777 eternal godmode sovereign modifiers to any orchestration payload."""
    cid = str(payload.get("correlationId") or uuid.uuid4())
    payment_id = str(
        payload.get("orchestrationId") or payload.get("operation") or operation
    )
    uetr = str(uuid.uuid4())
    seals = triple_omega_seal(payment_id, uetr, operation)
    reg = _load_registry()
    modifiers = reg.get("sovereignModifiers") or {}

    payload["omega777"] = {
        "version": OMEGA_VERSION,
        "gfoCode": GFO_CODE,
        "sovereignMode": SOVEREIGN_MODE,
        "seals": seals,
        "gfoOperations": GFO_OPERATIONS[:8],
        **modifiers.get("omega777", {}),
    }
    payload["omegaUltra"] = modifiers.get(
        "omegaUltra", {"mode": "PNR_ARMED_MAD_FILTERED"}
    )
    payload["supremeSatoshi"] = {
        **modifiers.get("supremeSatoshi", {}),
        "btcTreasuryAnchor": lick_hash(f"{payment_id}|{uetr}|BTC")[:40],
    }
    payload["eternalLife"] = {
        **modifiers.get("eternalLife", {}),
        "immutableChain": lick_hash(f"{payment_id}|{uetr}|LIFE"),
        "lifeSeal": seals["eternal"],
    }
    payload["infinitePrime"] = modifiers.get("infinitePrime", {})
    payload["oneKore"] = modifiers.get("oneKore", {})
    payload.setdefault("correlationId", cid)
    payload["crossIntegration"] = payload.get("crossIntegration", "COMPLETE")
    payload["dataPolicy"] = "LIVE_SOURCES_ONLY_NO_MOCKS"
    return payload


def _crm_dashboard() -> Dict[str, Any]:
    try:
        from api.fastapi.crm_endpoints import _get_crm

        dashboard = _get_crm().get_dashboard()
        return {"source": "CRMManager", "available": True, "dashboard": dashboard}
    except Exception as exc:
        logger.debug("CRM dashboard unavailable: %s", exc)
        return {"source": "CRMManager", "available": False, "error": str(exc)}


def _pmo_stats() -> Dict[str, Any]:
    try:
        from korenet_infrastructure.persistence import get_database

        db = get_database(module="fabric")
        if not getattr(db, "_pg_available", False):
            return {
                "source": "PostgreSQL",
                "available": False,
                "reason": "pg_unavailable",
            }
        projects = db.get_audit_trail(module="projects", limit=5000)
        pmo = db.get_audit_trail(module="pmo", limit=5000)
        return {
            "source": "PostgreSQL",
            "available": True,
            "projectEvents": len(projects),
            "pmoEvents": len(pmo),
        }
    except Exception as exc:
        return {"source": "PostgreSQL", "available": False, "error": str(exc)}


def _probe_domain(domain: str) -> Dict[str, Any]:
    keys = _DOMAIN_SERVICE_KEYS.get(domain, [])
    probes = probe_services(keys=keys) if keys else []
    reg = _load_registry()
    domain_cfg = (reg.get("domains") or {}).get(domain) or {}
    internal_paths = domain_cfg.get("internalPaths") or []
    base = _api_base()
    for path in internal_paths:
        probes.append(probe_internal_path(base, path))
    summary = probe_summary(probes)
    return {"domain": domain, "probes": probes, "summary": summary}


def enhance(*, correlation_id: Optional[str] = None) -> Dict[str, Any]:
    """Enhance registry snapshot with live vault inventory and sovereign stack layers."""
    cid = correlation_id or str(uuid.uuid4())
    inv = vault_inventory()
    stack = stack_health()
    reg_cfg = _load_registry()
    reg_data = regulatory_dashboard(correlation_id=cid)
    life_data = life_ladder_dashboard(correlation_id=cid)

    result = {
        "success": True,
        "operation": "ENHANCE",
        "correlationId": cid,
        "registryVersion": reg_cfg.get("version"),
        "vaultInventory": inv,
        "sovereignStack": stack,
        "korechain": bridge_contracts(),
        "regulatory": reg_data,
        "life": life_data,
        "lifeCutoverGate": life_cutover_gate_status(correlation_id=cid),
        "topology": topology_hydration_snapshot(),
        "controlPlanes": probe_control_planes(),
        "domains": list((reg_cfg.get("domains") or {}).keys()),
        "enhancedAt": _utc_now(),
    }
    return apply_omega777_envelope(result, operation="ENHANCE")


def validate(
    *, correlation_id: Optional[str] = None, fail_closed: bool = True
) -> Dict[str, Any]:
    """Validate vault registry, KoreChain wiring, and critical domain probes."""
    cid = correlation_id or str(uuid.uuid4())
    vault_val = vault_validate(correlation_id=cid, fail_closed=fail_closed)
    reg_val = validate_regulatory(correlation_id=cid, fail_closed=fail_closed)
    life_val = validate_life_ladder(correlation_id=cid, fail_closed=fail_closed)
    domain_results = {
        domain: _probe_domain(domain)
        for domain in (
            "vaults",
            "payments",
            "sovereign",
            "banking",
            "portals",
            "regulatory",
            "life",
        )
    }

    critical_live = all(
        r.get("summary", {}).get("live", 0) > 0
        or r.get("summary", {}).get("total", 0) == 0
        for domain, r in domain_results.items()
        if domain != "life"
    )
    all_valid = (
        vault_val.get("valid", False)
        and reg_val.get("valid", False)
        and life_val.get("valid", False)
        and critical_live
    )

    result = {
        "success": all_valid or not fail_closed,
        "valid": all_valid,
        "correlationId": cid,
        "vaultValidation": vault_val,
        "regulatoryValidation": reg_val,
        "lifeValidation": life_val,
        "domainProbes": domain_results,
        "validatedAt": _utc_now(),
    }
    return apply_omega777_envelope(result, operation="VALIDATE")


def cross_integrate(
    *,
    correlation_id: Optional[str] = None,
    targets: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Cross-integrate with live fleet probes - no simulated sync status."""
    cid = correlation_id or str(uuid.uuid4())
    reg = _load_registry()
    declared = targets or reg.get("crossIntegrationTargets") or []
    bpm = start_cross_integration_workflow(
        ecosystem_id="sovereign-ecosystem",
        correlation_id=cid,
        targets=declared,
    )

    fleet_keys = [
        "vaults",
        "payments",
        "korechain",
        "korebridge",
        "omega777",
        "koreoracle",
        "banking",
        "escrow",
        "atomic-settlement",
        "one",
        "admin",
    ]
    probes = probe_services(keys=fleet_keys)
    probe_map = {p.get("service"): p for p in probes}

    sync_results: List[Dict[str, Any]] = []
    for target in declared:
        svc_key = {
            "KoreChain": "korechain",
            "KoreBridge": "korebridge",
            "KoreOracle": "koreoracle",
            "Omega777": "omega777",
            "MasterVault": "vaults",
            "KoreSettlement": "atomic-settlement",
            "KorePulse": "korepulse",
        }.get(target)
        probe = probe_map.get(svc_key) if svc_key else None
        entry: Dict[str, Any] = {
            "target": target,
            "synced": False,
            "healthStatus": "DEGRADED_OR_INTERNAL",
            "latencyMs": 0,
            "dataSource": "registry_declared",
        }
        if probe:
            entry.update(
                {
                    "synced": bool(probe.get("healthy")),
                    "healthStatus": (
                        "OPERATIONAL" if probe.get("healthy") else "DEGRADED"
                    ),
                    "latencyMs": probe.get("latencyMs", 0),
                    "dataSource": "live_http_probe",
                    "probe": probe,
                }
            )
        elif target in {
            "OmegaUltra",
            "ULL",
            "QUEST",
            "InfinitePrime",
            "OneKore",
            "KESF",
            "ESC",
            "KoreMesh",
            "KoreHQ",
            "Sentinel",
            "KoreGuard",
        }:
            entry.update(
                {
                    "synced": stack_health().get("status") == "OPERATIONAL",
                    "healthStatus": "SOVEREIGN_STACK_LINKED",
                    "dataSource": "sovereign_stack",
                }
            )
        sync_results.append(entry)

    vault_sync = vault_cross_integrate(correlation_id=cid, targets=declared)
    anchor = anchor_payload(
        kore_id=f"ECO-{uuid.uuid4().hex[:12].upper()}",
        uetr=str(uuid.uuid4()),
        operation="CROSS_INTEGRATE",
        artifacts={
            "targets": declared,
            "liveProbes": len(probes),
            "correlationId": cid,
        },
    )

    result = {
        "success": True,
        "correlationId": cid,
        "operation": "CROSS_INTEGRATE",
        "targetsSynced": len(sync_results),
        "liveFleetProbes": probes,
        "results": sync_results,
        "vaultCrossIntegration": vault_sync,
        "korechainAnchor": anchor,
        "bpm": bpm,
        "integratedAt": _utc_now(),
    }
    return apply_omega777_envelope(result, operation="CROSS_INTEGRATE")


def orchestrate(
    *,
    correlation_id: Optional[str] = None,
    phases: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Run full sovereign ecosystem orchestration cycle."""
    cid = correlation_id or str(uuid.uuid4())
    reg = _load_registry()
    phase_list = (
        phases
        or reg.get("orchestrationPhases")
        or [
            "ENHANCE",
            "VALIDATE",
            "CROSS_INTEGRATE",
            "ORCHESTRATE",
            "MONITOR",
            "DEPLOY",
        ]
    )
    bpm = start_orchestration_workflow(
        ecosystem_id="sovereign-ecosystem",
        correlation_id=cid,
        phases=phase_list,
    )

    results: Dict[str, Any] = {}
    if "ENHANCE" in phase_list:
        results["enhance"] = enhance(correlation_id=cid)
    if "VALIDATE" in phase_list:
        results["validate"] = validate(correlation_id=cid, fail_closed=True)
    if "REGULATORY_VALIDATE" in phase_list:
        results["regulatoryValidate"] = validate_regulatory(
            correlation_id=cid, fail_closed=True
        )
    if "LIFE_GATE" in phase_list:
        results["lifeGate"] = validate_life_ladder(correlation_id=cid, fail_closed=True)
    if "LIFE_LADDER" in phase_list:
        results["lifeLadder"] = life_ladder_snapshot(
            correlation_id=cid, seal_evidence=False
        )
    if "TOPOLOGY_HYDRATION_STATUS" in phase_list:
        results["topologyHydration"] = topology_hydration_snapshot()
        results["controlPlanes"] = probe_control_planes()
    if "CROSS_INTEGRATE" in phase_list:
        results["crossIntegrate"] = cross_integrate(correlation_id=cid)
    if "ORCHESTRATE" in phase_list:
        results["vaultOrchestrate"] = vault_orchestrate(correlation_id=cid)
    if "MONITOR" in phase_list:
        results["monitor"] = monitor(correlation_id=cid)
    if "DEPLOY" in phase_list:
        results["deploy"] = deploy(correlation_id=cid)
    if "APPLY_PARALLEL" in phase_list:
        from korenet_infrastructure.services.ecosystem_parallel_apply import (
            apply_parallel_ecosystem,
        )

        reg_parallel = (reg.get("parallelApply") or {}).get("parallel", 40)
        reg_repeat = (reg.get("parallelApply") or {}).get("repeat", 5)
        results["applyParallel"] = apply_parallel_ecosystem(
            correlation_id=cid,
            parallel=int(reg_parallel),
            repeat=int(reg_repeat),
        )

    all_ok = all(
        r.get("success", r.get("valid", True))
        for r in results.values()
        if isinstance(r, dict)
    )

    result = {
        "success": all_ok,
        "orchestrationId": f"SEO-{uuid.uuid4().hex[:12].upper()}",
        "correlationId": cid,
        "phasesExecuted": phase_list,
        "results": results,
        "bpm": bpm,
        "orchestratedAt": _utc_now(),
    }
    return apply_omega777_envelope(result, operation="ORCHESTRATE")


def monitor(*, correlation_id: Optional[str] = None) -> Dict[str, Any]:
    """Live monitoring across vault, payments, sovereign, portals, CRM, PMO."""
    cid = correlation_id or str(uuid.uuid4())
    alerts: List[str] = []
    bpm = attach_monitoring(correlation_id=cid)

    vault_mon = vault_monitor(correlation_id=cid)
    alerts.extend(vault_mon.get("alerts") or [])

    domain_monitors = {d: _probe_domain(d) for d in _DOMAIN_SERVICE_KEYS}
    for domain, data in domain_monitors.items():
        summary = data.get("summary", {})
        if summary.get("total", 0) > 0 and not summary.get("allLive"):
            alerts.append(f"DOMAIN_{domain.upper()}_DEGRADED")

    crm = _crm_dashboard()
    pmo = _pmo_stats()
    regulatory = regulatory_dashboard(correlation_id=cid)
    life = life_ladder_dashboard(correlation_id=cid)
    life_gate = life_cutover_gate_status(correlation_id=cid)
    topology = topology_hydration_snapshot()
    control_planes = probe_control_planes()
    cp_summary = probe_summary(
        [
            {"healthy": p.get("healthy", False), "service": p.get("id")}
            for p in control_planes
        ]
    )

    if not regulatory.get("validations", {}).get("valid"):
        alerts.append("REGULATORY_VALIDATION_DEGRADED")
    if not life.get("armedForCutover"):
        alerts.append("LIFE_LADDER_GATE_CLOSED")
        for finding in life.get("blockingFindings") or []:
            alerts.append(f"LIFE_BLOCKING:{finding[:120]}")
    if topology.get("available") and not topology.get("dashboard", {}).get(
        "all_hydrated"
    ):
        alerts.append("TOPOLOGY_HYDRATION_INCOMPLETE")

    result = {
        "success": True,
        "correlationId": cid,
        "vaultMetrics": vault_mon.get("metrics"),
        "domainMonitors": domain_monitors,
        "crm": crm,
        "projectManagement": pmo,
        "regulatory": regulatory,
        "life": life,
        "lifeCutoverGate": life_gate,
        "topology": topology,
        "controlPlaneSummary": cp_summary,
        "sovereignStack": stack_health(),
        "alerts": alerts,
        "bpm": bpm,
        "monitoredAt": _utc_now(),
    }
    return apply_omega777_envelope(result, operation="MONITOR")


def deploy(*, correlation_id: Optional[str] = None) -> Dict[str, Any]:
    """Deploy manifest for full sovereign ecosystem rollout."""
    cid = correlation_id or str(uuid.uuid4())
    reg = _load_registry()
    vault_manifest = vault_deploy_manifest(correlation_id=cid)
    validation = validate(correlation_id=cid, fail_closed=False)

    result = {
        "success": validation.get("valid", False),
        "correlationId": cid,
        "registryVersion": reg.get("version"),
        "deploy": reg.get("deploy", {}),
        "vaultManifest": vault_manifest,
        "deployReady": validation.get("valid", False),
        "generatedAt": _utc_now(),
    }
    return apply_omega777_envelope(result, operation="DEPLOY")


def ecosystem_health(*, correlation_id: Optional[str] = None) -> Dict[str, Any]:
    """Aggregate health for the full sovereign ecosystem."""
    cid = correlation_id or str(uuid.uuid4())
    vault_h = vault_ecosystem_health(correlation_id=cid)
    summary_probes = probe_summary(
        probe_services(keys=["vaults", "payments", "korechain", "omega777", "banking"])
    )

    result = {
        "success": True,
        "service": "SovereignEcosystemOrchestrator",
        "status": "OPERATIONAL" if summary_probes.get("live", 0) > 0 else "DEGRADED",
        "correlationId": cid,
        "vaultEcosystem": vault_h,
        "fleetProbeSummary": summary_probes,
        "sovereignStack": stack_health(),
        "timestamp": _utc_now(),
    }
    return apply_omega777_envelope(result, operation="HEALTH")
