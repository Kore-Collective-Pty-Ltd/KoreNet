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

SOVEREIGN_PLANE_FIELDS = (
    "sovereignControlPlane",
    "sovereignCloudRegion",
    "sovereignTenantId",
    "sovereignSubscriptionId",
    "sovereignResourceGroup",
    "sovereignVnetResourceId",
)

MICROSOFT_PAIRING_FIELDS = (
    "azureApimResourceId",
    "azureApimGatewayUrl",
    "azureKeyVaultResourceId",
    "azureManagedIdentityId",
)

CERTIFICATE_FIELDS = (
    "profiles",
    "certificateEnvironment",
    "legalOrganizationName",
    "country",
    "csrSubjectDN",
)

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

# Every section button on the card is an evidence-gated evaluation, never a
# mutation surface. ``kind`` controls the terminal decision:
#   validate — VALIDATED when required inputs (and any evidence gates) pass
#   propose  — PROPOSED + runbook/confirmation phrase; execution stays in the
#              registered runbook-executor path
#   certify  — READY_FOR_HUMAN_CONFIRMATION only with full gate + evidence set
ACTION_SPECS: Dict[str, Dict[str, Any]] = {
    "SOVEREIGN_PLANE_VALIDATE": {
        "kind": "validate",
        "label": "Sovereign control-plane validation",
        "required": SOVEREIGN_PLANE_FIELDS,
    },
    "SOVEREIGN_MICROSOFT_PAIR": {
        "kind": "propose",
        "label": "Sovereign cloud / Microsoft pairing",
        "runbookId": "RB-SOVEREIGN-MS-PAIR-777",
        "required": SOVEREIGN_PLANE_FIELDS + MICROSOFT_PAIRING_FIELDS,
    },
    "MS_PAIRING_VALIDATE": {
        "kind": "validate",
        "label": "Microsoft pairing validation",
        "required": MICROSOFT_PAIRING_FIELDS,
    },
    "MS_KEYVAULT_PAIR": {
        "kind": "propose",
        "label": "Key Vault / Managed HSM pairing",
        "runbookId": "RB-SOVEREIGN-KEYVAULT-PAIR-777",
        "required": ("azureKeyVaultResourceId", "azureManagedIdentityId"),
    },
    "MS_APIM_PAIR": {
        "kind": "propose",
        "label": "APIM pairing",
        "runbookId": "RB-SOVEREIGN-APIM-PAIR-777",
        "required": (
            "azureApimResourceId",
            "azureApimGatewayUrl",
            "azureManagedIdentityId",
        ),
    },
    "CERT_PROFILES_VALIDATE": {
        "kind": "validate",
        "label": "Certificate profile validation",
        "required": CERTIFICATE_FIELDS,
    },
    "CERTIFICATE_FACTORY_GENERATE": {
        "kind": "propose",
        "label": "Certificate key + CSR generation",
        "runbookId": "RB-SOVEREIGN-BANK-CERT-GENERATE-777",
        "required": CERTIFICATE_FIELDS,
    },
    "CERT_CA_PACKAGE_BUILD": {
        "kind": "propose",
        "label": "CA signing package build",
        "runbookId": "RB-SOVEREIGN-BANK-CA-PACKAGE-777",
        "required": CERTIFICATE_FIELDS,
        "evidenceGates": ("bankPKI",),
    },
    "CERT_CA_SUBMIT": {
        "kind": "propose",
        "label": "CA submission",
        "runbookId": "RB-SOVEREIGN-BANK-CA-SUBMIT-777",
        "required": ("legalOrganizationName", "csrSubjectDN"),
        "evidenceGates": ("bankPKI",),
    },
    "CERT_SIGNED_IMPORT": {
        "kind": "propose",
        "label": "Signed certificate import",
        "runbookId": "RB-SOVEREIGN-BANK-CERT-IMPORT-777",
        "required": ("profiles", "certificateEnvironment"),
        "evidenceGates": ("bankPKI",),
    },
    "CERT_SIGNED_VALIDATE_ALL": {
        "kind": "validate",
        "label": "Signed certificate validation",
        "required": ("profiles", "certificateEnvironment"),
        "evidenceGates": ("bankPKI",),
    },
    "BANK_URL_VALIDATE": {
        "kind": "validate",
        "label": "Bank endpoint URL validation",
        "required": ("bankProfile", "bankEnvironment"),
    },
    "BANK_GATEWAY_PROVISION": {
        "kind": "propose",
        "label": "Bank gateway provisioning",
        "runbookId": "RB-SOVEREIGN-BANK-GATEWAY-777",
        "required": ("bankProfile", "bankEnvironment"),
        "evidenceGates": ("apim",),
    },
    "BANK_APIM_ROUTES_CONFIGURE": {
        "kind": "propose",
        "label": "APIM route configuration",
        "runbookId": "RB-SOVEREIGN-BANK-APIM-ROUTES-777",
        "required": ("bankProfile", "azureApimResourceId"),
        "evidenceGates": ("apim",),
    },
    "MS_APIM_CERT_BIND": {
        "kind": "propose",
        "label": "Bank certificate binding to APIM",
        "runbookId": "RB-SOVEREIGN-BANK-CERT-BIND-777",
        "required": ("outboundClientCertRef",),
        "evidenceGates": ("bankPKI", "apim"),
    },
    "BANK_TRUST_CONFIGURE": {
        "kind": "propose",
        "label": "Bank trust bundle configuration",
        "runbookId": "RB-SOVEREIGN-BANK-TRUST-777",
        "required": ("bankTrustBundleRef", "bankClientTrustRef"),
        "evidenceGates": ("bankPKI",),
    },
    "BANK_ENDPOINT_MTLS_TEST": {
        "kind": "validate",
        "label": "Bank endpoint mTLS test",
        "required": ("expectedBankHostname",),
        "evidenceGates": ("outboundMtls", "inboundMtls"),
    },
    "USETTLE_VALIDATE": {
        "kind": "validate",
        "label": "USETTLE routing validation",
        "required": ("bankProfile",),
    },
    "BANK_UAT_RUN": {
        "kind": "validate",
        "label": "Bank UAT run",
        "required": ("bankProfile", "bankEnvironment"),
        "evidenceGates": ("uatCertification", "outboundMtls", "inboundMtls"),
    },
    "SOVEREIGN_E2E_TEST": {
        "kind": "validate",
        "label": "End-to-end settlement test",
        "required": ("bankProfile",),
        "evidenceGates": ("usettle", "iso20022", "outboundMtls", "inboundMtls"),
    },
    "SETTLEMENT_VERIFY": {
        "kind": "validate",
        "label": "Settlement evidence verification",
        "required": (),
        "evidenceGates": ("reconciliation", "externalCreditEvidence", "usettle"),
    },
    "SOVEREIGN_EVIDENCE_VERIFY": {
        "kind": "validate",
        "label": "Sovereign evidence verification",
        "required": (),
        "verifyEvidenceRefs": True,
    },
    "PRODUCTION_CERTIFY": {
        "kind": "certify",
        "label": "Production certification",
        "runbookId": "RB-SOVEREIGN-BANK-PRODUCTION-CERTIFY-777",
        "required": ("bankProfile", "bankEnvironment"),
        "evidenceGates": PRODUCTION_GATES,
    },
}

CARD_ACTION_VERBS = frozenset(ACTION_SPECS)
EVALUATED_VERBS = SUPPORTED_VERBS | CARD_ACTION_VERBS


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
        gates[gate] = value is True or str(value).strip().lower() in {
            "true",
            "pass",
            "verified",
        }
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
            reasons.append(
                f"Evidence reference {index} must be an authenticated evidence object"
            )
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
        verified.append(
            {
                "evidenceId": evidence_id,
                "sha256": sha256,
                "issuer": issuer,
                "status": status,
                "gate": gate,
            }
        )
    return verified, reasons


def _field_present(value: Any) -> bool:
    if value is None:
        return False
    if isinstance(value, str):
        return bool(value.strip())
    if isinstance(value, (list, tuple, set, dict)):
        return bool(value)
    return True


def _evaluate_card_action(
    merged: Mapping[str, Any], verb: str, correlation_id: str
) -> Dict[str, Any]:
    spec = ACTION_SPECS[verb]
    kind = str(spec["kind"])
    label = str(spec["label"])

    blocking: list[str] = []
    for field in spec.get("required", ()):
        if not _field_present(merged.get(field)):
            blocking.append(f"Missing required input: {field}")

    evidence_refs: list[Dict[str, Any]] = []
    evidence_gates = tuple(spec.get("evidenceGates", ()))
    verify_refs_only = bool(spec.get("verifyEvidenceRefs"))
    if kind == "certify":
        _, missing_gate_flags = _evidence(merged)
        blocking.extend(
            f"Missing or unverified production gate: {gate}"
            for gate in missing_gate_flags
        )
    if evidence_gates or verify_refs_only:
        evidence_refs, evidence_errors = _verified_external_evidence(
            merged.get("evidenceReferences")
        )
        if verify_refs_only and not evidence_refs and not evidence_errors:
            evidence_errors = [
                "Authenticated external evidence references are required"
            ]
        blocking.extend(evidence_errors)
        covered = {str(ref.get("gate")) for ref in evidence_refs}
        for gate in evidence_gates:
            if gate not in covered:
                blocking.append(f"Missing verified external evidence for gate: {gate}")

    if kind == "certify":
        if blocking:
            decision = "HOLD"
            runbook_id = None
        else:
            decision = "READY_FOR_HUMAN_CONFIRMATION"
            runbook_id = str(spec["runbookId"])
    elif kind == "propose":
        if blocking:
            decision = "HOLD"
            runbook_id = None
        else:
            decision = "PROPOSED"
            runbook_id = str(spec["runbookId"])
    else:
        decision = "HOLD" if blocking else "VALIDATED"
        runbook_id = None

    return {
        "success": True,
        "eventType": "sovereign-bank.card-action.evaluated",
        "correlationId": correlation_id,
        "timestampUtc": utc_now(),
        "releaseClass": "777",
        "scope": "sovereign-bank-connectivity",
        "verb": verb,
        "action": verb,
        "actionKind": kind,
        "actionLabel": label,
        "bankProfile": str(merged.get("bankProfile") or "UNKNOWN"),
        "bankEnvironment": str(merged.get("bankEnvironment") or "UNKNOWN"),
        "decision": decision,
        "blockingReasons": blocking,
        "evidenceReferences": evidence_refs,
        "runbookId": runbook_id,
        "confirmationPhrase": (
            f"CONFIRM RUNBOOK EXECUTION: {runbook_id}" if runbook_id else None
        ),
        "executionPerformed": False,
        "rollbackRequired": kind != "validate",
        "runtimeReadbackRequired": kind != "validate",
        "omegaCapabilityCount": 77,
    }


def _evaluate(payload: Mapping[str, Any]) -> Dict[str, Any]:
    merged = _merged_payload(payload)
    correlation_id = str(
        merged.get("correlationId")
        or merged.get("correlation_id")
        or f"SBC-{uuid.uuid4().hex[:16].upper()}"
    )
    verb = str(
        merged.get("verb") or merged.get("action") or "korenet.sovereign.bank.install"
    )
    if verb not in EVALUATED_VERBS:
        raise HTTPException(status_code=400, detail="Unsupported sovereign-bank verb")
    if verb in CARD_ACTION_VERBS:
        return _evaluate_card_action(merged, verb, correlation_id)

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
                f"Missing or unverified production gate: {gate}" for gate in missing
            ]
        elif bank_profile == "UNKNOWN" or bank_environment == "UNKNOWN":
            decision = "HOLD"
            runbook_id = None
            blocking = ["Bank profile and bank environment are required"]
        elif evidence_errors or not external_refs:
            decision = "HOLD"
            runbook_id = None
            blocking = evidence_errors or [
                "Authenticated external evidence references are required"
            ]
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
                f"Missing or unverified production gate: {gate}" for gate in missing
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
        "cardActions": sorted(CARD_ACTION_VERBS),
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
    if result.get("action"):
        facts.insert(1, {"title": "Action", "value": str(result["action"])})
        facts.insert(
            2, {"title": "Action kind", "value": str(result.get("actionKind") or "")}
        )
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
