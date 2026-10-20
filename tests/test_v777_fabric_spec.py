"""Tests for the V777 communication fabric spec validator.

Verifies both that the shipped spec passes every invariant and that each
invariant actually fails when violated (no false-green validator).
"""

from __future__ import annotations

import copy
import importlib.util
from pathlib import Path

import pytest

_SCRIPT_DIR = Path(__file__).resolve().parents[1] / "scripts"
if not _SCRIPT_DIR.is_dir():
    # Tracked directory is `Scripts/` (capital S); Linux filesystems are
    # case-sensitive so `scripts/` does not resolve there.
    _SCRIPT_DIR = Path(__file__).resolve().parents[1] / "Scripts"
_VALIDATOR_PATH = _SCRIPT_DIR / "v777" / "validate_fabric_spec.py"
_mod_spec = importlib.util.spec_from_file_location(
    "validate_fabric_spec", _VALIDATOR_PATH
)
assert _mod_spec and _mod_spec.loader
validator = importlib.util.module_from_spec(_mod_spec)
_mod_spec.loader.exec_module(validator)


@pytest.fixture(scope="module")
def spec() -> dict:
    return validator.load_spec(validator.default_spec_path())


def test_shipped_spec_passes_all_invariants(spec: dict) -> None:
    assert validator.validate(spec) == []


def test_twenty_patterns_present(spec: dict) -> None:
    assert len(spec["communicationPatterns"]) == validator.EXPECTED_PATTERN_COUNT


def test_no_silos_detects_single_transport(spec: dict) -> None:
    broken = copy.deepcopy(spec)
    broken["communicationPatterns"][0]["fallbackTransports"] = []
    errors = validator.check_no_silos(broken)
    assert any("NO-SILOS" in e for e in errors)


def test_no_silos_requires_min_two_transports_policy(spec: dict) -> None:
    broken = copy.deepcopy(spec)
    broken["governance"]["noSilos"]["minTransportsPerEntity"] = 1
    errors = validator.check_no_silos(broken)
    assert any("minTransportsPerEntity" in e for e in errors)


def test_redundancy_requires_all_four_tiers(spec: dict) -> None:
    broken = copy.deepcopy(spec)
    del broken["redundancyLadder"]["tiers"]["quaternary"]
    errors = validator.check_redundancy(broken)
    assert any("quaternary" in e for e in errors)


def test_message_qos_all_present(spec: dict) -> None:
    assert validator.check_message_qos(spec) == []


def test_message_qos_detects_missing_quality(spec: dict) -> None:
    broken = copy.deepcopy(spec)
    broken["governance"]["messageContract"]["properties"]["idempotent"] = False
    errors = validator.check_message_qos(broken)
    assert any("idempotent" in e for e in errors)


def test_gate_cannot_be_lifted(spec: dict) -> None:
    broken = copy.deepcopy(spec)
    broken["governance"]["stateChangeGate"]["confirmationPhraseRequired"] = False
    errors = validator.check_governance(broken)
    assert any("GATE-NOT-LIFTED" in e for e in errors)


def test_autonomous_payment_forbidden(spec: dict) -> None:
    broken = copy.deepcopy(spec)
    broken["governance"]["autonomy"]["autonomousPaymentExecution"] = True
    errors = validator.check_governance(broken)
    assert any("autonomousPaymentExecution" in e for e in errors)


def test_no_orphans_detects_incomplete_mapping(spec: dict) -> None:
    broken = copy.deepcopy(spec)
    broken["channelTopicMap"]["mappings"].append({"channel": "Orphan"})
    errors = validator.check_no_orphans(broken)
    assert any("NO-ORPHANS" in e for e in errors)


def test_control_planes_report_to_benjii_prime(spec: dict) -> None:
    assert spec["controlPlanes"]["reportsTo"] == "benjii-prime"
    assert validator.check_control_planes(spec) == []


def test_control_plane_detects_wrong_master(spec: dict) -> None:
    broken = copy.deepcopy(spec)
    broken["controlPlanes"]["reportsTo"] = "someone-else"
    errors = validator.check_control_planes(broken)
    assert any("reportsTo must be 'benjii-prime'" in e for e in errors)
