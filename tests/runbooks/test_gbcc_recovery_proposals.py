from pathlib import Path

import pytest
import yaml


ROOT = Path(__file__).resolve().parents[2]
PROPOSALS = ROOT / "docs" / "runbooks" / "proposals"
RUNBOOK_IDS = (
    "RB-GBCC-MCP-UPSTREAM-REPAIR-001",
    "RB-INFRA-AUDIT-BACKLOG-RECOVERY-001",
)


def proposal(runbook_id):
    return yaml.safe_load((PROPOSALS / f"{runbook_id}.yaml").read_text(encoding="utf-8"))


@pytest.mark.parametrize("runbook_id", RUNBOOK_IDS)
def test_proposals_cannot_be_mistaken_for_published_handlers(runbook_id):
    document = proposal(runbook_id)
    assert document["runbookId"] == runbook_id
    assert document["status"] == "PROPOSED"
    assert document["contract"]["executable"] is False
    assert document["deploymentStatus"] == {
        "handlerImplemented": False,
        "registered": False,
        "handlerPublished": False,
        "productionExecuted": False,
    }
    assert document["activationRequirements"]


@pytest.mark.parametrize("runbook_id", RUNBOOK_IDS)
def test_approval_and_identity_gates_remain_mandatory(runbook_id):
    document = proposal(runbook_id)
    assert document["confirmationPhrase"] == f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"
    for gate in (
        "dryRunByDefault",
        "pnrPreflightRequired",
        "approvalEnvelopeRequired",
        "executionIntentRequired",
        "killSwitchHonored",
        "correlationIdRequired",
        "causationIdRequired",
        "tenantBoundaryRequired",
        "lickSignedAuditRequired",
    ):
        assert document["contract"][gate] is True
    assert document["contract"]["movesMoney"] is False
    assert document["contract"]["directExecutionSupported"] is False
    assert document["dryRun"]["writesPermitted"] is False
    assert document["executionIntent"]["runbookId"] == runbook_id
    assert "executionIntentObject" in document["requiredParameters"]
    assert document["optionalParameters"] == ["execute"]
    assert document["audit"]["bootstrapRequiresExplicitExecutorSupport"] is True


def test_gbcc_target_matches_validated_source_configuration():
    import json

    document = proposal(RUNBOOK_IDS[0])
    target = document["fixedTarget"]
    config = json.loads(
        (ROOT / "Tools/mcp-gbcc-server/src/tools.json").read_text(encoding="utf-8")
    )
    deployments = yaml.safe_load_all(
        (ROOT / "deploy/k8s/mcp-readonly-fleet.yaml").read_text(encoding="utf-8")
    )
    deployment = next(
        item for item in deployments
        if item and item.get("kind") == "Deployment"
        and item["metadata"]["name"] == target["deployment"]
    )
    assert deployment["metadata"]["namespace"] == target["namespace"]
    container = next(
        item for item in deployment["spec"]["template"]["spec"]["containers"]
        if item["name"] == target["container"]
    )
    configured = next(
        item["value"] for item in container["env"]
        if item["name"] == target["environmentVariable"]
    )
    assert configured == config["baseDefault"] == target["desiredUrl"]
    assert target["desiredUrl"] == (
        "http://korenet-akskoreneet-gbcc-transactionflow.korenet.svc.cluster.local:80"
    )
    assert target["dashboardPath"] == "/api/v1/gbcc/dashboard"
    assert document["mutation"]["allowedChange"] == "named-container-GBCC_API_URL-value-only"
    assert document["rollback"]["concurrentChangePolicy"] == "refuse-and-reconcile"
    assert document["rollback"]["restoredServiceHealthMayRemainFailed"] is True


def test_backlog_scope_does_not_claim_blanket_consumption_authority():
    document = proposal(RUNBOOK_IDS[1])
    target = document["fixedTarget"]
    assert target["namespace"] == "korenet-servicebus"
    assert target["topic"] == "korenet-infrastructure-errors"
    assert target["eligibleSubscription"] == "error-archiver"
    assert target["subQueue"] == "active"
    assert target["unapprovedSubscriptionsRemainUntouched"] is True
    assert document["dryRun"]["receivesPermitted"] is False
    assert document["dryRun"]["acknowledgementsPermitted"] is False
    assert "subscriptionOwnerApprovalReceiptSha256" in document["requiredParameters"]
    assert "approvedReceiptVerifierIdentity" in document["requiredParameters"]
    assert {"maxMessages", "maxRunSeconds"} <= set(document["requiredParameters"])
    assert "archiverCompletionDoesNotReleaseCopiesHeldByOtherSubscriptions" in document["scopeLimitations"]


def test_backlog_settlement_requires_durable_independent_evidence():
    document = proposal(RUNBOOK_IDS[1])
    archive = document["archiveBeforeAck"]
    assert archive["receiveMode"] == "peek-lock"
    assert archive["createMode"] == "conditional-create-never-overwrite"
    assert archive["completeOnlyAfter"] == "durable-archive-and-independent-receipt-verification"
    assert archive["completionIsIrreversible"] is True
    assert archive["noRollbackClaimForCompletedMessages"] is True
    assert archive["archiveOrVerificationFailure"] == "abandon-valid-lock-and-stop"
    assert archive["lockLossOrAmbiguousCompletion"] == "retain-archive-and-reconcile-before-retry"
    assert "noTopicRecoveryClaimUntilHeadroomAndApprovedPublicationProbeVerified" in document["verification"]


@pytest.mark.parametrize("runbook_id", RUNBOOK_IDS)
def test_candidate_core_does_not_imply_production_readiness(runbook_id):
    document = proposal(runbook_id)
    candidate = document["candidateImplementation"]
    assert candidate["orchestrationCoreImplemented"] is True
    assert (ROOT / candidate["module"]).is_file()
    assert (ROOT / candidate["tests"]).is_file()
    assert candidate["liveClientsBound"] is False
    assert candidate["executorDispatcherBound"] is False
    assert candidate["productionReady"] is False
    assert candidate["requiredClientBindings"]