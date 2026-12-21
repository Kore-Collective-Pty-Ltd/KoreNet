"""Regression cover for the NCD pack identifier-provenance gate.

The pack generator emitted an "ISIN & CUSIP REGISTRATION CERTIFICATE" stating
``REGISTERED -- GLOBALLY SEARCHABLE`` for every instrument, because nothing
distinguished a minted identifier from one a numbering agency assigned. A valid
check digit is arithmetic, not registration, and no code path in this repository
has ever contacted ANNA or CUSIP Global Services.

These tests pin the gate that now withholds that certificate, mirroring the
existing fail-closed custody-registration gate for Clearstream/Euroclear.
"""

from __future__ import annotations

import ast
import json
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(
    0,
    os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "..", "services", "shared"
    ),
)

from identifier_provenance_guard import (  # noqa: E402
    IdentifierAssignmentUnverifiedError,
    classify_identifier,
    require_agency_assigned_identifier,
)

APP = Path(__file__).resolve().parents[1] / "services/ncd-portal/app.py"


@pytest.fixture(autouse=True)
def _clear_assignments(monkeypatch):
    monkeypatch.delenv("KORE_IDENTIFIER_ASSIGNMENTS", raising=False)
    monkeypatch.delenv("KORE_IDENTIFIER_ASSIGNMENTS_FILE", raising=False)
    monkeypatch.delenv("KORE_IDENTIFIER_REGISTRY_ENABLED", raising=False)


def _assign(
    monkeypatch, kind, value, agency="CUSIP Global Services", reference="CGS-1"
):
    monkeypatch.setenv(
        "KORE_IDENTIFIER_ASSIGNMENTS",
        json.dumps({f"{kind}:{value}": {"agency": agency, "reference": reference}}),
    )


# Identifiers measured against OpenFIGI on 2026-09-21: every one returned
# "No identifier found" while an Apple control returned 275 records.
MEASURED_UNREGISTERED = [
    ("ISIN", "USCITIUS0460"),
    ("ISIN", "ZA0885973880"),
    ("ISIN", "USCHASUS4595"),
    ("CUSIP", "CITIUS046"),
    ("CUSIP", "CHASUS459"),
]


@pytest.mark.parametrize("kind, value", MEASURED_UNREGISTERED)
def test_minted_identifiers_are_internal_references(kind, value):
    """Well-formed and check-digit-valid is not the same as assigned."""
    result = classify_identifier(kind, value)
    assert result.provenance.value == "INTERNAL_REFERENCE"
    assert result.assigned is False


def test_no_evidence_fails_closed_not_open():
    with pytest.raises(IdentifierAssignmentUnverifiedError, match="not evidenced"):
        require_agency_assigned_identifier("ISIN", "USCITIUS0460")


def test_self_attribution_is_not_assignment(monkeypatch):
    """KoreNet naming itself as the assigning agency is not registration."""
    _assign(monkeypatch, "ISIN", "USCITIUS0460", agency="KoreNet ISIN Registry")
    assert classify_identifier("ISIN", "USCITIUS0460").assigned is False


def test_real_agency_assignment_is_accepted(monkeypatch):
    _assign(monkeypatch, "ISIN", "USCITIUS0460")
    result = classify_identifier("ISIN", "USCITIUS0460")
    assert result.assigned is True
    assert result.provenance.value == "AGENCY_ASSIGNED"


@pytest.mark.parametrize(
    "entry",
    [
        {"agency": "CUSIP Global Services", "reference": ""},
        {"agency": "", "reference": "CGS-1"},
        {"agency": "CUSIP Global Services"},
        {"reference": "CGS-1"},
        "not-a-dict",
    ],
)
def test_incomplete_assignment_records_are_rejected(monkeypatch, entry):
    """An assignment needs both the agency and its reference."""
    monkeypatch.setenv(
        "KORE_IDENTIFIER_ASSIGNMENTS",
        json.dumps({"ISIN:USCITIUS0460": entry}),
    )
    assert classify_identifier("ISIN", "USCITIUS0460").assigned is False


def test_malformed_config_fails_closed(monkeypatch):
    monkeypatch.setenv("KORE_IDENTIFIER_ASSIGNMENTS", "{not json")
    assert classify_identifier("ISIN", "USCITIUS0460").assigned is False


def _pack_tree():
    tree = ast.parse(APP.read_text(encoding="utf-8-sig"))
    return next(
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef) and node.name == "generate_ncd_pack"
    )


def test_app_imports_the_guard():
    """The guard existed with zero production callers; this pins the wiring."""
    tree = ast.parse(APP.read_text(encoding="utf-8-sig"))
    imported = {
        alias.name
        for node in ast.walk(tree)
        if isinstance(node, ast.ImportFrom)
        and node.module == "identifier_provenance_guard"
        for alias in node.names
    }
    assert "classify_identifier" in imported


def test_certificate_flag_is_gated_on_provenance():
    """include_isin must be narrowed by the gate before the manifest is built."""
    sources = [
        ast.unparse(node)
        for node in ast.walk(_pack_tree())
        if isinstance(node, ast.Assign)
        and any(
            isinstance(target, ast.Name) and target.id == "include_isin"
            for target in node.targets
        )
    ]
    assert any("_identifiers_agency_assigned" in src for src in sources), sources


def test_manifest_records_provenance_and_omissions():
    manifest = next(
        node.value
        for node in ast.walk(_pack_tree())
        if isinstance(node, ast.Assign)
        and any(
            isinstance(target, ast.Name) and target.id == "manifest"
            for target in node.targets
        )
        and isinstance(node.value, ast.Dict)
    )
    keys = {key.value for key in manifest.keys if isinstance(key, ast.Constant)}
    assert "identifier_provenance" in keys
    assert "identifier_certificates_omitted" in keys


def test_gate_precedes_the_certificate_block():
    """Ordering matters: gating after emission would prove nothing."""
    tree = _pack_tree()
    gate_line = min(
        node.lineno
        for node in ast.walk(tree)
        if isinstance(node, ast.Name) and node.id == "_identifiers_agency_assigned"
    )
    cert_line = min(
        node.lineno
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant)
        and node.value == "ISIN & CUSIP Registration Certificate"
    )
    assert gate_line < cert_line
