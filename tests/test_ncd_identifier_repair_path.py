"""Correcting an unevidenced Euroclear claim must not require Euroclear evidence."""

import os
import sys

import pytest

sys.path.insert(
    0,
    os.path.join(os.path.dirname(__file__), "..", "services", "ncd-portal"),
)

from ncd_update_guard import (  # noqa: E402
    ProtectedAssetBoundaryViolation,
    validate_single_instrument_transition,
)


def _never_confirms(_system, _isin):
    return None


def _record(**overrides):
    record = {
        "ncd_id": "CHAS-TREA-USD-20260830-31A9B003",
        "instrument_kore_id": "KORE-TREA-CHAS-EB5EAB13-12F1",
        "isin": "US8610685161",
        "cusip": "CHASUS681",
        "cins": "",
        "amount": "50000000000",
        "currency": "USD",
        "include_euroclear": True,
        "pof_euroclear_ref": "",
        "pof_custody_ref": "",
        "pof_account_ref": "",
        "deposit_ref": "",
    }
    record.update(overrides)
    return record


def _other():
    return {
        "ncd_id": "OTHER-0001",
        "instrument_kore_id": "KORE-OTHER-0001",
        "isin": "US5949181045",
        "cusip": "594918104",
    }


def test_withdrawing_unevidenced_euroclear_claim_permits_identifier_repair():
    before = [_record(), _other()]
    after = [
        _record(
            include_euroclear=False,
            isin="USCHASUS6814",
        ),
        _other(),
    ]

    results = validate_single_instrument_transition(
        before,
        after,
        "CHAS-TREA-USD-20260830-31A9B003",
        euroclear_verifier=_never_confirms,
        allow_identifier_change=True,
    )

    assert results["outcome"] == "ALLOW"
    assert results["cusipMatchesIsin"] is True
    assert results["affectedRecordCount"] == 1


def test_asserting_euroclear_still_requires_evidence():
    before = [_record(), _other()]
    after = [_record(isin="USCHASUS6814"), _other()]

    with pytest.raises(ProtectedAssetBoundaryViolation) as excinfo:
        validate_single_instrument_transition(
            before,
            after,
            "CHAS-TREA-USD-20260830-31A9B003",
            euroclear_verifier=_never_confirms,
            allow_identifier_change=True,
        )

    results = excinfo.value.validation_results
    assert results["outcome"] == "BLOCKED"
    assert results["euroclearVerification"] is False
    assert results["fundsEvidenceLinked"] is False


def test_cannot_withdraw_claim_that_carries_a_euroclear_reference():
    before = [_record(pof_euroclear_ref="EOC-REAL-001"), _other()]
    after = [
        _record(pof_euroclear_ref="EOC-REAL-001", include_euroclear=False),
        _other(),
    ]

    with pytest.raises(ProtectedAssetBoundaryViolation) as excinfo:
        validate_single_instrument_transition(
            before,
            after,
            "CHAS-TREA-USD-20260830-31A9B003",
            euroclear_verifier=_never_confirms,
        )

    assert excinfo.value.validation_results["euroclearStateConsistent"] is False


def test_repair_still_cannot_touch_a_second_record():
    before = [_record(), _other()]
    after = [
        _record(include_euroclear=False, isin="USCHASUS6814"),
        dict(_other(), isin="US0378331005", cusip="037833100"),
    ]

    with pytest.raises(ProtectedAssetBoundaryViolation) as excinfo:
        validate_single_instrument_transition(
            before,
            after,
            "CHAS-TREA-USD-20260830-31A9B003",
            euroclear_verifier=_never_confirms,
            allow_identifier_change=True,
        )

    results = excinfo.value.validation_results
    assert results["crossRecordImpactDetected"] is True
    assert results["affectedRecordCount"] == 2
