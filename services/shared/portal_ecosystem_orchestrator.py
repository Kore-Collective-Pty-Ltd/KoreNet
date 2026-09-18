"""
Portal ecosystem orchestrator - enhance, validate, cross-integrate, monitor, deploy.
Runs validate -> monitor -> deploy cycles (default repeat=3).
"""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

if __package__:
    from .portal_integration_mesh import (
        _load_registry,
        build_integration_status,
        probe_all_portals,
        probe_portal,
    )
    from .portal_sovereign_profile import (
        CANONICAL_PASSPORT_TIER,
        CANONICAL_TIER_LABEL,
        get_omega777_frameworks,
        sovereign_activation_flags,
    )
else:
    from portal_integration_mesh import (
        _load_registry,
        build_integration_status,
        probe_all_portals,
        probe_portal,
    )
    from portal_sovereign_profile import (
        CANONICAL_PASSPORT_TIER,
        CANONICAL_TIER_LABEL,
        get_omega777_frameworks,
        sovereign_activation_flags,
    )

_REPO_ROOT = Path(__file__).resolve().parent
try:
    if len(Path(__file__).resolve().parents) > 2:
        _candidate = Path(__file__).resolve().parents[2]
        if (
            _candidate / "config" / "fleet" / "portal-ecosystem-registry.yaml"
        ).is_file():
            _REPO_ROOT = _candidate
except IndexError:
    pass


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def enhance(*, correlation_id: str | None = None) -> dict[str, Any]:
    cid = correlation_id or str(uuid.uuid4())
    reg = _load_registry()
    flags = sovereign_activation_flags()
    probes = probe_all_portals(integration=False)
    live = sum(1 for p in probes if p.get("reachable"))
    return {
        "success": True,
        "operation": "ENHANCE",
        "correlationId": cid,
        "registryVersion": reg.get("version"),
        "sovereignTier": reg.get("sovereignTier")
        or {
            "label": CANONICAL_TIER_LABEL,
            "passportTier": CANONICAL_PASSPORT_TIER,
        },
        "frameworks": get_omega777_frameworks(),
        "activation": flags,
        "portalCount": len(probes),
        "portalsLive": live,
        "portals": probes,
        "enhancedAt": _utc_now(),
    }


def validate(
    *, correlation_id: str | None = None, fail_closed: bool = True
) -> dict[str, Any]:
    cid = correlation_id or str(uuid.uuid4())
    reg = _load_registry()
    probes = probe_all_portals(integration=True)
    health_probes = probe_all_portals(integration=False)

    integration_live = sum(1 for p in probes if p.get("healthy"))
    health_live = sum(1 for p in health_probes if p.get("healthy"))
    total = max(len(probes), 1)

    integration_ratio = integration_live / total
    health_ratio = health_live / total
    valid = health_live == total and integration_live == total

    peer_matrix: list[dict[str, Any]] = []
    for key in ("ncd", "crm", "admin", "superadmin", "academy", "suite", "one"):
        status = build_integration_status(key, no_recurse=True)
        peer_matrix.append(
            {
                "portal": key,
                "mesh_status": status.get("mesh_status"),
                "peer_reachable": status.get("peer_reachable"),
                "peer_total": status.get("peer_total"),
                "federation_grade": status.get("federation_grade"),
            }
        )

    result = {
        "success": valid or not fail_closed,
        "valid": valid,
        "operation": "VALIDATE",
        "correlationId": cid,
        "failClosed": fail_closed,
        "healthLive": health_live,
        "integrationLive": integration_live,
        "portalTotal": total,
        "healthRatio": round(health_ratio, 3),
        "integrationRatio": round(integration_ratio, 3),
        "probes": probes,
        "peerMatrix": peer_matrix,
        "crossIntegrationTargets": reg.get("crossIntegrationTargets") or [],
        "validatedAt": _utc_now(),
    }
    return result


def cross_integrate(
    *,
    correlation_id: str | None = None,
    targets: list[str] | None = None,
) -> dict[str, Any]:
    cid = correlation_id or str(uuid.uuid4())
    reg = _load_registry()
    declared = targets or reg.get("crossIntegrationTargets") or []
    sync_results: list[dict[str, Any]] = []

    target_hosts = {
        "OneKore": "one",
        "KoreHQ": "korehq",
        "Omega777": "omega777",
        "OmniVision": "omniview",
        "Sentinel": "superadmin",
        "KoreOracle": "one",
        "KoreChain": "one",
        "KoreMesh": "superadmin",
    }

    for target in declared:
        entry: dict[str, Any] = {
            "target": target,
            "synced": False,
            "healthStatus": "REGISTRY_DECLARED",
            "dataSource": "portal_ecosystem_registry",
        }
        host_key = target_hosts.get(target)
        if host_key:
            probe = probe_portal(host_key, path="/health")
            entry.update(
                {
                    "synced": probe.get("healthy", False),
                    "healthStatus": (
                        "OPERATIONAL" if probe.get("healthy") else "DEGRADED"
                    ),
                    "dataSource": "live_http_probe",
                    "probe": probe,
                }
            )
        elif target in {
            "OmegaUltra",
            "InfinitePrime",
            "QUEST",
            "Passport",
            "Symbolic",
            "UniversalRegistry",
            "LifeBridge",
        }:
            if target == "LifeBridge":
                try:
                    from korenet_infrastructure.bridges.life_bridge.sovereign_stack_integration import (
                        probe_life_bridge_health,
                    )

                    lb = probe_life_bridge_health(correlation_id=cid)
                    entry.update(
                        {
                            "synced": bool(lb.get("healthy")),
                            "healthStatus": lb.get("status", "DEGRADED"),
                            "dataSource": lb.get("dataSource", "life_bridge_sovereign"),
                            "probe": lb,
                        }
                    )
                except Exception as exc:
                    entry["error"] = str(exc)
            else:
                entry.update(
                    {
                        "synced": False,
                        "healthStatus": "DECLARED_NOT_PROBED",
                        "dataSource": "portal_sovereign_profile",
                        "activation": sovereign_activation_flags(),
                    }
                )
        sync_results.append(entry)

    crm_ncd = {
        "ncd": probe_portal("ncd", path="/api/apex/integration-status"),
        "crm": probe_portal("crm", path="/api/apex/integration-status"),
    }

    return {
        "success": True,
        "operation": "CROSS_INTEGRATE",
        "correlationId": cid,
        "targetsSynced": sum(1 for r in sync_results if r.get("synced")),
        "targetsTotal": len(sync_results),
        "results": sync_results,
        "crmNcdFederation": crm_ncd,
        "integratedAt": _utc_now(),
    }


def monitor(*, correlation_id: str | None = None) -> dict[str, Any]:
    cid = correlation_id or str(uuid.uuid4())
    probes = probe_all_portals(integration=False)
    integration = probe_all_portals(integration=True)
    live = sum(1 for p in probes if p.get("healthy"))
    degraded = [p["key"] for p in probes if not p.get("healthy")]
    return {
        "success": True,
        "operation": "MONITOR",
        "correlationId": cid,
        "status": "OPERATIONAL" if live == len(probes) else "DEGRADED",
        "portalsLive": live,
        "portalsTotal": len(probes),
        "degradedPortals": degraded,
        "healthProbes": probes,
        "integrationProbes": integration,
        "monitoredAt": _utc_now(),
    }


def deploy(*, correlation_id: str | None = None) -> dict[str, Any]:
    cid = correlation_id or str(uuid.uuid4())
    reg = _load_registry()
    deploy_cfg = reg.get("deploy") or {}
    manifests = deploy_cfg.get("k8sManifests") or []
    resolved = []
    for rel in manifests:
        path = _REPO_ROOT / rel
        resolved.append(
            {
                "manifest": rel,
                "exists": path.is_file(),
                "absolutePath": str(path),
            }
        )
    return {
        "success": all(m.get("exists") for m in resolved) if resolved else True,
        "operation": "DEPLOY",
        "correlationId": cid,
        "manifests": resolved,
        "scripts": deploy_cfg.get("scripts") or [],
        "note": "Manifest inventory only - apply via kubectl/helm in CI or runbook gate.",
        "deployAt": _utc_now(),
    }


def orchestrate_cycle(
    *,
    correlation_id: str | None = None,
    phases: list[str] | None = None,
) -> dict[str, Any]:
    cid = correlation_id or str(uuid.uuid4())
    reg = _load_registry()
    phase_list = (
        phases
        or reg.get("orchestrationPhases")
        or [
            "ENHANCE",
            "VALIDATE",
            "CROSS_INTEGRATE",
            "MONITOR",
            "DEPLOY",
        ]
    )
    phase_results: dict[str, Any] = {}
    for phase in phase_list:
        key = phase.upper()
        if key == "ENHANCE":
            phase_results[key] = enhance(correlation_id=cid)
        elif key == "VALIDATE":
            phase_results[key] = validate(correlation_id=cid)
        elif key == "CROSS_INTEGRATE":
            phase_results[key] = cross_integrate(correlation_id=cid)
        elif key == "MONITOR":
            phase_results[key] = monitor(correlation_id=cid)
        elif key == "DEPLOY":
            phase_results[key] = deploy(correlation_id=cid)
        elif key == "ORCHESTRATE":
            phase_results[key] = {"operation": "ORCHESTRATE", "nested": True}

    overall_valid = phase_results.get("VALIDATE", {}).get("valid", False)
    return {
        "success": overall_valid,
        "operation": "ORCHESTRATE",
        "correlationId": cid,
        "phases": phase_list,
        "phaseResults": phase_results,
        "orchestratedAt": _utc_now(),
    }


def orchestrate_triple_validate_monitor_deploy(
    *,
    correlation_id: str | None = None,
    repeat: int = 3,
) -> dict[str, Any]:
    """Run validate -> monitor -> deploy repeat times (default 3)."""
    cid = correlation_id or str(uuid.uuid4())
    reg = _load_registry()
    cfg = reg.get("validateMonitorDeploy") or {}
    cycles = int(cfg.get("repeat") or repeat)
    fail_closed = bool(cfg.get("failClosed", True))

    cycle_results: list[dict[str, Any]] = []
    all_valid = True
    for i in range(cycles):
        cycle_cid = f"{cid}-cycle-{i + 1}"
        val = validate(correlation_id=cycle_cid, fail_closed=fail_closed)
        mon = monitor(correlation_id=cycle_cid)
        dep = deploy(correlation_id=cycle_cid)
        cycle_ok = (
            val.get("valid", False)
            and mon.get("success", False)
            and dep.get("success", False)
        )
        all_valid = all_valid and cycle_ok
        cycle_results.append(
            {
                "cycle": i + 1,
                "correlationId": cycle_cid,
                "valid": val.get("valid"),
                "monitorStatus": mon.get("status"),
                "deploySuccess": dep.get("success"),
                "cycleSuccess": cycle_ok,
                "validate": val,
                "monitor": mon,
                "deploy": dep,
            }
        )

    return {
        "success": all_valid or not fail_closed,
        "operation": "TRIPLE_VALIDATE_MONITOR_DEPLOY",
        "correlationId": cid,
        "cycles": cycles,
        "allCyclesValid": all_valid,
        "cycleResults": cycle_results,
        "passportTier": CANONICAL_PASSPORT_TIER,
        "completedAt": _utc_now(),
    }
