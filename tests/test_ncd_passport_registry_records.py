"""Regression cover for the enterprise-passport registry records.

The PDF Clearstream/Euroclear certificates are gated by a fail-closed custody
confirmation. ``_build_enterprise_passport`` asserted the SAME registration in
machine-readable form with no gate at all, and built the reference locally::

    {"registry": "Euroclear", "status": "REGISTERED", "ref": f"EC-{isin}"}

``EC-<isin>`` is a string this process concatenated, not a reference any
depository issued. These tests pin the gate that replaced it.

The registry block is extracted from app.py and exec'd in a synthetic namespace
(the idiom used by test_ncd_regeneration_identifiers.py) so the real guard runs
without importing the whole Flask app.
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

from custody_registration_guard import (  # noqa: E402
    CustodyRegistrationUnverifiedError,
    require_verified_custody_registration,
)

APP = Path(__file__).resolve().parents[1] / "services/ncd-portal/app.py"
ISIN = "XS1234567890"


def _passport_fn():
    tree = ast.parse(APP.read_text(encoding="utf-8-sig"))
    return next(
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.FunctionDef)
        and node.name == "_build_enterprise_passport"
    )


def _registry_slice():
    """Statements from the instrument-id assignment through the OKX append."""
    body = _passport_fn().body
    start = next(
        i
        for i, node in enumerate(body)
        if isinstance(node, ast.Assign)
        and any(
            isinstance(t, ast.Name) and t.id == "_passport_instrument_id"
            for t in node.targets
        )
    )
    end = max(
        i
        for i, node in enumerate(body)
        if any(
            isinstance(n, ast.Constant) and n.value == "register_okx"
            for n in ast.walk(node)
        )
    )
    return compile(
        ast.Module(body=body[start : end + 1], type_ignores=[]), str(APP), "exec"
    )


def _run(instrument, isin=ISIN):
    namespace = {
        "instrument": instrument,
        "isin": isin,
        "require_verified_custody_registration": require_verified_custody_registration,
        "CustodyRegistrationUnverifiedError": CustodyRegistrationUnverifiedError,
    }
    exec(_registry_slice(), namespace)
    return {entry["registry"]: entry for entry in namespace["registries"]}


ALL_VENUES = {
    "include_euroclear": True,
    "include_clearstream": True,
    "include_bloomberg": True,
    "include_binance": True,
    "register_okx": True,
    "binance_account_id": "BN-ACCT-1",
    "okx_account_id": "OKX-ACCT-1",
}


@pytest.fixture(autouse=True)
def _clear_confirmations(monkeypatch):
    monkeypatch.delenv("KORE_CUSTODY_CONFIRMATIONS", raising=False)
    monkeypatch.delenv("KORE_CUSTODY_CONFIRMATIONS_FILE", raising=False)


def _confirm(monkeypatch, system, instrument_id=ISIN, reference="EOC-REAL-9911"):
    monkeypatch.setenv(
        "KORE_CUSTODY_CONFIRMATIONS",
        json.dumps(
            {f"{system}:{instrument_id}": {"reference": reference, "source": "ops"}}
        ),
    )


def test_nothing_claims_registered_without_a_confirmation():
    entries = _run(dict(ALL_VENUES))
    assert set(entries) == {"Euroclear", "Clearstream", "Bloomberg", "Binance", "OKX"}
    assert all(e["status"] == "UNVERIFIED" for e in entries.values())


@pytest.mark.parametrize("registry", ["Euroclear", "Clearstream", "Bloomberg"])
def test_no_reference_is_synthesized_from_the_isin(registry):
    """EC-/CS-/BB- prefixes were local string-building, not issued references."""
    entry = _run(dict(ALL_VENUES))[registry]
    assert entry["ref"] == ""
    assert ISIN not in entry["ref"]


def test_confirmed_custody_reports_the_supplied_reference(monkeypatch):
    _confirm(monkeypatch, "EUROCLEAR")
    entry = _run(dict(ALL_VENUES))["Euroclear"]
    assert entry["status"] == "REGISTERED"
    assert entry["ref"] == "EOC-REAL-9911"


def test_a_confirmation_unlocks_only_its_own_registry(monkeypatch):
    _confirm(monkeypatch, "EUROCLEAR")
    entries = _run(dict(ALL_VENUES))
    assert entries["Euroclear"]["status"] == "REGISTERED"
    assert entries["Clearstream"]["status"] == "UNVERIFIED"


def test_a_confirmation_is_instrument_scoped(monkeypatch):
    _confirm(monkeypatch, "EUROCLEAR", instrument_id="XS9999999999")
    assert _run(dict(ALL_VENUES))["Euroclear"]["status"] == "UNVERIFIED"


def test_incomplete_confirmation_does_not_register(monkeypatch):
    monkeypatch.setenv(
        "KORE_CUSTODY_CONFIRMATIONS",
        json.dumps({f"EUROCLEAR:{ISIN}": {"reference": "", "source": "ops"}}),
    )
    assert _run(dict(ALL_VENUES))["Euroclear"]["status"] == "UNVERIFIED"


def test_malformed_confirmation_config_fails_closed(monkeypatch):
    monkeypatch.setenv("KORE_CUSTODY_CONFIRMATIONS", "{not json")
    assert _run(dict(ALL_VENUES))["Euroclear"]["status"] == "UNVERIFIED"


def test_bloomberg_is_not_a_depository(monkeypatch):
    """Bloomberg is a data vendor; no confirmation can make it a registration."""
    _confirm(monkeypatch, "BLOOMBERG")
    assert _run(dict(ALL_VENUES))["Bloomberg"]["status"] == "UNVERIFIED"


@pytest.mark.parametrize(
    "registry, account", [("Binance", "BN-ACCT-1"), ("OKX", "OKX-ACCT-1")]
)
def test_exchange_account_id_is_not_a_registration_reference(registry, account):
    entry = _run(dict(ALL_VENUES))[registry]
    assert entry["status"] == "UNVERIFIED"
    assert entry["ref"] == ""
    assert entry["account_ref"] == account


def test_only_requested_registries_appear():
    entries = _run({"include_euroclear": True})
    assert set(entries) == {"Euroclear"}


def test_passport_uses_the_same_instrument_key_as_the_certificate_gate():
    """A single confirmation must unlock both the PDF and the passport record."""
    source = ast.unparse(_passport_fn())
    assert "isin or instrument.get('ncd_id', '')" in source


def test_no_synthesized_reference_literal_survives():
    for node in ast.walk(_passport_fn()):
        if isinstance(node, ast.JoinedStr):
            literals = [
                v.value
                for v in node.values
                if isinstance(v, ast.Constant) and isinstance(v.value, str)
            ]
            assert not any(
                lit in ("EC-", "CS-", "BB-") for lit in literals
            ), f"synthesized reference: {ast.unparse(node)}"
