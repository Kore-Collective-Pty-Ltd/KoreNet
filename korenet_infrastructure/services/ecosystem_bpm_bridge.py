# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""BPM workflow bridge for sovereign/vault ecosystem orchestration (FastAPI parity with .NET WorkflowEngine)."""

from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from korenet_infrastructure.services.scaffold_persistence import ScaffoldStore

logger = logging.getLogger("KoreNet.EcosystemBpmBridge")

_WORKFLOW_STORE = ScaffoldStore("ecosystem_bpm_workflows")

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


def _persist_workflow(workflow_id: str, payload: Dict[str, Any]) -> None:
    payload = {**payload, "workflowId": workflow_id, "persistedAt": _utc_now()}
    _WORKFLOW_STORE.upsert(workflow_id, payload)
    _WORKFLOW_STORE.append_audit("WORKFLOW_STARTED", workflow_id, payload)


def get_workflow(workflow_id: str) -> Optional[Dict[str, Any]]:
    return _WORKFLOW_STORE.get(workflow_id)


def list_workflows(workflow_type: Optional[str] = None) -> List[Dict[str, Any]]:
    items = _WORKFLOW_STORE.list_all()
    if workflow_type:
        return [w for w in items if w.get("workflowType") == workflow_type]
    return items


def _start_bpm_instance(workflow_type: str, subject: str, context: Dict[str, Any]) -> Optional[str]:
    """Start a Business Suite BPM instance when sovereign definitions exist."""
    try:
        from korenet_infrastructure.api.business_suite.bpm_seed import ensure_sovereign_bpm_definitions
        from korenet_infrastructure.api.business_suite.bpm_router import (
            _DEFS,
            _INSTANCES,
        )

        ensure_sovereign_bpm_definitions()
        definitions = _DEFS.list()
        definition_id = None
        for definition in definitions:
            if definition.get("name", "").upper().replace(" ", "_") == workflow_type.upper():
                definition_id = definition.get("definition_id")
                break
        if not definition_id and definitions:
            definition_id = definitions[0].get("definition_id")
        if not definition_id:
            logger.warning("BPM instance start skipped — no definition for %s", workflow_type)
            return None
        instance = _INSTANCES.create(
            {
                "definition_id": definition_id,
                "subject": subject,
                "context": {**context, "orchestrationMode": "LIVE"},
                "current_state": _DEFS.get(definition_id)["initial_state"],
                "status": "running",
                "history": [],
            },
            alert=True,
        )
        return instance.get("instance_id")
    except Exception as exc:  # noqa: BLE001
        logger.warning("BPM instance start skipped: %s", exc)
        return None


def start_orchestration_workflow(
    *,
    ecosystem_id: str,
    correlation_id: str,
    phases: Optional[List[str]] = None,
    workflow_type: str = "SOVEREIGN_ECOSYSTEM_ORCHESTRATE",
) -> Dict[str, Any]:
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
    result = {
        "started": True,
        "workflowId": wf_id,
        "workflowType": workflow_type,
        "phases": phase_list,
        "topic": "korenet.workflow.sovereign-ecosystem",
        "sovereignModifiers": GODMODE_MODIFIERS,
        "orchestrationMode": "LIVE",
        "startedAt": _utc_now(),
        "ecosystemId": ecosystem_id,
        "correlationId": correlation_id,
    }
    instance_id = _start_bpm_instance(
        workflow_type,
        f"{ecosystem_id}-orchestrate",
        {"correlationId": correlation_id, "phases": phase_list},
    )
    if instance_id:
        result["bpmInstanceId"] = instance_id
    _persist_workflow(wf_id, result)
    return result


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
    result = {
        "started": True,
        "workflowId": wf_id,
        "workflowType": "SOVEREIGN_ECOSYSTEM_CROSS_INTEGRATE",
        "phases": phase_labels,
        "targets": resolved,
        "topic": "korenet.workflow.sovereign-cross-integrate",
        "sovereignModifiers": GODMODE_MODIFIERS,
        "startedAt": _utc_now(),
        "ecosystemId": ecosystem_id,
        "correlationId": correlation_id,
    }
    instance_id = _start_bpm_instance(
        "SOVEREIGN_ECOSYSTEM_CROSS_INTEGRATE",
        f"{ecosystem_id}-cross-integrate",
        {"correlationId": correlation_id, "targets": resolved},
    )
    if instance_id:
        result["bpmInstanceId"] = instance_id
    _persist_workflow(wf_id, result)
    return result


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
        "CUSTOMER_VISIBLE",
        "SPENDABLE",
    ]
    result = {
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
    instance_id = _start_bpm_instance(
        "TREASURY_RELEASE_SOVEREIGN_GATE",
        f"treasury-{vault_id}-{payment_id}",
        {"vaultId": vault_id, "paymentId": payment_id, "uetr": uetr, "correlationId": cid},
    )
    if instance_id:
        result["bpmInstanceId"] = instance_id
    _persist_workflow(wf_id, result)
    return result


def persist_treasury_release_workflow(
    workflow: Dict[str, Any],
    *,
    payment_reference: str,
    bank_code: str = "FNB",
    amount: float = 0.0,
    currency: str = "ZAR",
    restore_visibility: bool = True,
    enable_spendability: bool = True,
) -> Dict[str, Any]:
    """Persist payroll/emergency release metadata and link to visibility layer."""
    wf_id = workflow.get("workflowId") or _workflow_id("TR")
    enriched = {
        **workflow,
        "workflowId": wf_id,
        "paymentReference": payment_reference,
        "bankCode": bank_code,
        "amount": amount,
        "currency": currency,
        "restoreVisibility": restore_visibility,
        "enableSpendability": enable_spendability,
        "customerLayer": "VISIBLE",
        "apoPipeline": "VISIBLE->DEPENDABLE->AVAILABLE->NOT_EVIDENCED",
    }
    _persist_workflow(wf_id, enriched)
    if restore_visibility or enable_spendability:
        try:
            from korenet_infrastructure.services.scaffold_persistence import ScaffoldStore

            vis_store = ScaffoldStore("visibility_operations")
            op_id = f"LIFT-{payment_reference}"
            vis_store.upsert(
                op_id,
                {
                    "operation_id": op_id,
                    "payment_reference": payment_reference,
                    "workflow_id": wf_id,
                    "bank_code": bank_code,
                    "amount": amount,
                    "currency": currency,
                    "restore_visibility": restore_visibility,
                    "enable_spendability": enable_spendability,
                    "status": "NOT_EVIDENCED",
                    "visibility": "restored" if restore_visibility else "partial",
                    "spendability": "enabled" if enable_spendability else "pending",
                    "timestamp": _utc_now(),
                },
            )
            enriched["visibilityOperationId"] = op_id
        except Exception as exc:  # noqa: BLE001
            logger.warning("Visibility persist failed for %s: %s", payment_reference, exc)
    return enriched


def attach_monitoring(
    *, correlation_id: str, workflow_id: Optional[str] = None
) -> Dict[str, Any]:
    status = None
    if workflow_id:
        stored = get_workflow(workflow_id)
        status = stored.get("status") if stored else "RUNNING"
    active = list_workflows()
    return {
        "correlationId": correlation_id,
        "workflowId": workflow_id,
        "workflowStatus": status or ("RUNNING" if workflow_id else None),
        "sovereignModifiers": GODMODE_MODIFIERS,
        "activeWorkflowCount": len(active),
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
