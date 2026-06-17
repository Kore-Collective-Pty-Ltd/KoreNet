"""BPM workflow bridge for sovereign/vault ecosystem orchestration (FastAPI parity with .NET WorkflowEngine)."""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

logger = logging.getLogger("KoreNet.EcosystemBpmBridge")

GODMODE_MODIFIERS: Dict[str, Any] = {
    "omega777": {
        "version": "7.7.7",
        "gfoCode": "777",
        "sovereignMode": "ETERNAL_GODMODE",
    },
    "omegaUltra": "PNR_ARMED_MAD_FILTERED",
    "supremeSatoshi": "BTC_TREASURY_ANCHORED",
    "eternalLife": "IMMUTABLE_LIFE_CHAIN",
    "eternalGenesis": "GENESIS_ORCHESTRATION",
    "infinitePrime": "INFINITE_PRIME_PASSPORT",
    "oneKore": "MILITARY_ONEKORE_HQ",
}


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _workflow_id(prefix: str = "WF") -> str:
    return f"{prefix}-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S%f')}"


def start_orchestration_workflow(
    *,
    ecosystem_id: str,
    correlation_id: str,
    phases: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Record durable BPM orchestration envelope (bus publish is CI/runtime wired on .NET side)."""
    phase_list = phases or [
        "ENHANCE",
        "VALIDATE",
        "REGULATORY_VALIDATE",
        "LIFE_GATE",
        "LIFE_LADDER",
        "TOPOLOGY_HYDRATION_STATUS",
        "CROSS_INTEGRATE",
        "ORCHESTRATE",
        "MONITOR",
        "DEPLOY",
    ]
    wf_id = _workflow_id()
    logger.info(
        "BPM orchestration workflow started ecosystem=%s correlationId=%s workflowId=%s phases=%d",
        ecosystem_id,
        correlation_id,
        wf_id,
        len(phase_list),
    )
    return {
        "started": True,
        "workflowId": wf_id,
        "workflowType": "SOVEREIGN_ECOSYSTEM_ORCHESTRATE",
        "phases": phase_list,
        "topic": "korenet.workflow.sovereign-ecosystem",
        "sovereignModifiers": GODMODE_MODIFIERS,
        "startedAt": _utc_now(),
    }


def start_cross_integration_workflow(
    *,
    ecosystem_id: str,
    correlation_id: str,
    targets: Optional[List[str]] = None,
) -> Dict[str, Any]:
    resolved = targets or [
        "KoreChain",
        "KoreBridge",
        "KoreOracle",
        "MasterVault",
        "KoreSettlement",
        "Omega777",
        "Sentinel",
    ]
    wf_id = _workflow_id()
    phase_labels = [f"CROSS_{t.upper()}" for t in resolved]
    return {
        "started": True,
        "workflowId": wf_id,
        "workflowType": "SOVEREIGN_ECOSYSTEM_CROSS_INTEGRATE",
        "phases": phase_labels,
        "targets": resolved,
        "topic": "korenet.workflow.sovereign-cross-integrate",
        "sovereignModifiers": GODMODE_MODIFIERS,
        "startedAt": _utc_now(),
    }


def start_treasury_release_workflow(
    *,
    vault_id: str,
    payment_id: str,
    uetr: str,
    correlation_id: Optional[str] = None,
) -> Dict[str, Any]:
    cid = correlation_id or str(uuid.uuid4())
    wf_id = _workflow_id("TR")
    phases = [
        "TREASURY_RELEASE_GATE",
        "VAULT_SEAL",
        "ULL_BROADCAST",
        "SETTLEMENT_COMPLETE",
    ]
    return {
        "started": True,
        "workflowId": wf_id,
        "workflowType": "TREASURY_RELEASE_SOVEREIGN_GATE",
        "phases": phases,
        "vaultId": vault_id,
        "paymentId": payment_id,
        "uetr": uetr,
        "correlationId": cid,
        "topic": "korenet.workflow.treasury-release",
        "sovereignModifiers": GODMODE_MODIFIERS,
        "startedAt": _utc_now(),
    }


def attach_monitoring(
    *, correlation_id: str, workflow_id: Optional[str] = None
) -> Dict[str, Any]:
    return {
        "correlationId": correlation_id,
        "workflowId": workflow_id,
        "workflowStatus": "RUNNING" if workflow_id else None,
        "sovereignModifiers": GODMODE_MODIFIERS,
        "monitoredAt": _utc_now(),
    }


def start_institution_flow(
    *,
    flow_type: str,
    institution_id: str,
    correlation_id: Optional[str] = None,
    context: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Parity helper for sovereign institution BPM + two-way comms."""
    from korenet_infrastructure.sovereign.bpm_sovereign_orchestrator import (
        get_bpm_sovereign_orchestrator,
    )

    cid = correlation_id or str(uuid.uuid4())
    return get_bpm_sovereign_orchestrator().start_flow(
        flow_type,
        institution_id=institution_id,
        correlation_id=cid,
        context=context or {},
    )
