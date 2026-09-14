"""Preparation contracts only; these tests never register or execute runbooks."""

from pathlib import Path

import jsonschema
import pytest
import yaml


ROOT = Path(__file__).resolve().parents[2]
ROLLOUT = "RB-MCP-GENESIS-ROLLOUT-001"
CLOSURE = "RB-GENESIS-BRIDGE-ARENA-GAP-CLOSURE-001"


def load(runbook_id):
    return yaml.safe_load(
        (ROOT / "config" / "runbooks" / f"{runbook_id}.yaml").read_text(encoding="utf-8")
    )


@pytest.mark.parametrize("runbook_id", [ROLLOUT, CLOSURE])
def test_preparation_never_enables_execution(runbook_id):
    document = load(runbook_id)
    assert document["runbookId"] == runbook_id
    assert document["status"] == "PROPOSED_NOT_EXECUTABLE"
    registration = document["registration"]
    assert registration["preparationApproved"] is True
    assert registration["disabledForExecution"] is True
    for field in ("registered", "executable", "executionApproved", "directExecutionSupported"):
        assert registration[field] is False
    assert document["effects"]["movesMoney"] is False
    assert document["effects"]["genesisActivation"] is False
    assert document["effects"]["registryMutation"] is False
    gate = document["gate"]
    assert gate["confirmationPhraseIssued"] is False
    assert gate["confirmationPhraseTemplate"] == f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"
    for field in ("rs256ApprovalEnvelopeRequired", "nonceAntiReplayRequired",
                  "approvalExpiryEnforced", "pnrPreflightRequired", "killSwitchBlocks"):
        assert gate[field] is True


def test_rollout_has_exact_target_and_existing_proposed_adapter():
    document = load(ROLLOUT)
    assert document["target"] == {
        "context": "akskoreneet", "namespace": "korenet-copilot",
        "deployment": "mcp-genesis", "container": "mcp-genesis",
        "imageRepository": "korenetsacr.azurecr.io/mcp/genesis",
    }
    implementation = document["implementation"]
    assert (ROOT / implementation["proposedAdapter"]).is_file()
    assert (ROOT / implementation["dispatcher"]).is_file()
    assert implementation["adapterChangesApplied"] is False
    assert implementation["dispatcherChangesApplied"] is False
    assert document["candidateObservation"]["refreshBeforeExecution"] is True
    assert document["gate"]["freshTargetSnapshotRequired"] is True
    assert document["rollback"]["automaticRetry"] is False


def schema_parameters():
    document = load(ROLLOUT)
    observation = document["candidateObservation"]
    parameters = {
        "image": observation["image"],
        "rollbackImage": observation["observedRollbackImage"],
        "sourceCommit": observation["sourceHead"],
        "expectedSnapshotSha256": "0" * 64,
        "buildEvidenceSha256": "0" * 64,
        "rollbackEvidenceSha256": "0" * 64,
        "correlationId": "2eeb257e-65dc-48d0-9eeb-59d0fda41ebc",
        "rollbackOnFailure": True,
        "execute": False,
        "executionIntentObject": {
            "requestedAction": "ROLLOUT_MCP_GENESIS",
            "movesMoney": False, "genesisActivation": False,
        },
    }
    return document["parametersSchema"], parameters


def test_rollout_schema_syntax_and_default_are_valid():
    schema, parameters = schema_parameters()
    jsonschema.Draft202012Validator.check_schema(schema)
    jsonschema.validate(parameters, schema, format_checker=jsonschema.FormatChecker())
    assert schema["properties"]["execute"]["default"] is False
    assert schema["additionalProperties"] is False


@pytest.mark.parametrize("field,value", [
    ("image", "korenetsacr.azurecr.io/mcp/genesis:latest"),
    ("image", "korenetsacr.azurecr.io/mcp/github@sha256:" + "0" * 64),
    ("rollbackOnFailure", False),
    ("execute", "true"),
    ("sourceCommit", "main"),
    ("correlationId", "not-a-uuid"),
    ("expectedSnapshotSha256", None),
    ("deployment", "another-service"),
    ("executionIntentObject", {
        "requestedAction": "ROLLOUT_MCP_GENESIS", "movesMoney": True, "genesisActivation": True,
    }),
])
def test_rollout_schema_rejects_scope_and_evidence_errors(field, value):
    schema, parameters = schema_parameters()
    parameters[field] = value
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(parameters, schema, format_checker=jsonschema.FormatChecker())


def test_schema_inputs_do_not_substitute_for_signed_approval():
    document = load(ROLLOUT)
    assert document["gate"]["storedEvidenceHashesNotSufficientWithoutVerification"] is True
    assert document["gate"]["approvalBindsExactParameters"] is True
    assert "approvalEnvelope" not in document["parametersSchema"]["properties"]
    assert document["registration"]["executable"] is False


def test_gap_closure_covers_the_full_brief_in_dependency_order():
    document = load(CLOSURE)
    completed_ids = set()
    covered_sections = set()
    for stage in document["stages"]:
        assert stage["id"] not in completed_ids
        assert set(stage["dependsOn"]) <= completed_ids
        assert stage["status"] == "NOT_STARTED"
        assert stage["acceptance"] and stage["stopConditions"]
        covered_sections.update(stage["briefSections"])
        completed_ids.add(stage["id"])
    assert covered_sections == set(range(36))
    assert len(completed_ids) == 10
    assert document["scope"]["noNewAuthoritativeDatabase"] is True
    assert document["scope"]["noInventedFinancialRecords"] is True


def test_gap_closure_cannot_chain_into_financial_execution():
    document = load(CLOSURE)
    assert document["effects"]["planningAndVerificationOnly"] is True
    assert document["effects"]["deploys"] is False
    assert document["gate"]["automaticPromotionAllowed"] is False
    assert document["gate"]["blanketFinancialAuthority"] is False
    assert document["irreversibleBoundary"]["includedExecution"] is False
    assert document["stageProtocol"]["emptyResultsAreSuccess"] is False
    assert document["stageProtocol"]["toolSuccessEqualsStageCompletion"] is False
    children = [stage for stage in document["stages"] if "proposedChildRegistration" in stage]
    assert len(children) == 1
    assert children[0]["proposedChildRegistration"] == ROLLOUT
    assert children[0]["childExecutionPermittedByThisPlan"] is False
    assert document["outstandingInputs"]["authoritativeGenesisInputReferences"] is None
    assert document["outstandingInputs"]["previousBlockEvidence"] is None