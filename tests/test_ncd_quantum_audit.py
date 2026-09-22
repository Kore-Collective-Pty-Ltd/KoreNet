"""NCD local sealing must never impersonate external delivery evidence."""

import copy
import hashlib
import hmac
import importlib
import json
import secrets
from pathlib import Path

import pytest


@pytest.fixture
def audit_module(monkeypatch):
    portal = Path(__file__).resolve().parents[1] / "services" / "ncd-portal"
    monkeypatch.syspath_prepend(str(portal))
    module = importlib.import_module("sovereign_refresh")
    monkeypatch.setattr(module, "_LICK_KEY", secrets.token_hex(32))
    return module


@pytest.mark.parametrize("key_available", [True, False])
def test_local_sealing_never_confirms_external_delivery(
    audit_module, monkeypatch, key_available
):
    if not key_available:
        monkeypatch.setattr(audit_module, "_LICK_KEY", "")
    instrument = {"ncd_id": "NCD-TEST", "isin": "US5949181045", "amount": "10.01"}
    original = copy.deepcopy(instrument)

    result = audit_module.nexus_quantum_sovereign_audit(instrument)

    assert instrument == original
    assert result["audit_scope"] == "LOCAL_INTEGRITY_ONLY"
    assert result["audit_complete"] is False
    assert result["external_registration"] == "NOT_VERIFIED"
    assert result["targets_verified"] == 0
    assert result["local_integrity_complete"] is key_available
    expected_count = result["targets_total"] if key_available else 0
    assert result["targets_locally_sealed"] == expected_count
    for target in result["propagation"].values():
        assert target["delivered"] is False
        assert target["delivery_status"] == "NOT_VERIFIED"
        assert target["delivery_seal"] is None
        assert target["local_seal_verified"] is key_available


def test_snapshot_binding_preserves_exact_values_and_detects_changes(audit_module):
    instrument = {
        "ncd_id": "NCD-TEST",
        "isin": "US5949181045",
        "amount": "60000000000.00",
        "currency": "ZAR",
    }
    result = audit_module.nexus_quantum_sovereign_audit(instrument)
    expected_hash = hashlib.sha256(
        json.dumps(instrument, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()
    assert result["instrument_hash"] == expected_hash
    changed = audit_module.nexus_quantum_sovereign_audit(
        {**instrument, "amount": "60000000000.01"}
    )
    assert changed["instrument_hash"] != result["instrument_hash"]


def test_editable_registration_labels_are_not_provider_evidence(audit_module):
    result = audit_module.nexus_quantum_sovereign_audit(
        {"ncd_id": "NCD-TEST", "euroclear_registered": True, "audit_complete": True}
    )
    assert result["audit_complete"] is False
    assert result["external_registration"] == "NOT_VERIFIED"


def test_snapshot_rejects_nonfinite_numbers(audit_module):
    with pytest.raises(ValueError):
        audit_module.nexus_quantum_sovereign_audit({"amount": float("nan")})


def test_report_contains_independently_verifiable_local_seals(audit_module):
    report = audit_module.nexus_quantum_sovereign_audit({"ncd_id": "NCD-TEST"})
    key = audit_module._LICK_KEY.encode()
    variant = report["variant"]
    for target, evidence in report["propagation"].items():
        target_input = (
            f"NEXUS:NCD:{report['audit_id']}:{report['instrument_hash']}:{target}"
        )
        anchor = hashlib.sha256(target_input.encode()).hexdigest()
        assert evidence["anchor"] == anchor
        payload = f"{variant}:{report['audit_id']}:{target}:{anchor}"
        expected = hmac.new(key, payload.encode(), hashlib.sha256).hexdigest()
        assert hmac.compare_digest(evidence["local_seal"], expected)
    composite = (
        f"{variant}:LOCAL_INTEGRITY_ONLY:{report['quantum_anchor']}:"
        f"{report['targets_locally_sealed']}/{report['targets_total']}:"
        f"{report['instrument_hash']}"
    )
    expected = hmac.new(key, composite.encode(), hashlib.sha256).hexdigest()
    assert hmac.compare_digest(report["nexus_seal"], expected)
