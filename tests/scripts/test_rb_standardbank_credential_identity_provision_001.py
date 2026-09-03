from __future__ import annotations

import importlib.util
from pathlib import Path


REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "Scripts" / "rb_standardbank_credential_identity_provision_001.py"
SPEC = importlib.util.spec_from_file_location("standardbank_identity_runbook", SCRIPT)
assert SPEC and SPEC.loader
RUNBOOK = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(RUNBOOK)


def valid_parameters() -> dict:
    return {
        **RUNBOOK.EXPECTED,
        "secretNames": list(RUNBOOK.SECRET_NAMES),
        "execute": False,
        "executionIntentObject": {
            "runbookId": RUNBOOK.RUNBOOK_ID,
            "requestedAction": RUNBOOK.EXPECTED_ACTION,
        },
    }


def test_registered_parameters_pass() -> None:
    assert RUNBOOK.validate_parameters(valid_parameters()) is None


def test_identity_and_subject_are_exact() -> None:
    assert RUNBOOK.EXPECTED["identityName"] == "id-korenet-standardbank-credentials"
    assert RUNBOOK.EXPECTED["subject"] == "system:serviceaccount:default:korenet-korenet-api"
    assert "806affba-91cf-427b-b5bd-2442e24b4961" not in str(RUNBOOK.EXPECTED)


def test_roles_are_scoped_to_each_secret_never_the_vault() -> None:
    vault = RUNBOOK.EXPECTED["vaultResourceId"]
    scopes = RUNBOOK.secret_scopes(vault)
    assert len(scopes) == 12
    assert vault not in scopes
    assert all(scope.startswith(f"{vault}/secrets/STANDARD-BANK-") for scope in scopes)


def test_bootstrap_value_is_noncredential_and_disabled_by_contract() -> None:
    assert RUNBOOK.BOOTSTRAP_VALUE == "PENDING_BANK_CAPTURE"
    source = SCRIPT.read_text(encoding="utf-8")
    assert '"--disabled", "true"' in source
    assert "if secret_name in existing" in source


def test_alias_or_scope_drift_fails_closed() -> None:
    parameters = valid_parameters()
    parameters["secretNames"] = ["STANDARD-BANK-CLIENT-ID"]
    assert "12-alias" in RUNBOOK.validate_parameters(parameters)
    parameters = valid_parameters()
    parameters["vaultResourceId"] = "/subscriptions/other/vaults/other"
    assert "vaultResourceId" in RUNBOOK.validate_parameters(parameters)


def test_executor_registration_is_tier2_gated() -> None:
    source = (REPO / "Tools" / "runbook-executor" / "src" / "index.ts").read_text(encoding="utf-8")
    assert RUNBOOK.RUNBOOK_ID in source
    assert "eligibleOnlyAfterArming: true" in source
    assert "executionIntentRequired: true" in source
    assert "directExecutionSupported: true" in source