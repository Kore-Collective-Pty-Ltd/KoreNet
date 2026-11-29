"""Fail-closed guards for the Standard Bank credential identity provisioning runbook.

These cover the escalation paths that matter: a broader role, a broader scope,
a foreign vault, a shared identity, or an unrelated secret.
"""

import importlib.util
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT = REPO_ROOT / "Scripts" / "rb_standardbank_credential_identity_provision_001.py"
SPEC = (
    REPO_ROOT
    / "config"
    / "runbooks"
    / "RB-STANDARDBANK-CREDENTIAL-IDENTITY-PROVISION-001.yaml"
)

_spec = importlib.util.spec_from_file_location("sb_provision", SCRIPT)
assert _spec and _spec.loader
runbook = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(runbook)

VAULT_ID = (
    "/subscriptions/5ebb02ce-71f3-409b-91d3-e33bd7352b03/resourceGroups/korenetprod"
    "/providers/Microsoft.KeyVault/vaults/koreconfigsa"
)
SECRETS_USER = "4633458b-17de-408a-b874-0445c86b69e6"


def base_parameters(**overrides):
    parameters = {
        "subscriptionId": "5ebb02ce-71f3-409b-91d3-e33bd7352b03",
        "tenantId": "c44685be-fd01-4433-a3b6-c46d3e11b82c",
        "resourceGroup": "korenetprod",
        "identityName": "id-korenet-standardbank-credentials",
        "vaultResourceId": VAULT_ID,
        "oidcIssuer": "https://eastus.oic.prod-aks.azure.com/tenant/cluster/",
        "subject": "system:serviceaccount:default:korenet-korenet-api",
        "federatedCredentialName": "korenet-api-standardbank",
        "roleDefinitionId": SECRETS_USER,
        "secretNames": ["STANDARD-BANK-CLIENT-ID", "STANDARD-BANK-H2H-CLIENT-ID"],
        "executionIntentObject": {
            "runbookId": runbook.RUNBOOK_ID,
            "requestedAction": runbook.REQUESTED_ACTION,
        },
    }
    parameters.update(overrides)
    return parameters


def test_valid_parameters_are_accepted_and_default_to_dry_run():
    cfg = runbook.validate_parameters(base_parameters())
    assert cfg["execute"] is False
    assert cfg["roleName"] == "Key Vault Secrets User"
    assert cfg["secretNames"] == [
        "STANDARD-BANK-CLIENT-ID",
        "STANDARD-BANK-H2H-CLIENT-ID",
    ]


@pytest.mark.parametrize(
    "role",
    [
        "8e3af657-a8ff-443c-a75c-2fe8c4bcb635",  # Owner
        "b24988ac-6180-42a0-ab88-20f7382dd24c",  # Contributor
        "00482a5a-887f-4fb3-b363-3b7fe8e74483",  # Key Vault Administrator
    ],
)
def test_privileged_roles_are_refused(role):
    with pytest.raises(runbook.RunbookError, match="allow-list"):
        runbook.validate_parameters(base_parameters(roleDefinitionId=role))


def test_secret_outside_standard_bank_prefix_is_refused():
    with pytest.raises(runbook.RunbookError, match="allow-list"):
        runbook.validate_parameters(
            base_parameters(secretNames=["FabricDb-ConnectionString"])
        )


def test_vault_in_another_subscription_is_refused():
    foreign = VAULT_ID.replace(
        "5ebb02ce-71f3-409b-91d3-e33bd7352b03", "11111111-2222-3333-4444-555555555555"
    )
    with pytest.raises(runbook.RunbookError, match="different subscription"):
        runbook.validate_parameters(base_parameters(vaultResourceId=foreign))


def test_shared_identity_is_refused():
    # The live SA maps to the KoreNet Email Service principal; reusing any
    # non-dedicated identity must be impossible.
    with pytest.raises(runbook.RunbookError, match="dedicated"):
        runbook.validate_parameters(base_parameters(identityName="id-korenet-api-kv"))


def test_execution_intent_must_match_runbook_and_action():
    with pytest.raises(runbook.RunbookError, match="requestedAction"):
        runbook.validate_parameters(
            base_parameters(
                executionIntentObject={
                    "runbookId": runbook.RUNBOOK_ID,
                    "requestedAction": "SOMETHING_ELSE",
                }
            )
        )
    with pytest.raises(runbook.RunbookError, match="runbookId"):
        runbook.validate_parameters(
            base_parameters(
                executionIntentObject={
                    "runbookId": "RB-OTHER-001",
                    "requestedAction": runbook.REQUESTED_ACTION,
                }
            )
        )


def test_scope_is_always_per_secret_never_the_vault():
    cfg = runbook.validate_parameters(base_parameters())
    scope = runbook.secret_scope(cfg, "STANDARD-BANK-CLIENT-ID")
    assert scope == f"{VAULT_ID}/secrets/STANDARD-BANK-CLIENT-ID"
    assert scope != cfg["vaultResourceId"]


def test_duplicate_secret_names_are_refused():
    with pytest.raises(runbook.RunbookError, match="duplicates"):
        runbook.validate_parameters(
            base_parameters(
                secretNames=["STANDARD-BANK-CLIENT-ID", "STANDARD-BANK-CLIENT-ID"]
            )
        )


def test_spec_matches_the_handler_allow_lists():
    spec = yaml.safe_load(SPEC.read_text(encoding="utf-8"))
    assert spec["runbookId"] == runbook.RUNBOOK_ID
    assert spec["confirmationPhrase"] == runbook.CONFIRMATION
    assert spec["implementation"]["scriptPath"] == (
        "Scripts/rb_standardbank_credential_identity_provision_001.py"
    )
    # owner-directive-2026-11-22 live-production conversion (RB-CONVERT)
    assert spec["contract"]["dryRunByDefault"] is False
    assert spec["contract"]["amendedBy"] == "owner-directive-2026-11-22"
    assert spec["contract"]["executablePosture"] == "live-production"
    assert spec["contract"]["movesMoney"] is False
    declared_roles = {
        str(key).lower() for key in spec["allowLists"]["roleDefinitionIds"]
    }
    assert declared_roles == set(runbook.ALLOWED_ROLE_DEFINITION_IDS)
