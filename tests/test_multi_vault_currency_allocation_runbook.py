import json
from copy import deepcopy
from decimal import Decimal
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator

RUNBOOK_PATH = (
    Path(__file__).resolve().parents[1]
    / "config"
    / "runbooks"
    / "rb-multi-vault-currency-allocation-001.yaml"
)
REGISTRATION_PATH = (
    Path(__file__).resolve().parents[1]
    / "docs"
    / "runbooks"
    / "registration"
    / "QUORUM_REQUEST_RB-MULTI-VAULT-CURRENCY-ALLOCATION-001.json"
)
CHECKLIST_PATH = (
    Path(__file__).resolve().parents[1]
    / "config"
    / "runbooks"
    / "rb-multi-vault-currency-allocation-001.execution-checklist.yaml"
)
EVIDENCE_INTAKE_PATH = (
    Path(__file__).resolve().parents[1]
    / "artifacts"
    / "runbooks"
    / "multi-vault-currency-allocation-001-evidence-intake.json"
)
EVIDENCE_SCHEMA_PATH = (
    Path(__file__).resolve().parents[1]
    / "docs"
    / "schemas"
    / "multi-vault-currency-allocation-evidence-intake.schema.json"
)
EXECUTOR_INDEX_PATH = (
    Path(__file__).resolve().parents[1]
    / "Tools"
    / "runbook-executor"
    / "src"
    / "index.ts"
)


def load_runbook() -> dict:
    return yaml.safe_load(RUNBOOK_PATH.read_text(encoding="utf-8"))


def test_runbook_is_registration_only_and_fail_closed() -> None:
    runbook = load_runbook()

    assert runbook["runbookId"] == "RB-MULTI-VAULT-CURRENCY-ALLOCATION-001"
    assert runbook["executable"] is False
    assert runbook["disabledForExecution"] is True
    assert runbook["handler"] is None
    assert runbook["authorityBoundary"]["agentAuthority"] == (
        "COORDINATION_ONLY_NO_MONEY_CONTROL"
    )
    assert all(passed is False for passed in runbook["preconditions"].values())


def test_runbook_preserves_exact_nine_allocation_matrix_and_totals() -> None:
    runbook = load_runbook()
    allocations = runbook["requestedAllocations"]
    expected_per_destination = {
        "ZAR": Decimal("5000000000.00"),
        "USD": Decimal("5000000000.00"),
        "EUR": Decimal("6000000000.00"),
    }

    assert len(allocations) == 9
    assert (
        len(
            {
                (allocation["destinationLogicalName"], allocation["currency"])
                for allocation in allocations
            }
        )
        == 9
    )
    assert all(allocation["status"] == "BLOCKED" for allocation in allocations)
    assert all(
        Decimal(allocation["amount"])
        == expected_per_destination[allocation["currency"]]
        for allocation in allocations
    )

    calculated_totals = {
        currency: sum(
            Decimal(allocation["amount"])
            for allocation in allocations
            if allocation["currency"] == currency
        )
        for currency in expected_per_destination
    }
    declared_totals = {
        currency: Decimal(amount)
        for currency, amount in runbook["controlTotals"]["allDestinations"].items()
    }

    assert calculated_totals == declared_totals
    assert declared_totals == {
        "ZAR": Decimal("15000000000.00"),
        "USD": Decimal("15000000000.00"),
        "EUR": Decimal("18000000000.00"),
    }


def test_registration_is_unsigned_and_catalog_entry_remains_non_executable() -> None:
    registration = json.loads(REGISTRATION_PATH.read_text(encoding="utf-8"))
    index_source = EXECUTOR_INDEX_PATH.read_text(encoding="utf-8")
    inert_start = index_source.index("const AUTHORED_INERT_SPEC_RUNBOOKS")
    inert_end = index_source.index("];", inert_start)
    inert_registry = index_source[inert_start:inert_end]

    assert registration["runbookId"] == load_runbook()["runbookId"]
    assert registration["moneyMovement"] is True
    assert registration["quorumPolicy"]["quorumSize"] == 3
    assert registration["quorumPolicy"]["agentMayNotSign"] is True
    assert registration["signatures"] == []
    assert registration["currentState"] == {
        "signaturesPresent": 0,
        "signaturesRequired": 3,
        "quorumObtained": False,
        "evidenceComplete": False,
        "executorBound": False,
        "executionAuthorized": False,
    }
    runbook_entry = inert_registry.index(
        "runbookId: 'RB-MULTI-VAULT-CURRENCY-ALLOCATION-001'"
    )
    entry_end = inert_registry.index("\n  },", runbook_entry)
    entry = inert_registry[runbook_entry:entry_end]
    assert "Cards, Insurance, and Escrow Multi-Currency Allocation" in entry
    assert (
        "specPath: 'config/runbooks/rb-multi-vault-currency-allocation-001.yaml'"
        in entry
    )
    assert "disabledForExecution: true" in entry
    assert "executable: false" in entry
    assert "directExecutionSupported: false" in entry
    assert "eligibleOnlyAfterArming: true" in entry
    assert "executionIntentRequired: true" in entry
    assert "implementationStatus: 'AUTHORED_INERT'" in entry
    assert "movesMoney: true" in entry
    assert "executionPath:" not in entry
    assert "scriptPath:" not in entry
    registry = EXECUTOR_INDEX_PATH.with_name("scriptRunbookRegistry.ts").read_text(
        encoding="utf-8"
    )
    assert "'RB-MULTI-VAULT-CURRENCY-ALLOCATION-001':" not in registry


def test_operator_checklist_is_complete_but_remains_blocked() -> None:
    checklist = yaml.safe_load(CHECKLIST_PATH.read_text(encoding="utf-8"))
    runbook = load_runbook()

    assert checklist["runbookId"] == runbook["runbookId"]
    assert checklist["handler"] is None
    assert checklist["executorBound"] is False
    assert checklist["currentVerdict"] == "BLOCKED"
    assert checklist["authorityBoundary"]["agentMaySign"] is False
    assert checklist["authorityBoundary"]["agentMayExecute"] is False
    assert (
        checklist["authorityBoundary"]["confirmationPhraseAloneAuthorizesExecution"]
        is False
    )
    assert len(checklist["evidenceGates"]) == 14
    assert all(gate["current"] != "PASSED" for gate in checklist["evidenceGates"])
    matrix = checklist["allocationEvidenceMatrix"]
    assert set(matrix["requiredAllocationIds"]) == {
        allocation["allocationId"] for allocation in runbook["requestedAllocations"]
    }
    assert matrix["currentCompleteAllocations"] == 0
    assert matrix["requiredCompleteAllocations"] == 9


def test_evidence_intake_matches_matrix_and_cannot_execute() -> None:
    intake = json.loads(EVIDENCE_INTAKE_PATH.read_text(encoding="utf-8"))
    runbook = load_runbook()

    assert intake["artifactType"] == "EVIDENCE_INTAKE_NOT_EXECUTION_PAYLOAD"
    assert intake["runbookId"] == runbook["runbookId"]
    assert intake["execute"] is False
    assert intake["executionAuthorized"] is False
    assert intake["confirmationPhrase"] is None
    assert intake["approvalEnvelope"] is None
    assert "executionIntentObject" not in intake
    assert intake["governanceEvidence"]["verifiedSignatureCount"] == 0
    assert intake["governanceEvidence"]["quorumVerified"] is False
    assert intake["governanceEvidence"]["externalExecutorDeploymentRef"] == (
        "NOT_IMPLEMENTED"
    )

    expected = {
        (
            allocation["allocationId"],
            allocation["destinationLogicalName"],
            allocation["currency"],
            allocation["amount"],
        )
        for allocation in runbook["requestedAllocations"]
    }
    actual = {
        (
            allocation["allocationId"],
            allocation["destinationLogicalName"],
            allocation["currency"],
            allocation["amount"],
        )
        for allocation in intake["allocations"]
    }
    assert actual == expected
    assert all(
        allocation["evidenceComplete"] is False for allocation in intake["allocations"]
    )
    assert intake["validationState"] == {
        "completeAllocationCount": 0,
        "requiredAllocationCount": 9,
        "allEvidenceVerified": False,
        "readyForApproval": False,
        "readyForExecution": False,
    }


def test_evidence_intake_schema_rejects_execution_and_completion_claims() -> None:
    schema = json.loads(EVIDENCE_SCHEMA_PATH.read_text(encoding="utf-8"))
    intake = json.loads(EVIDENCE_INTAKE_PATH.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    validator = Draft202012Validator(schema)

    assert list(validator.iter_errors(intake)) == []

    unsafe_variants = []
    execute_true = deepcopy(intake)
    execute_true["execute"] = True
    unsafe_variants.append(execute_true)

    execution_intent = deepcopy(intake)
    execution_intent["executionIntentObject"] = {"requestedAction": "FUND"}
    unsafe_variants.append(execution_intent)

    evidence_complete = deepcopy(intake)
    evidence_complete["allocations"][0]["evidenceComplete"] = True
    unsafe_variants.append(evidence_complete)

    ready_for_execution = deepcopy(intake)
    ready_for_execution["validationState"]["readyForExecution"] = True
    unsafe_variants.append(ready_for_execution)

    assert all(list(validator.iter_errors(variant)) for variant in unsafe_variants)
