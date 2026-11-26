import copy
import importlib
from datetime import datetime, timezone
from pathlib import Path

import pytest


@pytest.fixture
def assurance(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "Scripts"))
    return importlib.import_module("koreone_release_assurance")


def bundle(assurance):
    scope = {
        "namespace": "default",
        "service": "koreone-chip",
        "image": "korenetsacr.azurecr.io/koreone-chip@sha256:" + "a" * 64,
    }
    return {
        "correlationId": "corr",
        "scope": scope,
        "evidence": {
            name: {
                "status": "PASS",
                "scope": copy.deepcopy(scope),
                "receiptId": name + "-receipt",
                "sourceRef": "source://" + name,
                "observedAtUtc": "2026-10-14T06:00:00+00:00",
                "backend": "MSSQL",
            }
            for name in assurance.PROFILES["OMEGAPRIME"]
        },
    }


def test_complete_contract_is_not_a_self_issued_certificate(assurance):
    result = assurance.assess(bundle(assurance), "OMEGAFINAL")
    assert result["status"] == "PASS"
    assert result["certificateIssued"] is False
    assert result["requiresIndependentAuthorityVerification"] is True
    assert result["validationScope"] == "EVIDENCE_COMPLETENESS_ONLY"


@pytest.mark.parametrize("state", ["MISSING", "UNKNOWN", "FAIL"])
def test_no_nonpassing_state_is_promoted(assurance, state):
    value = bundle(assurance)
    value["evidence"]["ledgerApplication"]["status"] = state
    result = assurance.assess(value, "OMEGAFINAL")
    assert result["status"] == state
    assert result["checks"]["ledgerApplication"]["status"] == state


def test_missing_source_and_image_mismatch_do_not_pass(assurance):
    value = bundle(assurance)
    value["evidence"]["meshApplication"].pop("receiptId")
    assert assurance.assess(value, "OMEGAFINAL")["status"] == "MISSING"
    value["evidence"]["sqlSchema"]["scope"]["image"] = "other"
    assert assurance.assess(value, "OMEGAFINAL")["status"] == "FAIL"


def test_prime_requires_real_durable_backend_and_checkpoint_evidence(assurance):
    value = bundle(assurance)
    value["evidence"].pop("durableCheckpoint")
    assert assurance.assess(value, "OMEGAFINAL")["status"] == "PASS"
    assert assurance.assess(value, "OMEGAPRIME")["status"] == "MISSING"
    value = bundle(assurance)
    value["evidence"]["durableMission"]["backend"] = "MEMORY"
    assert assurance.assess(value, "OMEGAPRIME")["status"] == "FAIL"


def test_future_timestamps_are_not_accepted(assurance):
    value = bundle(assurance)
    value["evidence"]["rolloutHealth"]["observedAtUtc"] = "2099-01-01T00:00:00+00:00"
    assert (
        assurance.assess(
            value, "OMEGAFINAL", now=datetime(2026, 10, 14, tzinfo=timezone.utc)
        )["status"]
        == "FAIL"
    )


def test_prime_handoff_is_stable_and_never_an_execution_permission(assurance):
    value = bundle(assurance)
    first = assurance.prime_handoff(value)
    second = assurance.prime_handoff(value)
    assert first["idempotencyKey"] == second["idempotencyKey"]
    assert first["requiresBackend"] == "MSSQL"
    assert first["authorizesDeployment"] is False
    assert first["classification"] == "ENGINEERING_READ_ONLY"
    assert first["handoffStatus"] == "NOT_DISPATCHED"
    assert first["requiresHandlerRegistration"] is True
    assert (
        assurance.assess(value, "OMEGAFINAL")["assessmentId"] != first["idempotencyKey"]
    )
