"""Preparation contracts only; these tests never register or execute runbooks."""

from pathlib import Path

import jsonschema
import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
ROLLOUT = "RB-MCP-GENESIS-ROLLOUT-001"
CLOSURE = "RB-GENESIS-BRIDGE-ARENA-GAP-CLOSURE-001"
MIGRATION = "RB-LEDGER-FREEZE-SCHEMA-MIGRATE-001"


def load(runbook_id):
    return yaml.safe_load(
        (ROOT / "config" / "runbooks" / f"{runbook_id}.yaml").read_text(
            encoding="utf-8"
        )
    )


@pytest.mark.parametrize("runbook_id", [ROLLOUT, CLOSURE])
def test_preparation_never_enables_execution(runbook_id):
    document = load(runbook_id)
    assert document["runbookId"] == runbook_id
    # The runbooks graduated from paper proposals to registered source
    # implementations; execution still requires a fresh signed approval.
    assert document["status"] in ("IMPLEMENTED", "IMPLEMENTED_PENDING_DEPLOYMENT")
    registration = document["registration"]
    assert registration["preparationApproved"] is True
    assert registration["registered"] is True
    assert registration["executable"] is True
    assert registration["executionApproved"] is False
    assert document["effects"]["movesMoney"] is False
    assert document["effects"]["genesisActivation"] is False
    assert document["effects"]["registryMutation"] is False
    gate = document["gate"]
    assert gate["confirmationPhraseIssued"] is False
    assert (
        gate["confirmationPhraseTemplate"] == f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"
    )
    for field in (
        "rs256ApprovalEnvelopeRequired",
        "nonceAntiReplayRequired",
        "approvalExpiryEnforced",
        "pnrPreflightRequired",
        "killSwitchBlocks",
    ):
        assert gate[field] is True


def test_migration_local_enablement_is_not_live_execution_approval():
    document = load(MIGRATION)
    assert document["runbookId"] == MIGRATION
    assert document["status"] == "GOVERNED_ENABLEMENT_CANDIDATE"
    registration = document["registration"]
    for field in (
        "registered",
        "localCatalogRegistered",
        "executable",
        "preparationApproved",
        "enablementOwnerApproved",
    ):
        assert registration[field] is True
    assert registration["disabledForExecution"] is False
    for field in (
        "enablementDeployed",
        "liveRegistrationVerified",
        "executionApproved",
        "directExecutionSupported",
    ):
        assert registration[field] is False
    for field in ("movesMoney", "genesisActivation", "registryMutation"):
        assert document["effects"][field] is False
    gate = document["gate"]
    assert gate["confirmationPhraseIssued"] is False
    assert (
        gate["confirmationPhraseTemplate"] == f"CONFIRM RUNBOOK EXECUTION: {MIGRATION}"
    )
    for field in (
        "rs256ApprovalEnvelopeRequired",
        "nonceAntiReplayRequired",
        "approvalExpiryEnforced",
        "pnrPreflightRequired",
        "killSwitchBlocks",
    ):
        assert gate[field] is True


def test_owner_designated_issuer_does_not_infer_cryptographic_identity():
    document = load(MIGRATION)
    issuer = document["evidenceIssuerDesignation"]
    assert issuer["suppliedName"] == "acb liquidity ops"
    assert issuer["ownerApproved"] is True
    assert set(issuer["evidenceKinds"]) == {
        "RECOVERY",
        "AZURE_ACCEPTANCE",
        "ROLE_REVIEW",
        "QUIESCENCE",
    }
    assert issuer["identityBindingStatus"] == "UNRESOLVED"
    assert issuer["sourceChannel"] == "korenet-treasury"
    assert issuer["sourceChannelRegistryVerified"] is False
    assert issuer["discoveredContact"]["mailbox"] == "acbliquidityops@korenet.cloud"
    assert (
        issuer["discoveredContact"]["provenanceLookup"]["provesRegistryAbsence"]
        is False
    )
    assert issuer["registryReference"]["valueRead"] is True
    lookup = issuer["registryReference"]["lookup"]
    assert lookup["arrayShapeVerified"] is True
    assert lookup["projectionOnly"] is True
    assert lookup["aliasIdentityVerified"] is False
    assert lookup["limitation"]
    for field in ("trustedAuthorityId", "authorityRole", "publicKeyReference"):
        assert issuer[field] is None
    assert issuer["trustedRegistryChanged"] is False
    assert issuer["executionAuthorized"] is False
    assert document["registration"]["executionApproved"] is False
    assert document["registration"]["directExecutionSupported"] is False


def test_freeze_migration_is_sql_server_only_and_not_an_activation_runbook():
    document = load(MIGRATION)
    assert (
        document["target"]["provider"] == "AzureSQL"
    )  # SQL Server engine, Azure SQL target
    assert document["target"]["server"] == "korenet-sql-san-prod"
    assert document["target"]["database"] == "KoreNetProd"
    assert (ROOT / document["artifact"]["path"]).is_file()
    for field in (
        "handlerActivation",
        "mappingEnrollment",
        "releasesFreezes",
        "correctsLedger",
        "roleGrants",
    ):
        assert document["effects"][field] is False
    assert document["dryRun"]["executesDdl"] is False
    assert document["recovery"]["automaticDownMigration"] is False
    assert document["gate"]["evidenceHashesAloneAreApproval"] is False
    schema = document["parametersSchema"]
    jsonschema.Draft202012Validator.check_schema(schema)
    parameters = {
        field: "a" * 64
        for field in (
            "migrationSha256",
            "expectedSchemaSha256",
            "recoveryEvidenceSha256",
            "azureAcceptanceEvidenceSha256",
            "roleReviewEvidenceSha256",
            "quiescenceEvidenceSha256",
        )
    }
    parameters.update(
        host=document["target"]["host"],
        database=document["target"]["database"],
        migrationPath=document["artifact"]["path"],
        sourceCommit="b" * 40,
        correlationId="c5a84ed8-f534-4c8c-8439-96231d70ff51",
        idempotencyKey="test-only",
        execute=False,
    )
    parameters["migrationSha256"] = schema["properties"]["migrationSha256"]["const"]
    jsonschema.validate(parameters, schema, format_checker=jsonschema.FormatChecker())
    for field, value in (
        ("host", "localhost"),
        ("database", "other"),
        ("migrationPath", "arbitrary.sql"),
        ("sql", "DROP TABLE anything"),
        ("execute", "true"),
        ("grantRole", "superuser"),
        ("sourceCommit", "main"),
        ("recoveryEvidenceSha256", "missing"),
        ("migrationSha256", "0" * 64),
    ):
        with pytest.raises(jsonschema.ValidationError):
            jsonschema.validate(
                {**parameters, field: value},
                schema,
                format_checker=jsonschema.FormatChecker(),
            )


def test_rollout_has_exact_target_and_existing_proposed_adapter():
    document = load(ROLLOUT)
    assert document["target"] == {
        "context": "akskoreneet",
        "namespace": "korenet-copilot",
        "deployment": "mcp-genesis",
        "container": "mcp-genesis",
        "imageRepository": "korenetsacr.azurecr.io/mcp/genesis",
        "imageRepositories": [
            "korenetsacr.azurecr.io/mcp/genesis",
            "korenetsacr.azurecr.io/genesis",
        ],
    }
    implementation = document["implementation"]
    assert (ROOT / implementation["adapter"]).is_file()
    assert (ROOT / implementation["dispatcher"]).is_file()
    assert implementation["adapterChangesApplied"] is True
    assert implementation["dispatcherChangesApplied"] is True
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
            "movesMoney": False,
            "genesisActivation": False,
        },
    }
    return document["parametersSchema"], parameters


def test_rollout_schema_syntax_and_default_are_valid():
    schema, parameters = schema_parameters()
    jsonschema.Draft202012Validator.check_schema(schema)
    jsonschema.validate(parameters, schema, format_checker=jsonschema.FormatChecker())
    assert schema["properties"]["execute"]["default"] is False
    assert schema["additionalProperties"] is False


@pytest.mark.parametrize(
    "field,value",
    [
        ("image", "korenetsacr.azurecr.io/mcp/genesis:latest"),
        ("image", "korenetsacr.azurecr.io/mcp/github@sha256:" + "0" * 64),
        ("rollbackOnFailure", False),
        ("execute", "true"),
        ("sourceCommit", "main"),
        ("correlationId", "not-a-uuid"),
        ("expectedSnapshotSha256", None),
        ("deployment", "another-service"),
        (
            "executionIntentObject",
            {
                "requestedAction": "ROLLOUT_MCP_GENESIS",
                "movesMoney": True,
                "genesisActivation": True,
            },
        ),
    ],
)
def test_rollout_schema_rejects_scope_and_evidence_errors(field, value):
    schema, parameters = schema_parameters()
    parameters[field] = value
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate(
            parameters, schema, format_checker=jsonschema.FormatChecker()
        )


def test_schema_inputs_do_not_substitute_for_signed_approval():
    document = load(ROLLOUT)
    assert (
        document["gate"]["storedEvidenceHashesNotSufficientWithoutVerification"] is True
    )
    assert document["gate"]["approvalBindsExactParameters"] is True
    assert "approvalEnvelope" not in document["parametersSchema"]["properties"]
    # Registered and executable in source; execution still requires a fresh
    # signed approval — schema inputs never substitute for it.
    assert document["registration"]["executionApproved"] is False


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
    children = [
        stage for stage in document["stages"] if "proposedChildRegistration" in stage
    ]
    assert len(children) == 1
    assert children[0]["proposedChildRegistration"] == ROLLOUT
    assert children[0]["childExecutionPermittedByThisPlan"] is False
    assert document["outstandingInputs"]["authoritativeGenesisInputReferences"] is None
    assert document["outstandingInputs"]["previousBlockEvidence"] is None


def test_requirements_intake_is_reviewed_before_genesis_without_granting_authority():
    document = load(CLOSURE)
    intake = document["requirementsIntake"]
    assert intake["adoption"] == "REQUIREMENTS_REVIEW_ONLY"
    assert intake["placement"] == "BEFORE_GENESIS_ACTIVATION"
    assert intake["reviewStages"] == ["S01", "S03"]
    assert intake["executionAuthorized"] is False
    assert intake["authorityGrantsChanged"] is False
    stages = {stage["id"]: stage for stage in document["stages"]}
    for stage_id in intake["reviewStages"]:
        assert any(
            "requirementsIntake" in item for item in stages[stage_id]["acceptance"]
        )
    clarification = intake["ownerClarification"]
    assert (
        clarification["verificationStatus"]
        == "INTENT_RECORDED_IMPLEMENTATION_UNVERIFIED"
    )
    assert clarification["namesAreNotIdentityProof"] is True
    assert clarification["lukeLeeAndLucianoEquivalence"] == "UNRESOLVED"
    assert clarification["requiredEvidence"]


def test_ledger_locking_is_not_conflated_with_other_financial_operations():
    operations = load(CLOSURE)["requirementsIntake"]["distinctOperations"]
    assert len(operations) == 5
    assert {operation["id"] for operation in operations} == {
        "LEDGER_REASSIGNMENT_AND_LOCK",
        "ASSET_CONVERSION",
        "TOKEN_SUPPLY_BURN",
        "LIABILITY_RETIREMENT",
        "SETTLEMENT_FINALITY",
    }
    for operation in operations:
        assert operation["evidence"]
        assert operation["notEquivalentTo"]


def test_narratives_and_quantitative_claims_are_not_production_proof():
    intake = load(CLOSURE)["requirementsIntake"]
    claims = intake["unverifiedClaims"]
    assert {claim["id"] for claim in claims} == {
        "RESOURCE_VALUATION",
        "FEE_AND_EFFICIENCY",
        "INSTANT_FINALITY",
        "PATENT_STATUS",
        "SECURITY_GUARANTEES",
    }
    for claim in claims:
        assert claim["status"] == "UNVERIFIED"
        assert claim["requiredEvidence"]
    narrative = intake["narrativeProvenance"]
    assert narrative["classification"] == "UNVERIFIED_HISTORICAL_NARRATIVE"
    assert narrative["evidenceReferences"] == []
    for field in (
        "eligibleAsGenesisEvidence",
        "eligibleAsHardwareAttestation",
        "eligibleAsExecutionAuthority",
    ):
        assert narrative[field] is False
    assert intake["roadmap"]["targetYear"] == 2059
    assert intake["roadmap"]["classification"] == "ASPIRATIONAL_ROADMAP_OBJECTIVE"
    assert intake["roadmap"]["currentProtocolGuarantee"] is False


def test_approved_freeze_path_is_design_only_and_record_scoped():
    document = load(CLOSURE)
    decision = document["requirementsIntake"]["ownerClarification"]["freezeDecision"]
    assert decision["mode"] == "FROZEN_WITH_APPROVED_RELEASE_OR_CORRECTION"
    assert decision["designApproved"] is True
    assert decision["executionAuthorized"] is False
    assert decision["implementationStatus"] == "LOCAL_IMPLEMENTATION_NOT_DEPLOYED"
    implementation = decision["localImplementation"]
    for field in ("mappingContract", "persistenceAdapter", "stagedMigration"):
        assert (ROOT / implementation[field]).is_file()
    for field in (
        "dispatcherRegistered",
        "migrationApplied",
        "liveEvidenceVerifierConfigured",
        "azureConcurrencyVerified",
    ):
        assert implementation[field] is False
    assert decision["ordinaryMutationsWhileFrozen"] == "REJECT"
    assert decision["blanketUnfreezeAllowed"] is False
    assert decision["historicalEvidenceOverwriteAllowed"] is False
    assert decision["releaseAndCorrectionAreSeparateActions"] is True
    assert decision["releaseRunbookId"] is None
    assert decision["correctionRunbookId"] is None
    ownership = decision["ownershipMapping"]
    assert ownership["status"] == "UNRESOLVED"
    assert ownership["automaticIdentifierEquivalenceAllowed"] is False
    assert ownership["nameBasedOwnershipAllowed"] is False
    for candidate in ownership["reviewedCandidates"]:
        assert (ROOT / candidate["source"]).is_file()
        assert candidate["usableAsVerifiedMapping"] is False
        assert candidate["reason"]
    for field in ("vaultSource", "identitySource", "repositorySource"):
        assert (ROOT / ownership[field]).is_file()
    assert ownership["requiredEvidence"]
    assert decision["requiredOperationBinding"]
    assert decision["acceptance"]
    assert document["registration"]["executionApproved"] is False


def test_mapping_enrollment_design_cannot_self_authorize_or_migrate_stores():
    decision = load(CLOSURE)["requirementsIntake"]["ownerClarification"][
        "freezeDecision"
    ]
    design = decision["ownershipMapping"]["enrollmentDesign"]
    assert design["status"] == "LOCAL_IMPLEMENTATION_APPROVED"
    assert design["designApproved"] is True
    assert design["approvalScope"]
    for field in (
        "executable",
        "schemaApplied",
        "mappingRowsCreated",
        "newDatabaseRequired",
        "authorityRegistryReplacement",
        "nonceStoreMigrationIncluded",
    ):
        assert design[field] is False
    assert design["targetServer"] == "korenetprog"
    assert design["targetDatabase"] == "korenet_fabric"
    assert design["bootstrap"]["existingApproverAuthorityRequired"] is True
    for field in (
        "mappingMayAuthorizeItsOwnEnrollment",
        "inferFromNameOrGuidMatch",
        "bulkPopulateFromHydrationEvents",
        "autoActivateAfterSignatureCheck",
    ):
        assert design["bootstrap"][field] is False
    assert design["authoritativeInputs"]
    assert design["proposedRecordContract"]["revision"]
    assert design["operationIntegration"]
    recovery = design["crossStoreRecovery"]
    assert recovery["status"] == "PROPOSED_NOT_IMPLEMENTED"
    for field in (
        "distributedTransactionAssumed",
        "automaticNonceDeletionAllowed",
        "automaticResigningAllowed",
    ):
        assert recovery[field] is False
    for field in (
        "operationIdentity",
        "beforeNonceAcceptance",
        "nonceAcceptedCommitUnknown",
        "commitConfirmed",
        "rollbackConfirmed",
        "notificationPending",
    ):
        assert recovery[field]
    assert design["requiredBeforeImplementation"]
    assert design["acceptanceCases"]


def test_production_mode_flags_are_not_accepted_as_ledger_lock_evidence():
    review = load(CLOSURE)["requirementsIntake"]["implementationReview"]
    assert review["ledgerLockImplementationStatus"] == "UNRESOLVED"
    finding = next(
        item
        for item in review["findings"]
        if item["id"] == "PRODUCTION_MODE_LOCK_IS_NOT_LEDGER_LOCK"
    )
    assert (ROOT / finding["sourcePath"]).is_file()
    assert finding["symbol"] == "LockAllServicesToProductionAsync"
    assert finding["classification"] == "NOT_EVIDENCE_OF_LEDGER_LOCK"
    assert finding["executed"] is False
    assert finding["sourceModified"] is False
    assert len(finding["observations"]) == 3
    assert review["remainingEvidence"]


def test_reversible_ledger_freeze_does_not_establish_permanent_lock():
    review = load(CLOSURE)["requirementsIntake"]["implementationReview"]
    finding = next(
        item
        for item in review["findings"]
        if item["id"] == "LEDGER_KOREID_FREEZE_IS_REVERSIBLE"
    )
    for field in ("sourcePath", "persistenceSource", "entitySource"):
        assert (ROOT / finding[field]).is_file()
    assert finding["classification"] == "APPLICATION_FREEZE_NOT_PERMANENT_LOCK"
    assert finding["freezeMethod"] == "FreezeUpstreamMutationAsync"
    assert finding["unfreezeMethod"] == "UnfreezeUpstreamMutationAsync"
    assert finding["runtimeVerified"] is False
    assert finding["executed"] is False
    assert finding["sourceModified"] is False
    assert review["ledgerLockImplementationStatus"] == "UNRESOLVED"
