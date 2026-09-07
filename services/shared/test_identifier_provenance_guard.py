"""Tests for the fail-closed identifier-provenance guard.

The fixtures are the identifiers actually present in this repository's registers
and deliverables, so the guard is exercised against real data rather than
invented shapes.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from identifier_provenance_guard import (  # noqa: E402
    IdentifierAssignmentUnverifiedError,
    IdentifierProvenance,
    classify_identifier,
    internal_shape,
    require_agency_assigned_identifier,
)

# Real values: JPM-100B pack manifest, and the tbill_issuances register.
PACK_CUSIP = "CHASUS459"
PACK_ISIN = "USCHASUS4595"
TBILL_CUSIP = "KNGB23T16"
TBILL_ISIN = "GBTBL02304A1"

_ENV_KEYS = ("KORE_IDENTIFIER_ASSIGNMENTS", "KORE_IDENTIFIER_ASSIGNMENTS_FILE")


@pytest.fixture(autouse=True)
def _clear_env(monkeypatch):
    for key in _ENV_KEYS:
        monkeypatch.delenv(key, raising=False)


def _set(monkeypatch, mapping):
    monkeypatch.setenv("KORE_IDENTIFIER_ASSIGNMENTS", json.dumps(mapping))


# -- fail-closed default ----------------------------------------------------


@pytest.mark.parametrize(
    "kind,value",
    [
        ("CUSIP", PACK_CUSIP),
        ("ISIN", PACK_ISIN),
        ("CUSIP", TBILL_CUSIP),
        ("ISIN", TBILL_ISIN),
    ],
)
def test_no_evidence_is_an_internal_reference(kind, value):
    result = classify_identifier(kind, value)
    assert result.provenance is IdentifierProvenance.INTERNAL_REFERENCE
    assert not result.assigned


@pytest.mark.parametrize(
    "kind,value",
    [
        ("CUSIP", PACK_CUSIP),
        ("ISIN", PACK_ISIN),
        ("CUSIP", TBILL_CUSIP),
        ("ISIN", TBILL_ISIN),
    ],
)
def test_require_raises_without_evidence(kind, value):
    with pytest.raises(IdentifierAssignmentUnverifiedError, match="not evidenced"):
        require_agency_assigned_identifier(kind, value)


def test_refusal_explains_that_a_check_digit_is_not_registration():
    with pytest.raises(IdentifierAssignmentUnverifiedError) as excinfo:
        require_agency_assigned_identifier("CUSIP", PACK_CUSIP)
    assert "arithmetic, not registration" in str(excinfo.value)


# -- locally-minted shapes --------------------------------------------------


def test_known_internal_schemes_are_named():
    assert "KN" in (internal_shape(TBILL_CUSIP) or "")
    assert "TBL" in (internal_shape(TBILL_ISIN) or "")
    assert "BIC" in (internal_shape(PACK_ISIN) or "")


def test_a_registry_assigned_looking_value_is_not_flagged_as_internal():
    # Apple's real CUSIP/ISIN match no internal scheme.
    assert internal_shape("037833100") is None
    assert internal_shape("US0378331005") is None


def test_internal_shape_is_reported_as_the_reason():
    assert "KN" in (classify_identifier("CUSIP", TBILL_CUSIP).note or "")


# -- accepted evidence ------------------------------------------------------


def test_agency_evidence_is_accepted(monkeypatch):
    _set(
        monkeypatch,
        {
            f"CUSIP:{PACK_CUSIP}": {
                "agency": "CUSIP Global Services",
                "reference": "CGS-REF-118842",
                "assignedAtUtc": "2026-08-30T00:00:00Z",
            }
        },
    )
    result = require_agency_assigned_identifier("CUSIP", PACK_CUSIP)
    assert result.assigned
    assert result.agency == "CUSIP Global Services"
    assert result.reference == "CGS-REF-118842"


def test_evidence_can_come_from_a_file(monkeypatch, tmp_path):
    target = tmp_path / "assignments.json"
    target.write_text(
        json.dumps({f"ISIN:{PACK_ISIN}": {"agency": "ANNA", "reference": "ANNA-99"}}),
        encoding="utf-8",
    )
    monkeypatch.setenv("KORE_IDENTIFIER_ASSIGNMENTS_FILE", str(target))
    assert require_agency_assigned_identifier("ISIN", PACK_ISIN).assigned


# -- rejected evidence ------------------------------------------------------


@pytest.mark.parametrize(
    "agency", ["KoreNet", "KORE", "KoreChain", "Sovereign", "Internal", "SELF"]
)
def test_self_attribution_is_rejected(monkeypatch, agency):
    """Naming ourselves as the assigning authority is the defect, not the fix."""
    _set(monkeypatch, {f"CUSIP:{PACK_CUSIP}": {"agency": agency, "reference": "X-1"}})
    result = classify_identifier("CUSIP", PACK_CUSIP)
    assert not result.assigned
    assert "self-attribution" in (result.note or "") or "not a recognised" in (
        result.note or ""
    )


def test_unrecognised_agency_is_rejected(monkeypatch):
    _set(
        monkeypatch,
        {f"CUSIP:{PACK_CUSIP}": {"agency": "Some Registry Ltd", "reference": "R1"}},
    )
    result = classify_identifier("CUSIP", PACK_CUSIP)
    assert not result.assigned
    assert "not a recognised numbering agency" in (result.note or "")


@pytest.mark.parametrize("record", [{"agency": "ANNA"}, {"reference": "R1"}, {}])
def test_incomplete_evidence_is_rejected(monkeypatch, record):
    _set(monkeypatch, {f"ISIN:{PACK_ISIN}": record})
    assert not classify_identifier("ISIN", PACK_ISIN).assigned


def test_malformed_env_fails_closed(monkeypatch):
    monkeypatch.setenv("KORE_IDENTIFIER_ASSIGNMENTS", "{not json")
    assert not classify_identifier("ISIN", PACK_ISIN).assigned


def test_evidence_for_one_identifier_does_not_cover_another(monkeypatch):
    _set(monkeypatch, {f"CUSIP:{PACK_CUSIP}": {"agency": "CGS", "reference": "R1"}})
    assert require_agency_assigned_identifier("CUSIP", PACK_CUSIP).assigned
    with pytest.raises(IdentifierAssignmentUnverifiedError):
        require_agency_assigned_identifier("CUSIP", TBILL_CUSIP)


def test_derived_isin_does_not_inherit_the_cusip_assignment(monkeypatch):
    """US + CUSIP + check digit is arithmetic; it is not a second registration."""
    _set(monkeypatch, {f"CUSIP:{PACK_CUSIP}": {"agency": "CGS", "reference": "R1"}})
    assert require_agency_assigned_identifier("CUSIP", PACK_CUSIP).assigned
    with pytest.raises(IdentifierAssignmentUnverifiedError):
        require_agency_assigned_identifier("ISIN", PACK_ISIN)


# -- input handling ---------------------------------------------------------


def test_unsupported_kind_raises():
    with pytest.raises(ValueError, match="unsupported identifier kind"):
        classify_identifier("SEDOL", "0263494")


def test_lookup_is_case_and_whitespace_insensitive(monkeypatch):
    _set(monkeypatch, {f"CUSIP:{PACK_CUSIP}": {"agency": "CGS", "reference": "R1"}})
    assert require_agency_assigned_identifier(
        "cusip", f"  {PACK_CUSIP.lower()}  "
    ).assigned


def test_module_never_generates_an_identifier():
    import identifier_provenance_guard as guard

    source = Path(guard.__file__).read_text(encoding="utf-8")
    for forbidden in ("uuid", "random", "secrets"):
        assert (
            forbidden not in source
        ), f"provenance guard must not mint identifiers ({forbidden})"
