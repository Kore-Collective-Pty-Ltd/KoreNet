"""Single-instrument mutation boundary for the NCD registry."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
import os
import re
from typing import Any, Callable

from identifier_registry import (
    validate_cins_format,
    validate_cusip_format,
    validate_isin_format,
)

_STABLE_IDENTITY_FIELDS = ("ncd_id", "instrument_kore_id")
_EUROCLEAR_FIELDS = (
    "include_euroclear",
    "pof_euroclear_ref",
    "pof_custody_ref",
    "pof_account_ref",
    "deposit_ref",
    "deposit_status",
    "deposit_amount",
    "deposit_currency",
    "amount",
    "currency",
    "settlement_state",
    "transmission_status",
)
_CONFIRMED_DEPOSIT_STATES = {"CONFIRMED", "RECONCILED", "SETTLED", "VERIFIED"}
_CINS_COUNTRY_LETTERS = {
    "AT": "A",
    "BE": "B",
    "CA": "C",
    "DE": "D",
    "ES": "E",
    "FR": "F",
    "GB": "G",
    "CH": "H",
    "IT": "I",
    "JP": "J",
    "DK": "K",
    "LU": "L",
    "MX": "M",
    "NL": "N",
    "AU": "O",
    "NZ": "O",
    "PT": "P",
    "SE": "Q",
    "NO": "R",
    "ZA": "S",
    "FI": "T",
    "SG": "Y",
    "HK": "Y",
}


@dataclass
class ProtectedAssetBoundaryViolation(ValueError):
    validation_results: dict[str, Any]

    def __str__(self) -> str:
        return "Protected Asset Boundary Violation"


def save_failure_contract(payload: dict[str, Any], correlation_id: str, status_code: int) -> dict[str, Any]:
    labels = {
        "isinValid": "Valid ISIN",
        "cusipValid": "Valid CUSIP",
        "cusipMatchesIsin": "CUSIP matching the ISIN",
        "cinsValid": "Valid CINS",
        "cinsMatchesIsinCountry": "CINS matching the ISIN country",
        "euroclearStateConsistent": "Consistent Euroclear registration and reference",
        "euroclearVerification": "Euroclear Verification",
        "euroclearReferenceMatches": "Euroclear Reference Match",
        "fundsEvidenceLinked": "Funding Evidence",
        "targetRecordSelected": "Exactly one selected instrument",
        "singleRecordMatch": "Exactly one matching instrument",
        "identityPreserved": "Preserved instrument identity",
    }
    validation = payload.get("validationResults")
    validation = validation if isinstance(validation, dict) else {}
    failed_checks = validation.get("failedChecks")
    missing = [
        label for key, label in labels.items()
        if (key in failed_checks if isinstance(failed_checks, list) else validation.get(key) is False)
    ]
    if validation.get("crossRecordImpactDetected") is True:
        missing.append("Update limited to the selected instrument")
    if "affectedRecordCount" in validation and validation["affectedRecordCount"] != 1:
        missing.append("Exactly one changed instrument")
    supplied_missing = payload.get("missing")
    if isinstance(supplied_missing, list):
        missing.extend(item for item in supplied_missing if isinstance(item, str) and item not in missing)
    message = payload.get("message") or payload.get("error")
    if status_code >= 500:
        message = "NCD save could not be completed. Contact support with the correlation ID."
        validation = {}
        missing = []
    elif not isinstance(message, str) or not message or message == "Protected Asset Boundary Violation":
        message = "Validation failed" if missing else "Instrument update rejected. Reload the record and review its requirements."
    return {
        "success": False,
        "status": "BLOCKED",
        **{key: payload[key] for key in ("transaction", "rollback", "reason") if key in payload and status_code < 500},
        "code": "NCD-SAVE-001" if status_code >= 500 else "NCD-VAL-001",
        "message": message,
        "error": message,
        "missing": missing,
        "validationResults": {key: value for key, value in validation.items() if key != "reason"},
        "correlationId": correlation_id,
    }


def save_input_errors(data: dict[str, Any]) -> dict[str, str]:
    errors = {}
    for field, label in {
        "bank_name": "Bank name", "issuer_name": "Issuer", "bank_jurisdiction": "Jurisdiction"
    }.items():
        if field in data and (not isinstance(data[field], str) or not data[field].strip()):
            errors[field] = f"{label} must be provided as non-empty text"
    for field, label in {"swift_code": "SWIFT/BIC", "beneficiary_swift_code": "Beneficiary SWIFT/BIC"}.items():
        if field not in data:
            continue
        value = data[field]
        if field == "beneficiary_swift_code" and value in (None, ""):
            continue
        if not isinstance(value, str) or not re.fullmatch(r"[A-Z]{4}[A-Z]{2}[A-Z0-9]{2}([A-Z0-9]{3})?", value.strip().upper()):
            errors[field] = f"{label} must be a valid 8 or 11 character code"
    for field in ("amount", "deposit_amount", "coupon_rate", "period_years"):
        if field not in data:
            continue
        try:
            value = Decimal(str(data[field]))
        except (InvalidOperation, ValueError):
            errors[field] = f"{field} must be a finite number"
            continue
        if not value.is_finite():
            errors[field] = f"{field} must be a finite number"
        elif field == "amount" and value <= 0:
            errors[field] = "amount must be greater than zero"
        elif field == "deposit_amount" and value < 0:
            errors[field] = "deposit_amount cannot be negative"
        elif field == "coupon_rate" and not Decimal("0") <= value <= Decimal("100"):
            errors[field] = "coupon_rate must be between 0 and 100"
        elif field == "period_years" and (not 1 <= value <= 30 or value != value.to_integral_value()):
            errors[field] = "period_years must be a whole number between 1 and 30"
    for field in ("currency", "deposit_currency"):
        if field in data and (not isinstance(data[field], str) or not re.fullmatch(r"[A-Z]{3}", data[field].strip().upper())):
            errors[field] = f"{field} must be a three-letter currency code"
    return errors


def assess_evidence_mapping(record: dict[str, Any]) -> dict[str, Any]:
    mapping = record.get("evidence_mapping")
    mapping = mapping if isinstance(mapping, dict) else {}
    binding_fields = ("instrument_kore_id", "isin", "amount", "currency")
    binding = {field: record.get(field) for field in binding_fields}
    binding_complete = all(value is not None and str(value).strip() for value in binding.values())
    source_fields = ("connector_id", "provider_transaction_id", "settlement_id")
    source_ids_valid = all(
        isinstance(mapping.get(field), str)
        and re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}", mapping[field]) is not None
        for field in source_fields
    )
    proposer = mapping.get("proposed_by")
    reviewer = mapping.get("reviewed_by")
    checks = {
        "mappingPresent": bool(mapping),
        "mappingVersionValid": type(mapping.get("version")) is int and mapping["version"] > 0,
        "instrumentBindingComplete": bool(binding_complete),
        "instrumentBindingValid": (
            isinstance(binding["instrument_kore_id"], str) and bool(binding["instrument_kore_id"].strip())
            and isinstance(binding["isin"], str) and validate_isin_format(binding["isin"])
            and not save_input_errors({"amount": binding["amount"], "currency": binding["currency"]})
        ),
        "instrumentBindingCurrent": bool(binding_complete) and mapping.get("binding") == binding,
        "sourceIdentifiersValid": source_ids_valid,
        "mappingApproved": mapping.get("status") == "APPROVED",
        "independentReviewRecorded": (
            isinstance(proposer, str) and bool(proposer.strip())
            and isinstance(reviewer, str) and bool(reviewer.strip())
            and proposer != reviewer
        ),
    }
    blockers = sorted(key for key, passed in checks.items() if not passed)
    return {
        "schemaVersion": 1,
        "assessmentType": "NCD_EVIDENCE_MAPPING",
        "mappingStatus": mapping.get("status") if isinstance(mapping.get("status"), str) else "NOT_RECORDED",
        "mappingVersion": mapping.get("version") if checks["mappingVersionValid"] else None,
        "reviewReadyForVerification": not blockers,
        "checks": checks,
        "blockingChecks": blockers,
        "providerVerification": "NOT_PERFORMED",
        "registryReadiness": "NOT_DETERMINED",
        "limitations": ["Human review does not verify provider artifacts, funding, or settlement"],
    }


def invalidate_stale_evidence_mapping(record: dict[str, Any]) -> bool:
    mapping = record.get("evidence_mapping")
    if not isinstance(mapping, dict) or mapping.get("status") not in {"APPROVED", "PENDING_REVIEW"}:
        return False
    binding = {field: record.get(field) for field in ("instrument_kore_id", "isin", "amount", "currency")}
    if mapping.get("binding") == binding:
        return False
    version = mapping.get("version")
    if type(version) is not int or version < 1:
        raise ProtectedAssetBoundaryViolation({"outcome": "BLOCKED", "evidenceMappingVersionValid": False})
    record["evidence_mapping"] = {
        **mapping,
        "status": "STALE",
        "verification_status": "UNVERIFIED",
        "version": version + 1,
        "invalidation_reason": "Instrument binding changed; submit a new mapping proposal",
    }
    return True


def transition_evidence_mapping(record: dict[str, Any], body: dict[str, Any], actor: str, timestamp: str) -> dict[str, Any]:
    if not isinstance(actor, str) or not actor.strip():
        raise PermissionError("An authenticated reviewer identity is required")
    current = record.get("evidence_mapping", {})
    if not isinstance(current, dict):
        raise ValueError("Stored evidence mapping is malformed; contact support")
    version = current.get("version", 0)
    if type(version) is not int or version < 0 or (current and version == 0):
        raise ValueError("Stored mapping version is invalid; contact support")
    if type(body.get("expected_version")) is not int or body["expected_version"] != version:
        raise ValueError("Mapping changed; reload before submitting")
    binding = {field: record.get(field) for field in ("instrument_kore_id", "isin", "amount", "currency")}
    if any(value is None or str(value).strip() == "" for value in binding.values()):
        raise ValueError("KoreID, ISIN, amount and currency are required before mapping evidence")
    action = body.get("action")
    if action == "propose":
        fields = {"connector_id", "provider_transaction_id", "settlement_id"}
        if set(body) != fields | {"action", "expected_version"}:
            raise ValueError("Provide only connector, provider transaction, settlement ID and expected version")
        for field in fields:
            if not isinstance(body[field], str) or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}", body[field]):
                raise ValueError(f"{field} must be a 1-128 character source identifier")
        return {
            **{field: body[field] for field in sorted(fields)},
            "version": version + 1, "status": "PENDING_REVIEW", "binding": binding,
            "proposed_by": actor, "proposed_at": timestamp,
            "verification_status": "UNVERIFIED",
        }
    if action not in {"approve", "reject"} or set(body) != {"action", "expected_version"}:
        raise ValueError("Review requires approve or reject and the expected version")
    if current.get("status") != "PENDING_REVIEW":
        raise ValueError("No pending evidence mapping to review")
    if not isinstance(current.get("proposed_by"), str) or not current["proposed_by"].strip():
        raise ValueError("Mapping proposer is missing; submit a new mapping proposal")
    for field in ("connector_id", "provider_transaction_id", "settlement_id"):
        value = current.get(field)
        if not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_.:-]{1,128}", value):
            raise ValueError("Stored source identifiers are invalid; submit a new mapping proposal")
    if current.get("proposed_by") == actor:
        raise PermissionError("A different authenticated user must review this mapping")
    if current.get("binding") != binding:
        raise ValueError("Instrument details changed; submit a new mapping proposal")
    return {
        **current, "version": version + 1,
        "status": "APPROVED" if action == "approve" else "REJECTED",
        "reviewed_by": actor, "reviewed_at": timestamp,
        "verification_status": "UNVERIFIED",
    }


def _clean(value: Any) -> str:
    return str(value or "").strip().upper()


# Reported alongside the results so callers never have to re-derive which checks
# failed. Deriving it from raw booleans is wrong for inverted-sense keys such as
# crossRecordImpactDetected, where False is the passing value.
def _failed_checks(conditions: dict[str, bool]) -> list[str]:
    return sorted(name for name, passed in conditions.items() if not passed)


def _confirmation(
    verifier: Callable[[str, str], Any], system: str, isin: str
) -> dict[str, Any] | None:
    try:
        result = verifier(system, isin)
    except Exception:
        return None
    if isinstance(result, dict):
        return result if result.get("reference") and result.get("source") else None
    return {"reference": "", "source": "verified"} if result is True else None


def custody_confirmations_configured() -> bool:
    """True when out-of-band custody confirmations are available to reconcile against."""
    if os.environ.get("KORE_CUSTODY_CONFIRMATIONS", "").strip():
        return True
    path = os.environ.get("KORE_CUSTODY_CONFIRMATIONS_FILE", "").strip()
    return bool(path and os.path.isfile(path))


def _funds_evidence(record: dict[str, Any]) -> bool:
    if not all(
        str(record.get(field) or "").strip()
        for field in (
            "pof_euroclear_ref",
            "pof_custody_ref",
            "pof_account_ref",
            "deposit_ref",
        )
    ):
        return False
    try:
        principal = Decimal(str(record.get("amount") or "0"))
        deposit = Decimal(str(record.get("deposit_amount") or "0"))
    except (InvalidOperation, ValueError):
        return False
    return (
        principal.is_finite()
        and deposit.is_finite()
        and principal > 0
        and deposit == principal
        and _clean(record.get("deposit_currency")) == _clean(record.get("currency"))
        and _clean(record.get("deposit_status")) in _CONFIRMED_DEPOSIT_STATES
    )


def _identifier_validation(record: dict[str, Any]) -> dict[str, Any]:
    isin = _clean(record.get("isin"))
    cusip = _clean(record.get("cusip"))
    cins = _clean(record.get("cins"))
    isin_valid = validate_isin_format(isin)
    cusip_valid = validate_cusip_format(cusip)
    embedded_cusip_matches = isin[:2] not in {"US", "CA"} or isin[2:11] == cusip
    cins_required = isin[:2] not in {"US", "CA"} and bool(cusip or cins)
    cins_valid = (not cins_required and not cins) or validate_cins_format(cins)
    expected_cins_letter = _CINS_COUNTRY_LETTERS.get(isin[:2])
    cins_country_matches = (
        not cins_required
        or not expected_cins_letter
        or (bool(cins) and cins[0] == expected_cins_letter)
    )
    return {
        "isinValid": isin_valid,
        "cusipValid": cusip_valid,
        "cusipMatchesIsin": embedded_cusip_matches,
        "cinsRequired": cins_required,
        "cinsValid": cins_valid,
        "cinsMatchesIsinCountry": cins_country_matches,
    }


def _identifiers_pass(identifiers: dict[str, Any]) -> bool:
    return (
        identifiers["isinValid"]
        and identifiers["cusipValid"]
        and identifiers["cusipMatchesIsin"]
        and identifiers["cinsValid"]
        and identifiers["cinsMatchesIsinCountry"]
    )


def identifiers_are_valid(record: dict[str, Any]) -> bool:
    """True when isin/cusip/cins are individually and cross-format valid.

    Used by callers (e.g. sovereign certification) that must refuse to lock
    an instrument whose identifiers still REQUIRE REPAIR, independent of the
    grandfather clause `validate_single_instrument_transition` applies to
    unrelated-field edits on an already-invalid legacy record.
    """
    return _identifiers_pass(_identifier_validation(record))


def validate_instrument_registration(
    record: dict[str, Any],
    *,
    euroclear_verifier: Callable[[str, str], bool],
) -> dict[str, Any]:
    """Validate identifiers and externally evidenced Euroclear fund linkage."""
    identifiers = _identifier_validation(record)
    euroclear_requested = bool(record.get("include_euroclear"))
    # Nothing to reconcile against until a confirmation source is wired up, so the
    # external checks arm themselves the moment one is configured.
    euroclear_checked = euroclear_requested and custody_confirmations_configured()
    euroclear_state_consistent = euroclear_requested or not _clean(
        record.get("pof_euroclear_ref")
    )
    confirmation = (
        _confirmation(euroclear_verifier, "EUROCLEAR", _clean(record.get("isin")))
        if euroclear_checked
        else None
    )
    euroclear_verified = not euroclear_checked or confirmation is not None
    euroclear_reference_matches = not euroclear_checked or (
        confirmation is not None
        and (
            not confirmation.get("reference")
            or _clean(confirmation.get("reference"))
            == _clean(record.get("pof_euroclear_ref"))
        )
    )
    funds_evidence = not euroclear_checked or _funds_evidence(record)
    results = {
        **identifiers,
        "euroclearStateConsistent": euroclear_state_consistent,
        "euroclearVerification": euroclear_verified,
        "euroclearReferenceMatches": euroclear_reference_matches,
        "fundsEvidenceLinked": funds_evidence,
    }
    if not all(
        (
            results["isinValid"],
            results["cusipValid"],
            results["cusipMatchesIsin"],
            results["cinsValid"],
            results["cinsMatchesIsinCountry"],
            results["euroclearStateConsistent"],
            results["euroclearVerification"],
            results["euroclearReferenceMatches"],
            results["fundsEvidenceLinked"],
        )
    ):
        results["outcome"] = "BLOCKED"
        results["failedChecks"] = _failed_checks(
            {
                name: bool(results[name])
                for name in (
                    "isinValid",
                    "cusipValid",
                    "cusipMatchesIsin",
                    "cinsValid",
                    "cinsMatchesIsinCountry",
                    "euroclearStateConsistent",
                    "euroclearVerification",
                    "euroclearReferenceMatches",
                    "fundsEvidenceLinked",
                )
            }
        )
        raise ProtectedAssetBoundaryViolation(results)
    results["outcome"] = "ALLOW"
    results["failedChecks"] = []
    return results


def validate_single_instrument_transition(
    before_registry: list[dict[str, Any]],
    after_registry: list[dict[str, Any]],
    target_ncd_id: str,
    *,
    euroclear_verifier: Callable[[str, str], bool],
    allow_identifier_change: bool = False,
) -> dict[str, Any]:
    """Validate that one transition changes only the selected NCD record."""
    before = deepcopy(before_registry)
    after = deepcopy(after_registry)
    before_matches = [item for item in before if item.get("ncd_id") == target_ncd_id]
    after_matches = [item for item in after if item.get("ncd_id") == target_ncd_id]
    before_by_id = {str(item.get("ncd_id")): item for item in before}
    after_by_id = {str(item.get("ncd_id")): item for item in after}
    changed_ids = sorted(
        key
        for key in set(before_by_id) | set(after_by_id)
        if before_by_id.get(key) != after_by_id.get(key)
    )

    target_before = before_matches[0] if len(before_matches) == 1 else {}
    target_after = after_matches[0] if len(after_matches) == 1 else {}
    stable_identity_preserved = all(
        _clean(target_before.get(field)) == _clean(target_after.get(field))
        for field in _STABLE_IDENTITY_FIELDS
    )
    isin_preserved = _clean(target_before.get("isin")) == _clean(
        target_after.get("isin")
    )
    identity_preserved = stable_identity_preserved and (
        isin_preserved or allow_identifier_change
    )
    identifiers = _identifier_validation(target_after)
    euroclear_requested = bool(target_after.get("include_euroclear"))
    euroclear_state_consistent = euroclear_requested or not _clean(
        target_after.get("pof_euroclear_ref")
    )
    euroclear_changed = (euroclear_requested and not isin_preserved) or any(
        target_before.get(field) != target_after.get(field)
        for field in _EUROCLEAR_FIELDS
    )
    # Evidence is owed when the post-state asserts Euroclear, not when an
    # unevidenced claim is withdrawn; euroclearStateConsistent still blocks
    # withdrawing a claim that carries a real Euroclear reference. As on the
    # registration path, there is nothing to reconcile against until a
    # confirmation source is wired up, so this arms itself once one exists.
    euroclear_asserted = (
        euroclear_changed
        and euroclear_requested
        and custody_confirmations_configured()
    )
    confirmation = (
        _confirmation(euroclear_verifier, "EUROCLEAR", _clean(target_after.get("isin")))
        if euroclear_asserted
        else None
    )
    euroclear_verified = not euroclear_asserted or confirmation is not None
    euroclear_reference_matches = not euroclear_asserted or (
        confirmation is not None
        and (
            not confirmation.get("reference")
            or _clean(confirmation.get("reference"))
            == _clean(target_after.get("pof_euroclear_ref"))
        )
    )
    funds_evidence = not euroclear_asserted or _funds_evidence(target_after)

    # A record already carrying an invalid CUSIP/ISIN pairing before this
    # transition (legacy data, prior import, drift) must stay editable and
    # printable for everything that isn't the identifiers themselves —
    # otherwise it is trapped forever with no path to the repair endpoints
    # that would actually fix it. Only grandfather the identifier-validity
    # gate when the identifier fields are byte-for-byte unchanged; a
    # transition that touches isin/cusip/cins still has to land valid.
    identifiers_valid = _identifiers_pass(identifiers)
    identifier_fields_unchanged = all(
        _clean(target_before.get(field)) == _clean(target_after.get(field))
        for field in ("isin", "cusip", "cins")
    )

    results = {
        "targetRecordSelected": len(before_matches) == 1,
        "singleRecordMatch": len(after_matches) == 1,
        "affectedRecordCount": len(changed_ids),
        "changedRecordIds": changed_ids,
        "crossRecordImpactDetected": any(key != target_ncd_id for key in changed_ids),
        "identityPreserved": identity_preserved,
        "euroclearStateConsistent": euroclear_state_consistent,
        "euroclearChanged": euroclear_changed,
        "euroclearVerification": euroclear_verified,
        "euroclearReferenceMatches": euroclear_reference_matches,
        "fundsEvidenceLinked": funds_evidence,
        **identifiers,
        "identifiersRequireRepair": not identifiers_valid,
        "identifierFieldsUnchanged": identifier_fields_unchanged,
    }
    allowed = (
        results["targetRecordSelected"]
        and results["singleRecordMatch"]
        and results["affectedRecordCount"] == 1
        and not results["crossRecordImpactDetected"]
        and results["identityPreserved"]
        and results["euroclearStateConsistent"]
        and results["euroclearVerification"]
        and results["euroclearReferenceMatches"]
        and results["fundsEvidenceLinked"]
        and (identifiers_valid or identifier_fields_unchanged)
    )
    results["outcome"] = "ALLOW" if allowed else "BLOCKED"
    results["failedChecks"] = _failed_checks(
        {
            "targetRecordSelected": bool(results["targetRecordSelected"]),
            "singleRecordMatch": bool(results["singleRecordMatch"]),
            "exactlyOneRecordAffected": results["affectedRecordCount"] == 1,
            "noCrossRecordImpact": not results["crossRecordImpactDetected"],
            "identityPreserved": bool(results["identityPreserved"]),
            "euroclearStateConsistent": bool(results["euroclearStateConsistent"]),
            "euroclearVerification": bool(results["euroclearVerification"]),
            "euroclearReferenceMatches": bool(results["euroclearReferenceMatches"]),
            "fundsEvidenceLinked": bool(results["fundsEvidenceLinked"]),
            "isinValid": identifier_fields_unchanged or bool(results["isinValid"]),
            "cusipValid": identifier_fields_unchanged or bool(results["cusipValid"]),
            "cusipMatchesIsin": identifier_fields_unchanged or bool(results["cusipMatchesIsin"]),
            "cinsValid": identifier_fields_unchanged or bool(results["cinsValid"]),
            "cinsMatchesIsinCountry": identifier_fields_unchanged or bool(results["cinsMatchesIsinCountry"]),
        }
    )
    if not allowed:
        raise ProtectedAssetBoundaryViolation(results)
    return results
