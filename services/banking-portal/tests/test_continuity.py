from __future__ import annotations

import sys
from pathlib import Path

import pytest
import yaml

SERVICE_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SERVICE_ROOT))

from continuity import (
    CRITICAL_DEPENDENCIES,
    REQUIRED_RECOVERY_EVIDENCE,
    continuity_posture,
    dependency_posture,
    recovery_objectives,
)

CONFIGURED = {variable: "configured" for _n, variable, _p, _d in CRITICAL_DEPENDENCIES}
DECLARED = {"KOREBANK_RTO_MINUTES": "60", "KOREBANK_RPO_MINUTES": "15"}
EVIDENCED = {"handoff": {"requiredChecks": {name: "PASS" for name in REQUIRED_RECOVERY_EVIDENCE}}}


def test_declared_objectives_are_reported_with_their_configuration() -> None:
    objectives = recovery_objectives(DECLARED)

    assert [item["declaredMinutes"] for item in objectives] == [60, 15]
    assert all(item["status"] == "DECLARED" for item in objectives)


@pytest.mark.parametrize("value", ["", "  ", "0", "-5", "1.5", "abc", "10081", "६०"])
def test_unusable_recovery_objectives_are_not_declared(value) -> None:
    objectives = recovery_objectives({"KOREBANK_RTO_MINUTES": value, "KOREBANK_RPO_MINUTES": value})

    assert all(item["status"] == "NOT_DECLARED" for item in objectives)
    assert all(item["declaredMinutes"] is None for item in objectives)


def test_dependencies_report_configuration_and_degraded_behaviour() -> None:
    configured = dependency_posture(CONFIGURED)
    missing = dependency_posture({})

    assert all(item["status"] == "CONFIGURED" for item in configured)
    assert all(item["status"] == "MISSING" for item in missing)
    assert all(item["degradedBehaviour"] for item in configured)


def test_full_configuration_and_evidence_validates_recovery() -> None:
    posture = continuity_posture(EVIDENCED, {**CONFIGURED, **DECLARED})

    assert posture["blockers"] == []
    assert posture["disasterRecoveryValidated"] is True
    assert posture["status"] == "VALIDATED"


def test_declared_objectives_alone_never_claim_validation() -> None:
    posture = continuity_posture(None, {**CONFIGURED, **DECLARED})

    assert posture["disasterRecoveryValidated"] is False
    assert posture["status"] == "NOT_VALIDATED"
    assert [
        blocker for blocker in posture["blockers"]
        if blocker.startswith("RECOVERY_EVIDENCE_NOT_PASSED")
    ] == [f"RECOVERY_EVIDENCE_NOT_PASSED:{name}" for name in REQUIRED_RECOVERY_EVIDENCE]


@pytest.mark.parametrize("check", REQUIRED_RECOVERY_EVIDENCE)
@pytest.mark.parametrize("status", ["MISSING", "UNKNOWN", "FAIL", "", None, 1])
def test_any_unpassed_recovery_evidence_blocks_validation(check, status) -> None:
    checks = {name: "PASS" for name in REQUIRED_RECOVERY_EVIDENCE}
    checks[check] = status

    posture = continuity_posture(
        {"handoff": {"requiredChecks": checks}}, {**CONFIGURED, **DECLARED}
    )

    assert posture["disasterRecoveryValidated"] is False
    assert f"RECOVERY_EVIDENCE_NOT_PASSED:{check}" in posture["blockers"]


@pytest.mark.parametrize("readiness", [None, {}, {"handoff": None}, {"handoff": {}}, "ready", []])
def test_unusable_readiness_input_fails_closed(readiness) -> None:
    posture = continuity_posture(readiness, {**CONFIGURED, **DECLARED})

    assert posture["disasterRecoveryValidated"] is False
    assert posture["status"] == "NOT_VALIDATED"


def test_missing_dependency_blocks_validation() -> None:
    environment = {**CONFIGURED, **DECLARED}
    environment.pop("SERVICE_BUS_CONNECTION_STRING")

    posture = continuity_posture(EVIDENCED, environment)

    assert "DEPENDENCY_NOT_CONFIGURED:eventBus" in posture["blockers"]
    assert posture["disasterRecoveryValidated"] is False


def test_undeclared_objectives_block_validation() -> None:
    posture = continuity_posture(EVIDENCED, CONFIGURED)

    assert "RECOVERY_OBJECTIVE_NOT_DECLARED:recoveryTimeObjectiveMinutes" in posture["blockers"]
    assert "RECOVERY_OBJECTIVE_NOT_DECLARED:recoveryPointObjectiveMinutes" in posture["blockers"]
    assert posture["disasterRecoveryValidated"] is False


def test_recovery_evidence_is_bound_to_the_readiness_gate_checks() -> None:
    """DR cannot be validated by a check the readiness gate does not require."""
    handoff = yaml.safe_load(
        (SERVICE_ROOT / "openapi.v2.yaml").read_text(encoding="utf-8")
    )
    assert "/api/v1/continuity" in handoff["paths"]

    from platform_handoff import REQUIRED_CHECKS

    assert set(REQUIRED_RECOVERY_EVIDENCE).issubset(REQUIRED_CHECKS)
