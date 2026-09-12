"""Single-instrument mutation boundary for the NCD registry."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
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
        "code": "NCD-SAVE-001" if status_code >= 500 else "NCD-VAL-001",
        "message": message,
        "error": message,
        "missing": missing,
        "validationResults": {key: value for key, value in validation.items() if key != "reason"},
        "correlationId": correlation_id,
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
        principal > 0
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
    euroclear_state_consistent = euroclear_requested or not _clean(
        record.get("pof_euroclear_ref")
    )
    confirmation = (
        _confirmation(euroclear_verifier, "EUROCLEAR", _clean(record.get("isin")))
        if euroclear_requested
        else None
    )
    euroclear_verified = not euroclear_requested or confirmation is not None
    euroclear_reference_matches = not euroclear_requested or (
        confirmation is not None
        and (
            not confirmation.get("reference")
            or _clean(confirmation.get("reference"))
            == _clean(record.get("pof_euroclear_ref"))
        )
    )
    funds_evidence = not euroclear_requested or _funds_evidence(record)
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
    confirmation = (
        _confirmation(euroclear_verifier, "EUROCLEAR", _clean(target_after.get("isin")))
        if euroclear_changed and euroclear_requested
        else None
    )
    # Evidence is owed when the post-state asserts Euroclear, not when an
    # unevidenced claim is withdrawn; euroclearStateConsistent still blocks
    # withdrawing a claim that carries a real Euroclear reference.
    euroclear_asserted = euroclear_changed and euroclear_requested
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
