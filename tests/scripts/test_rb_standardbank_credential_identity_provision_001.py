from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "Scripts" / "rb_standardbank_credential_identity_provision_001.py"
SPEC = importlib.util.spec_from_file_location("standardbank_identity_runbook", SCRIPT)
assert SPEC and SPEC.loader
RUNBOOK = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(RUNBOOK)


def valid_parameters() -> dict:
    return {
        "subscriptionId": "00000000-0000-4000-8000-000000000001",
        "tenantId": "00000000-0000-4000-8000-000000000002",
        "resourceGroup": "test-resources",
        "identityName": "id-korenet-standardbank-test",
        "vaultResourceId": "/subscriptions/00000000-0000-4000-8000-000000000001/resourceGroups/test-resources/providers/Microsoft.KeyVault/vaults/test-vault",
        "oidcIssuer": "https://issuer.example.invalid/",
        "subject": "system:serviceaccount:test:standardbank",
        "federatedCredentialName": "test-federation",
        "roleDefinitionId": "4633458b-17de-408a-b874-0445c86b69e6",
        "secretNames": ["STANDARD-BANK-CLIENT-ID", "STANDARD-BANK-CLIENT-SECRET"],
        "execute": False,
        "executionIntentObject": {
            "runbookId": RUNBOOK.RUNBOOK_ID,
            "requestedAction": RUNBOOK.REQUESTED_ACTION,
        },
    }


def test_registered_parameters_pass() -> None:
    parameters = valid_parameters()
    config = RUNBOOK.validate_parameters(parameters)
    assert config["execute"] is False
    assert config["subject"] == parameters["subject"]
    assert config["secretNames"] == parameters["secretNames"]


def test_identity_and_subject_are_exact() -> None:
    spec = yaml.safe_load((REPO / "config/runbooks/RB-STANDARDBANK-CREDENTIAL-IDENTITY-PROVISION-001.yaml").read_text(encoding="utf-8"))
    assert RUNBOOK.IDENTITY_NAME_PATTERN.pattern == spec["allowLists"]["identityName"]
    assert RUNBOOK.SUBJECT_PATTERN.pattern == spec["allowLists"]["subject"]
    assert RUNBOOK.SECRET_NAME_PATTERN.pattern == spec["allowLists"]["secretName"]
    assert RUNBOOK.ALLOWED_ROLE_DEFINITION_IDS == spec["allowLists"]["roleDefinitionIds"]


def test_roles_are_scoped_to_each_secret_never_the_vault() -> None:
    config = RUNBOOK.validate_parameters(valid_parameters())
    vault = config["vaultResourceId"]
    scopes = [RUNBOOK.secret_scope(config, name) for name in config["secretNames"]]
    assert len(scopes) == len(config["secretNames"])
    assert vault not in scopes
    assert all(scope.startswith(f"{vault}/secrets/STANDARD-BANK-") for scope in scopes)


def test_dry_run_does_not_create_identity_roles_or_secret_values(monkeypatch, capsys) -> None:
    calls = []

    def request(method, path, token, body=None):
        calls.append((method, path, body))
        return 404, {}

    monkeypatch.setenv("KORENET_RUNBOOK_ID", RUNBOOK.RUNBOOK_ID)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", RUNBOOK.CONFIRMATION)
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(valid_parameters()))
    monkeypatch.setattr(RUNBOOK, "arm_token", lambda: "test-only-not-a-token")
    monkeypatch.setattr(RUNBOOK, "arm_request", request)
    assert RUNBOOK.main() == 0
    assert calls and all(method == "GET" for method, _, _ in calls)
    assert json.loads(capsys.readouterr().out)["mode"] == "DRY_RUN"


@pytest.mark.parametrize("key,value", [
    ("secretNames", ["OTHER-BANK-CLIENT-ID"]),
    ("secretNames", ["STANDARD-BANK-CLIENT-ID", "STANDARD-BANK-CLIENT-ID"]),
    ("secretNames", []),
    ("identityName", "shared-identity"),
    ("subject", "invalid-subject"),
    ("roleDefinitionId", "00000000-0000-4000-8000-000000000003"),
    ("vaultResourceId", "/subscriptions/00000000-0000-4000-8000-000000000099/resourceGroups/test/providers/Microsoft.KeyVault/vaults/test"),
])
def test_alias_or_scope_drift_fails_closed(key, value) -> None:
    parameters = valid_parameters()
    parameters[key] = value
    with pytest.raises(RUNBOOK.RunbookError):
        RUNBOOK.validate_parameters(parameters)


def test_executor_registration_is_tier2_gated() -> None:
    source = (REPO / "Tools" / "runbook-executor" / "src" / "index.ts").read_text(encoding="utf-8")
    assert RUNBOOK.RUNBOOK_ID in source
    assert "eligibleOnlyAfterArming: true" in source
    assert "executionIntentRequired: true" in source
    assert "directExecutionSupported: true" in source