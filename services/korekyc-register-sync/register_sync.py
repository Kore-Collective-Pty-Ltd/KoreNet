"""Shared KoreKYC -> KoreBank KYC register mapping.

Used by both the on-demand reconcile script (Scripts/sync_korekyc_decisions.py,
which pulls decided cases from the KoreKYC API) and the event-driven listener
(services/korekyc-register-sync/app.py, which receives korenet-kyc-decisions
messages). Keeping the mapping in one module guarantees the register record is
identical whichever path produced it.

Fail-closed contract: a document or address is marked PASS only when the case
itself evidences it and a reviewer approved it; decided states map to the
register vocabulary; nothing is fabricated.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone

DECIDED_STATES = {
    "approved": "APPROVED",
    "rejected": "REJECTED",
    "changes_requested": "REVIEW_REQUIRED",
    "withdrawn": "PENDING",
}

DOCUMENT_TYPES = {
    "identity_card": "national_identity_card",
    "passport": "passport",
}


def normalize_decision(payload: dict) -> dict:
    """Normalise a korenet-kyc-decisions message `data.decision` payload."""
    return {
        "id": payload.get("caseId"),
        "status": payload.get("status"),
        "revision": payload.get("revision"),
        "ownerId": payload.get("ownerId"),
        "email": payload.get("ownerUpn"),
        "documentType": payload.get("documentType"),
        "evidenceKinds": payload.get("evidenceKinds") or [],
        "biometricStatus": (payload.get("biometric") or {}).get("status"),
        "biometricProvider": (payload.get("biometric") or {}).get("provider"),
        "outcome": (payload.get("decision") or {}).get("outcome"),
        "reviewedAt": (payload.get("decision") or {}).get("reviewedAt"),
        "scope": (payload.get("decision") or {}).get("scope"),
        "updatedAt": payload.get("updatedAt"),
    }


def normalize_case_view(case: dict) -> dict:
    """Normalise a KoreKYC API case view (GET /api/cases, reviewer shape)."""
    evidence = case.get("evidence") or []
    return {
        "id": case.get("id"),
        "status": case.get("status"),
        "revision": case.get("revision"),
        "ownerId": case.get("ownerId"),
        "email": case.get("ownerUpn"),
        "documentType": (case.get("profile") or {}).get("documentType"),
        "evidenceKinds": [item.get("kind") for item in evidence],
        "biometricStatus": (case.get("biometric") or {}).get("status"),
        "biometricProvider": (case.get("biometric") or {}).get("provider"),
        "outcome": (case.get("decision") or {}).get("outcome"),
        "reviewedAt": (case.get("decision") or {}).get("reviewedAt"),
        "scope": (case.get("decision") or {}).get("scope"),
        "updatedAt": case.get("updatedAt"),
    }


def register_record(fields: dict, email: str, existing: dict) -> dict:
    """Build one register record from a normalised decided case."""
    status = fields.get("status")
    outcome = fields.get("outcome")
    state = DECIDED_STATES.get(status, DECIDED_STATES.get(outcome or "", "PENDING"))
    approved = state == "APPROVED"
    reviewed_at = fields.get("reviewedAt") or fields.get("updatedAt")
    verified_at = reviewed_at if approved else None
    evidence_kinds = set(fields.get("evidenceKinds") or [])
    doc_type = DOCUMENT_TYPES.get(
        fields.get("documentType") or "",
        "other_provider_approved_government_identification",
    )
    case_id = fields["id"]

    record = dict(existing)
    record["employeeEmail"] = email
    record.setdefault("employeeIdentifier", fields.get("ownerId") or "")
    record["state"] = state
    record["kycVerificationId"] = f"korekyc:{case_id}"
    record["verificationProvider"] = (
        f"korekyc-biometric:{fields.get('biometricProvider')}"
        if fields.get("biometricStatus") == "verified"
        else "korekyc-documentary-review"
    )
    record["verificationReceipt"] = f"korekyc://cases/{case_id}/rev{fields.get('revision', 0)}"
    record["verifiedAtUtc"] = verified_at
    record["korekycReview"] = {
        "caseId": case_id,
        "ownerId": fields.get("ownerId"),
        "outcome": outcome,
        "reviewedAt": reviewed_at,
        "scope": fields.get("scope"),
        "biometricStatus": fields.get("biometricStatus") or "not_verified",
    }
    record["identityDocuments"] = [{
        "type": doc_type,
        "verificationResult": "PASS" if approved and "identity_front" in evidence_kinds else "PENDING",
        "verifiedAtUtc": verified_at,
        "reference": f"korekyc://cases/{case_id}/evidence/identity_front",
    }]
    record["residentialAddresses"] = [{
        "type": "home_or_primary_residential_address",
        "verificationResult": "PASS" if approved and "address" in evidence_kinds else "PENDING",
        "verifiedAtUtc": verified_at,
    }]
    checks = [check for check in existing.get("additionalChecks", []) if isinstance(check, dict)]
    checks.append({
        "name": "korekyc_documentary_review",
        "required": True,
        "result": "PASS" if approved else "PENDING",
    })
    if fields.get("biometricStatus") == "verified":
        checks.append({"name": "korekyc_biometric_verification", "required": True, "result": "PASS"})
    record["additionalChecks"] = checks
    return record


def migrate_register(register: dict) -> int:
    """v1.0 -> v1.1 normalisation for existing employee records.

    Adds the keys the bridge writes (identityDocuments / residentialAddresses /
    korekycReview) and normalises additionalChecks to the list contract
    [{name, required, result}]. Never removes fields or records.
    """
    employees = register.get("employees") or {}
    changed = 0
    for record in employees.values():
        if not isinstance(record, dict):
            continue
        before = json.dumps(record, sort_keys=True, default=str)
        record.setdefault("identityDocuments", [])
        record.setdefault("residentialAddresses", [])
        record.setdefault("korekycReview", None)
        checks = record.get("additionalChecks")
        if isinstance(checks, dict):
            record["additionalChecks"] = [
                {"name": name, "required": True, "result": result}
                for name, result in checks.items() if isinstance(name, str)
            ]
        elif not isinstance(checks, list):
            record["additionalChecks"] = []
        if json.dumps(record, sort_keys=True, default=str) != before:
            changed += 1
    return changed


def stamp_metadata(register: dict, generated_by: str, run_id: str) -> dict:
    register.update({
        "version": "1.1.0",
        "generatedAtUtc": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "generatedBy": generated_by,
        "registerRunId": run_id,
        "source": "korekyc-decision-sync",
    })
    return register
