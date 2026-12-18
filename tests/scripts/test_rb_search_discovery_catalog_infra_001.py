from __future__ import annotations

import importlib
import json
import sys
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]
SCRIPTS = ROOT / "Scripts"
sys.path.insert(0, str(SCRIPTS))
runbook = importlib.import_module("rb_search_discovery_catalog_infra_001")


def test_load_parameters_accepts_only_bound_shape(monkeypatch: pytest.MonkeyPatch) -> None:
    parameters = {
        "sourceSha": "a" * 40,
        "bicepSha256": "b" * 64,
        "executionIntentObject": {
            "runbookId": runbook.RUNBOOK_ID,
            "requestedAction": "BOOTSTRAP_SEARCH_EVENT_INFRASTRUCTURE",
            "movesMoney": False,
        },
        "execute": False,
        "timeoutSeconds": 600,
    }
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(parameters))
    assert runbook.load_parameters() == parameters


def test_load_parameters_rejects_unbound_bicep(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(
        "KORENET_RUNBOOK_PARAMETERS",
        json.dumps(
            {
                "sourceSha": "a" * 40,
                "bicepSha256": "not-a-hash",
                "executionIntentObject": {},
            }
        ),
    )
    with pytest.raises(runbook.RunbookError, match="bicepSha256"):
        runbook.load_parameters()


def test_receipt_is_fixed_scope() -> None:
    correlation_id = "11111111-1111-4111-8111-111111111111"
    receipt = {
        "runbookId": runbook.RUNBOOK_ID,
        "correlationId": correlation_id,
        "sourceSha": "a" * 40,
        "bicepSha256": "b" * 64,
        "topic": runbook.EXPECTED_TOPIC,
        "identity": runbook.EXPECTED_IDENTITY,
        "federatedCredential": runbook.EXPECTED_FEDERATION,
        "serviceAccountSubject": runbook.EXPECTED_SUBJECT,
        "senderRoleVerified": True,
        "serviceAccountAnnotationVerified": True,
        "status": "SUCCEEDED",
        "movesMoney": False,
        "createsIdentity": False,
        "createsRoleAssignment": False,
    }
    runbook.validate_receipt(receipt, "a" * 40, "b" * 64, correlation_id)
    receipt["topic"] = "other-topic"
    with pytest.raises(runbook.RunbookError, match="approved Search infrastructure"):
        runbook.validate_receipt(receipt, "a" * 40, "b" * 64, correlation_id)


def test_registration_and_iac_contracts_are_present() -> None:
    index = (ROOT / "Tools/runbook-executor/src/index.ts").read_text(encoding="utf-8")
    workflow = (ROOT / ".github/workflows/search-events-infrastructure.yml").read_text(
        encoding="utf-8"
    )
    bicep = (ROOT / "infra/search-events/bootstrap.bicep").read_text(encoding="utf-8")
    assert index.count("RB-SEARCH-DISCOVERY-CATALOG-INFRA-001") >= 2
    assert "deployment group what-if" in workflow
    assert "PNR gate closed" in workflow
    assert "createsRoleAssignment': False" in workflow
    assert "Microsoft.ServiceBus/namespaces/topics@2024-01-01" in bicep
    assert (
        "Microsoft.ManagedIdentity/userAssignedIdentities/federatedIdentityCredentials@2024-11-30"
        in bicep
    )