import importlib.util
import json
from pathlib import Path

import pytest


SCRIPT = Path(__file__).parents[1] / "Scripts" / "rb_prologis_tenant_provision_001.py"
SPEC = importlib.util.spec_from_file_location("prologis_tenant_runbook", SCRIPT)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def valid_parameters() -> dict:
    return {
        "applicationId": "TENANT-PROLOGIS",
        "institutionName": "Prologis",
        "bankSlug": "prologis",
        "operatorEmail": "shaun@korenet.cloud",
        "executionIntentObject": {"purpose": "provision Prologis tenant"},
    }


def test_validate_parameters_rejects_operator_drift():
    parameters = valid_parameters()
    parameters["operatorEmail"] = "other@korenet.cloud"

    with pytest.raises(MODULE.RunbookError, match="fixed Prologis allow-list"):
        MODULE.validate_parameters(parameters)


def test_dry_run_does_not_require_token_or_call_api(monkeypatch, capsys):
    monkeypatch.setenv("KORENET_RUNBOOK_ID", MODULE.RUNBOOK_ID)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", MODULE.CONFIRMATION)
    monkeypatch.setenv("KORENET_CORRELATION_ID", "TEST-PROLOGIS-DRY-RUN")
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(valid_parameters()))
    monkeypatch.delenv("KORENET_TENANT_PROVISIONING_TOKEN", raising=False)
    monkeypatch.setattr(
        MODULE,
        "api_json",
        lambda *args, **kwargs: pytest.fail("dry-run must not call the tenant API"),
    )

    assert MODULE.main() == 0
    event = json.loads(capsys.readouterr().out)
    assert event["mode"] == "DRY_RUN"
    assert event["operatorEmail"] == "shaun@korenet.cloud"
    assert event["movesMoney"] is False


def test_live_mode_fails_closed_without_token(monkeypatch):
    parameters = valid_parameters()
    parameters["execute"] = True
    monkeypatch.setenv("KORENET_RUNBOOK_ID", MODULE.RUNBOOK_ID)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", MODULE.CONFIRMATION)
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(parameters))
    monkeypatch.delenv("KORENET_TENANT_PROVISIONING_TOKEN", raising=False)

    with pytest.raises(MODULE.RunbookError, match="required for live mode"):
        MODULE.main()


def test_verify_tenant_rejects_persisted_operator_mismatch():
    tenant = {
        "applicationId": "TENANT-PROLOGIS",
        "institutionName": "Prologis",
        "bankSlug": "prologis",
        "operatorEmail": "wrong@korenet.cloud",
        "primaryDomain": "prologis.korenet.cloud",
        "adminDomain": "prologisadmin.korenet.cloud",
    }

    with pytest.raises(MODULE.RunbookError, match="operatorEmail"):
        MODULE.verify_tenant(tenant)