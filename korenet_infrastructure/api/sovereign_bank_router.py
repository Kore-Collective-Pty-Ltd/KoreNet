"""Evidence-gated Sovereign Bank Connectivity Factory orchestration surface."""

from __future__ import annotations

import json
import uuid
from pathlib import Path
from typing import Any, Dict, Mapping

from fastapi import APIRouter, Body, Depends, HTTPException

from korenet_infrastructure.api._sovereign_gate import emit_error_event, utc_now
from korenet_infrastructure.middleware.auth_middleware import bearer_auth_dependency


router = APIRouter(
    prefix="/api/korenet/orchestrator/sovereign-bank",
    tags=["Sovereign Bank Connectivity"],
)

CARD_PATH = (
    Path(__file__).resolve().parents[2]
    / "config"
    / "releases"
    / "777"
    / "777_sovereign_bank_connectivity_card.v1.json"
)

SUPPORTED_VERBS = {
    "korenet.sovereign.bank.install",
    "korenet.sovereign.bank.go_live",
}

PRODUCTION_GATES = (
    "sovereignPlane",
    "organizationOV",
    "bankPKI",
    "apim",
    "outboundMtls",
    "inboundMtls",
    "usettle",
    "iso20022",
    "uatCertification",
    "bankApproval",
    "externalCreditEvidence",
    "reconciliation",
)


def _merged_payload(payload: Mapping[str, Any]) -> Dict[str, Any]:
    result = dict(payload)
    value = payload.get("value")
    if isinstance(value, Mapping):
        result.update({key: val for key, val in value.items() if key != "action"})
        action = value.get("action")
        if isinstance(action, Mapping):
            data = action.get("data")
            if isinstance(data, Mapping):
                result.update(data)
            if action.get("verb"):
                result["verb"] = action["verb"]
    return result


def _evidence(payload: Mapping[str, Any]) -> tuple[Dict[str, bool], list[str]]:
    raw_gates = payload.get("gates")
    gates: Dict[str, bool] = {}
    missing: list[str] = []

    if not isinstance(raw_gates, Mapping):
        raw_gates = {}
    for gate in PRODUCTION_GATES:
        value = raw_gates.get(gate)
        gates[gate] = value is True or str(value).strip().lower() in {"true", "pass", "verified"}
        if not gates[gate]:
            missing.append(gate)
    return gates, missing


def _verified_external_evidence(value: Any) -> tuple[list[Dict[str, Any]], list[str]]:
    if not isinstance(value, list):
        return [], ["Authenticated external evidence references are required"]

    verified: list[Dict[str, Any]] = []
    reasons: list[str] = []
    for index, reference in enumerate(value):
        if not isinstance(reference, Mapping):
            reasons.append(f"Evidence reference {index} must be an authenticated evidence object")
            continue
        evidence_id = str(reference.get("evidenceId") or "").strip()
        sha256 = str(reference.get("sha256") or "").strip().lower()
        issuer = str(reference.get("issuer") or "").strip()
        status = str(reference.get("status") or "").strip().lower()
        gate = str(reference.get("gate") or "").strip()
        if (
            not evidence_id
            or len(sha256) != 64
            or any(ch not in "0123456789abcdef" for ch in sha256)
            or not issuer
            or status != "verified"
            or gate not in PRODUCTION_GATES
        ):
            reasons.append(
                f"Evidence reference {index} is missing issuer, SHA-256, gate, evidenceId or verified status"
            )
            continue
        verified.append({
            "evidenceId": evidence_id,
            "sha256": sha256,
            "issuer": issuer,
            "status": status,
            "gate": gate,
        })
    return verified, reasons


def _evaluate(payload: Mapping[str, Any]) -> Dict[str, Any]:
    merged = _merged_payload(payload)
    correlation_id = str(
        merged.get("correlationId")
        or merged.get("correlation_id")
        or f"SBC-{uuid.uuid4().hex[:16].upper()}"
    )
    verb = str(
        merged.get("verb")
        or merged.get("action")
        or "korenet.sovereign.bank.install"
    )
    if verb not in SUPPORTED_VERBS:
        raise HTTPException(status_code=400, detail="Unsupported sovereign-bank verb")

    gates, missing = _evidence(merged)
    install_mode = str(merged.get("installMode") or "validate")
    bank_profile = str(merged.get("bankProfile") or "UNKNOWN")
    bank_environment = str(merged.get("bankEnvironment") or "UNKNOWN")

    external_refs, evidence_errors = _verified_external_evidence(
        merged.get("evidenceReferences")
    )

    if verb == "korenet.sovereign.bank.go_live":
        if missing:
            decision = "HOLD"
            runbook_id = None
            blocking = [
                f"Missing or unverified production gate: {gate}"
                for gate in missing
            ]
        elif bank_profile == "UNKNOWN" or bank_environment == "UNKNOWN":
            decision = "HOLD"
            runbook_id = None
            blocking = ["Bank profile and bank environment are required"]
        elif evidence_errors or not external_refs:
            decision = "HOLD"
            runbook_id = None
            blocking = evidence_errors or ["Authenticated external evidence references are required"]
        else:
            decision = "READY_FOR_HUMAN_CONFIRMATION"
            runbook_id = "RB-SOVEREIGN-BANK-GO-LIVE-777"
            blocking = []
    else:
        if install_mode not in {"validate", "reconcile", "reconcile-and-go-live"}:
            decision = "HOLD"
            blocking = ["Unsupported deployment mode"]
            runbook_id = None
        else:
            decision = "PROPOSED"
            runbook_id = "RB-SOVEREIGN-BANK-INSTALL-777"
            blocking = [
                f"Missing or unverified production gate: {gate}"
                for gate in missing
            ]

    return {
        "success": True,
        "eventType": "sovereign-bank.connectivity.evaluated",
        "correlationId": correlation_id,
        "timestampUtc": utc_now(),
        "releaseClass": "777",
        "scope": "sovereign-bank-connectivity",
        "verb": verb,
        "bankProfile": bank_profile,
        "bankEnvironment": bank_environment,
        "decision": decision,
        "blockingReasons": blocking,
        "gates": gates,
        "evidenceReferences": external_refs,
        "runbookId": runbook_id,
        "confirmationPhrase": (
            f"CONFIRM RUNBOOK EXECUTION: {runbook_id}" if runbook_id else None
        ),
        "executionPerformed": False,
        "rollbackRequired": True,
        "runtimeReadbackRequired": True,
        "omegaCapabilityCount": 77,
    }


@router.get("/health")
async def sovereign_bank_health() -> Dict[str, Any]:
    return {
        "success": True,
        "service": "sovereign-bank-connectivity",
        "verbs": sorted(SUPPORTED_VERBS),
        "mode": "EVIDENCE_GATED_NO_DIRECT_EXECUTION",
        "omegaCapabilityCount": 77,
    }


@router.get("/card")
async def sovereign_bank_card(
    auth: Dict[str, Any] = Depends(bearer_auth_dependency),
) -> Dict[str, Any]:
    correlation_id = f"SBC-CARD-{uuid.uuid4().hex[:12].upper()}"
    try:
        card = json.loads(CARD_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        event = emit_error_event(
            code="SOVEREIGN_BANK_CARD_INVALID",
            message="Sovereign Bank card contract is unavailable or invalid",
            category="infrastructure",
            correlation_id=correlation_id,
            source="KoreNet.API.sovereign-bank",
            severity="HIGH",
            context={"cardPath": str(CARD_PATH), "errorType": type(exc).__name__},
        )
        raise HTTPException(status_code=503, detail=event["error"]) from exc

    return {
        "success": True,
        "eventType": "sovereign-bank.card.loaded",
        "correlationId": correlation_id,
        "timestampUtc": utc_now(),
        "card": card,
        "cardContract": str(CARD_PATH),
        "executionBoundary": "runbook-proposal-and-evidence-validation-only",
    }


@router.post("/status")
async def sovereign_bank_status(
    payload: Dict[str, Any] = Body(default_factory=dict),
    auth: Dict[str, Any] = Depends(bearer_auth_dependency),
) -> Dict[str, Any]:
    return _evaluate(payload)


@router.post("/invoke")
async def sovereign_bank_invoke(
    payload: Dict[str, Any] = Body(...),
    auth: Dict[str, Any] = Depends(bearer_auth_dependency),
) -> Dict[str, Any]:
    try:
        result = _evaluate(payload)
    except HTTPException:
        raise
    except Exception as exc:
        correlation_id = f"SBC-ERR-{uuid.uuid4().hex[:12].upper()}"
        emit_error_event(
            code="SOVEREIGN_BANK_EVALUATION_FAILED",
            message="Sovereign Bank evaluation failed",
            category="infrastructure",
            correlation_id=correlation_id,
            source="KoreNet.API.sovereign-bank",
            severity="HIGH",
            context={"errorType": type(exc).__name__},
        )
        return {
            "statusCode": 500,
            "type": "application/vnd.microsoft.error",
            "value": {
                "code": "SovereignBankEvaluationFailed",
                "message": "The evidence evaluation failed; no mutation was performed.",
                "correlationId": correlation_id,
            },
        }

    facts = [
        {"title": "Decision", "value": result["decision"]},
        {"title": "Correlation", "value": result["correlationId"]},
        {"title": "Bank", "value": result["bankProfile"]},
        {"title": "Environment", "value": result["bankEnvironment"]},
        {"title": "Execution", "value": "Not performed"},
    ]
    for reason in result["blockingReasons"][:8]:
        facts.append({"title": "Hold", "value": reason})

    return {
        "statusCode": 200,
        "type": "application/vnd.microsoft.card.adaptive",
        "value": {
            "type": "AdaptiveCard",
            "version": "1.5",
            "body": [
                {
                    "type": "TextBlock",
                    "text": "Sovereign Bank Connectivity — evidence-gated status",
                    "weight": "Bolder",
                    "size": "Medium",
                },
                {"type": "FactSet", "facts": facts},
                {
                    "type": "TextBlock",
                    "text": "No certificate issuance, deployment, bank credential provisioning, or go-live action was performed.",
                    "wrap": True,
                    "isSubtle": True,
                },
            ],
        },
        "orchestration": result,
    }
