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


def test_runbook_is_owner_promoted_and_remains_fail_closed() -> None:
    # Promoted to executable-eligible per owner directive 2026-11-30 (the spec
    # carries amendedBy: owner-directive-2026-11-22). Eligibility is not
    # authority: the coordination-only boundary is unchanged, every spec
    # precondition is still unmet, and every allocation remains BLOCKED with
    # operator-pending inputs, so no execution can produce a financial effect.
    runbook = load_runbook()

    assert runbook["runbookId"] == "RB-MULTI-VAULT-CURRENCY-ALLOCATION-001"
    assert runbook["executable"] is True
    assert runbook["disabledForExecution"] is False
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


def test_registration_is_unsigned_and_catalog_matches_promoted_contract() -> None:
    # Catalog promoted per owner directive 2026-11-30 to a READY, coordination-
    # only python-script binding whose handler validates the matrix and emits a
    # signed evidence pack but never moves funds. The at-rest governance state
    # must stay fail-closed (unsigned, no quorum, execution not authorized) and
    # executor eligibility remains env-gated so it can be disabled without a
    # code change.
    registration = json.loads(REGISTRATION_PATH.read_text(encoding="utf-8"))
    index_source = EXECUTOR_INDEX_PATH.read_text(encoding="utf-8")
    runbook_id = "RB-MULTI-VAULT-CURRENCY-ALLOCATION-001"
    marker = f"runbookId: '{runbook_id}',"
    assert index_source.count(marker) == 1
    catalog_entry = index_source.split(marker, 1)[1].split("\n  },", 1)[0]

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
    assert "Cards, Insurance, and Escrow Multi-Currency Allocation" in catalog_entry
    assert (
        "config/runbooks/rb-multi-vault-currency-allocation-001.yaml" in catalog_entry
    )
    assert (
        "disabledForExecution: parseBooleanEnv("
        "'RUNBOOK_DISABLE_MULTI_VAULT_ALLOCATION', false)" in catalog_entry
    )
    assert "executable: true" in catalog_entry
    assert "directExecutionSupported: true" in catalog_entry
    assert "executionIntentRequired: true" in catalog_entry
    assert "implementationStatus: 'READY'" in catalog_entry
    assert "eligibleOnlyAfterArming: true" in catalog_entry
    assert "movesMoney: false" in catalog_entry
    assert "executionPath: 'python-script'" in catalog_entry
    assert (
        "scriptPath: 'Scripts/rb_multi_vault_currency_allocation_001.py'"
        in catalog_entry
    )
    assert f"runbookId === '{runbook_id}'" not in index_source
    registry = EXECUTOR_INDEX_PATH.with_name("scriptRunbookRegistry.ts").read_text(
        encoding="utf-8"
    )
    assert "'RB-MULTI-VAULT-CURRENCY-ALLOCATION-001':" in registry
    handler_path = (
        Path(__file__).resolve().parents[1]
        / "Scripts"
        / "rb_multi_vault_currency_allocation_001.py"
    )
    assert handler_path.is_file()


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
