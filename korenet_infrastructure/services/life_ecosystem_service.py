"""LIFE ladder ecosystem integration - Liquidity, Identity, Finality, Evidence."""

from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords

import logging
import os
from dataclasses import asdict
from typing import Any, Dict, List, Optional

from korenet_infrastructure.sovereign.life_ladder_probe import (
    REQUIRED_CONFIRMATION,
    LifeLadderProbeResult,
    probe_single_rung,
    run_life_ladder_probe,
)

logger = logging.getLogger("KoreNet.LifeEcosystem")

RUNBOOK_ID = "sovereign-cutover-v1"
RUNG_NAMES = {
    "L": "Liquidity",
    "I": "Identity",
    "F": "Finality",
    "E": "Evidence",
}


def _probe_env() -> Dict[str, str]:
    env = dict(os.environ)
    env.setdefault("KIP_SKIP_LIVE_HANDSHAKE", "1")
    env.setdefault("LIFE_SKIP_KUBECTL", "1")
    return env


def life_ladder_snapshot(
    *,
    correlation_id: Optional[str] = None,
    seal_evidence: bool = False,
) -> Dict[str, Any]:
    """Full LIFE ladder probe (all four rungs)."""
    try:
        result = run_life_ladder_probe(
            correlation_id=correlation_id,
            env=_probe_env(),
            seal_evidence=seal_evidence,
        )
        payload = result.to_dict()
        payload["source"] = "life_ladder_probe"
        payload["available"] = True
        return payload
    except Exception as exc:
        logger.debug("LIFE ladder probe failed: %s", exc)
        return {
            "source": "life_ladder_probe",
            "available": False,
            "correlationId": correlation_id,
            "error": str(exc),
        }


def life_rung_snapshot(rung: str, *, correlation_id: Optional[str] = None) -> Dict[str, Any]:
    """Probe a single LIFE rung."""
    try:
        env = _probe_env()
        if correlation_id:
            env["LIFE_PROBE_CORRELATION_ID"] = correlation_id
        result = probe_single_rung(rung, env=env)
        return {
            "source": "life_ladder_probe",
            "available": True,
            "correlationId": correlation_id,
            "rung": asdict(result),
        }
    except Exception as exc:
        return {
            "source": "life_ladder_probe",
            "available": False,
            "correlationId": correlation_id,
            "rungKey": rung.upper(),
            "error": str(exc),
        }


def life_ladder_dashboard(*, correlation_id: Optional[str] = None) -> Dict[str, Any]:
    """Dashboard view of LIFE ladder posture."""
    snap = life_ladder_snapshot(correlation_id=correlation_id, seal_evidence=False)
    if not snap.get("available"):
        return {
            "success": False,
            "correlationId": correlation_id,
            "available": False,
            "error": snap.get("error"),
        }

    rung_status = snap.get("lifeLadder") or {}
    rungs = snap.get("rungs") or []
    return {
        "success": True,
        "correlationId": snap.get("correlationId"),
        "available": True,
        "allGreen": snap.get("allGreen"),
        "armedForCutover": snap.get("armedForCutover"),
        "lifeLadder": rung_status,
        "rungSummary": {
            key: {
                "name": RUNG_NAMES.get(key, key),
                "status": rung_status.get(key),
                "healthy": next(
                    (r.get("healthy") for r in rungs if r.get("rung") == key),
                    rung_status.get(key) == "GREEN",
                ),
            }
            for key in ("L", "I", "F", "E")
        },
        "blockingFindings": snap.get("blockingFindings") or [],
        "requiredRungs": list(RUNG_NAMES.keys()),
        "runbookId": RUNBOOK_ID,
        "requiredConfirmation": REQUIRED_CONFIRMATION,
    }


def life_cutover_gate_status(*, correlation_id: Optional[str] = None) -> Dict[str, Any]:
    """Cutover gate status derived from LIFE ladder (fail-closed)."""
    dash = life_ladder_dashboard(correlation_id=correlation_id)
    armed = bool(dash.get("armedForCutover"))
    return {
        "success": armed,
        "correlationId": dash.get("correlationId"),
        "armedForCutover": armed,
        "allGreen": dash.get("allGreen"),
        "gateStatus": "OPEN" if armed else "CLOSED",
        "runbookId": RUNBOOK_ID,
        "requiredConfirmation": REQUIRED_CONFIRMATION,
        "lifeLadder": dash.get("lifeLadder"),
        "blockingFindings": dash.get("blockingFindings") or [],
        "failClosed": True,
    }


def validate_life_ladder(
    *,
    correlation_id: Optional[str] = None,
    fail_closed: bool = True,
    allow_amber: Optional[bool] = None,
) -> Dict[str, Any]:
    """Validate LIFE ladder; sovereign cutover requires all rungs GREEN."""
    env = _probe_env()
    if allow_amber is not None:
        env["LIFE_ALLOW_AMBER"] = "1" if allow_amber else "0"
    if correlation_id:
        env["LIFE_PROBE_CORRELATION_ID"] = correlation_id

    try:
        result: LifeLadderProbeResult = run_life_ladder_probe(
            correlation_id=correlation_id,
            env=env,
            seal_evidence=False,
        )
        checks: List[Dict[str, Any]] = []
        for rung in result.rungs:
            checks.append(
                {
                    "check": f"life_rung_{rung.rung.lower()}",
                    "rung": rung.rung,
                    "name": rung.name,
                    "valid": rung.status == "GREEN",
                    "status": rung.status,
                    "findings": rung.findings,
                }
            )
        checks.append(
            {
                "check": "life_all_green",
                "valid": result.all_green,
                "status": "GREEN" if result.all_green else "FAILED",
            }
        )
        checks.append(
            {
                "check": "life_cutover_gate",
                "valid": result.armed_for_cutover,
                "status": "OPEN" if result.armed_for_cutover else "CLOSED",
            }
        )

        all_valid = result.armed_for_cutover
        return {
            "success": all_valid or not fail_closed,
            "valid": all_valid,
            "status": "VALIDATED" if all_valid else "LIFE_GATE_BLOCKED",
            "correlationId": result.correlation_id,
            "allGreen": result.all_green,
            "armedForCutover": result.armed_for_cutover,
            "lifeLadder": {r.rung: r.status for r in result.rungs},
            "blockingFindings": result.blocking_findings,
            "checks": checks,
            "dashboard": life_ladder_dashboard(correlation_id=result.correlation_id),
            "runbookId": RUNBOOK_ID,
            "requiredConfirmation": REQUIRED_CONFIRMATION,
        }
    except Exception as exc:
        logger.debug("LIFE validation failed: %s", exc)
        return {
            "success": not fail_closed,
            "valid": False,
            "status": "LIFE_PROBE_ERROR",
            "correlationId": correlation_id,
            "error": str(exc),
            "checks": [{"check": "life_probe", "valid": False, "error": str(exc)}],
        }
