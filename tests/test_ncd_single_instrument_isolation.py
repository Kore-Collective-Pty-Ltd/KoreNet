from __future__ import annotations

import ast
import hashlib
import logging
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

import pytest
from flask import Flask, g, jsonify, redirect, request

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "services" / "ncd-portal"))


@pytest.fixture(autouse=True)
def _custody_confirmations_available(monkeypatch):
    """Euroclear checks only arm when a confirmation source exists to reconcile against."""
    monkeypatch.setenv("KORE_CUSTODY_CONFIRMATIONS", "{}")
    monkeypatch.delenv("KORE_CUSTODY_CONFIRMATIONS_FILE", raising=False)

from ncd_update_guard import (  # noqa: E402
    ProtectedAssetBoundaryViolation,
    assess_evidence_mapping,
    invalidate_stale_evidence_mapping,
    save_failure_contract,
    transition_evidence_mapping,
    validate_instrument_registration,
    validate_single_instrument_transition,
)
from korenet_infrastructure.persistence import ncd_dashboard_store  # noqa: E402


@pytest.mark.parametrize("field,value", [("amount", "NaN"), ("amount", "0"), ("amount", True),
                                        ("currency", "US"), ("isin", "invalid"), ("instrument_kore_id", [])])
def test_mapping_assessment_rejects_invalid_binding_values(field, value):
    record = {"instrument_kore_id": "KORE-TEST", "isin": "US0378331005",
              "amount": "100.00", "currency": "USD"}
    record[field] = value
    assessment = assess_evidence_mapping(record)
    assert assessment["checks"]["instrumentBindingValid"] is False
    assert "instrumentBindingValid" in assessment["blockingChecks"]


def test_mapping_assessment_is_read_only_and_does_not_trust_verification_labels():
    from copy import deepcopy

    record = {"instrument_kore_id": "KORE-TEST", "isin": "US0378331005",
              "amount": "100.00", "currency": "USD"}
    record["evidence_mapping"] = {
        "binding": dict(record), "status": "APPROVED", "version": 2,
        "connector_id": "BANK", "provider_transaction_id": "TX-TEST", "settlement_id": "SET-TEST",
        "proposed_by": "maker", "reviewed_by": "checker", "verification_status": "VERIFIED",
    }
    before = deepcopy(record)
    assessment = assess_evidence_mapping(record)
    assert record == before
    assert assessment["reviewReadyForVerification"] is True
    assert assessment["blockingChecks"] == []
    assert assessment["providerVerification"] == "NOT_PERFORMED"
    assert assessment["registryReadiness"] == "NOT_DETERMINED"
    record["amount"] = "101.00"
    assert "instrumentBindingCurrent" in assess_evidence_mapping(record)["blockingChecks"]


@pytest.mark.parametrize("mapping", [None, [], "invalid", {}, {"version": True},
                                      {"status": "APPROVED", "proposed_by": "same", "reviewed_by": "same"}])
def test_mapping_assessment_rejects_missing_or_malformed_review(mapping):
    assessment = assess_evidence_mapping({"evidence_mapping": mapping})
    assert assessment["reviewReadyForVerification"] is False
    assert assessment["blockingChecks"]
    assert assessment["registryReadiness"] == "NOT_DETERMINED"


def _us_record(ncd_id: str = "NCD-1", kore_id: str = "KORE-1") -> dict:
    return {
        "ncd_id": ncd_id,
        "instrument_kore_id": kore_id,
        "isin": "US0378331005",
        "cusip": "037833100",
        "cins": "",
        "include_euroclear": False,
        "status": "ACTIVE",
    }


def test_save_failure_exposes_only_failed_requirements() -> None:
    result = save_failure_contract(
        {"validationResults": {"fundsEvidenceLinked": False, "euroclearVerification": False,
                               "crossRecordImpactDetected": False, "cinsRequired": False}},
        "NCD-TEST", 409,
    )
    assert result["missing"] == ["Euroclear Verification", "Funding Evidence"]
    assert result["message"] == "Validation failed"
    assert result["correlationId"] == "NCD-TEST"
    assert result["code"] == "NCD-VAL-001"


def test_save_failure_sanitizes_database_exceptions() -> None:
    result = save_failure_contract({"error": "database password=secret", "validationResults": {"reason": "private"}}, "NCD-TEST", 500)
    assert "secret" not in str(result)
    assert "private" not in str(result)
    assert result["code"] == "NCD-SAVE-001"


def test_save_failure_uses_blocking_checks_not_waived_identifier_checks() -> None:
    result = save_failure_contract(
        {"validationResults": {"cusipMatchesIsin": False, "fundsEvidenceLinked": False,
                               "failedChecks": ["fundsEvidenceLinked"]}},
        "NCD-TEST", 409,
    )
    assert result["missing"] == ["Funding Evidence"]


@pytest.mark.parametrize("validation", [None, [], "invalid"])
def test_save_failure_handles_malformed_validation(validation) -> None:
    result = save_failure_contract({"validationResults": validation}, "NCD-TEST", 409)
    assert result["validationResults"] == {}
    assert result["missing"] == []


@pytest.mark.parametrize("status_code", [200, 409, 500, 302])
def test_save_response_hook_preserves_redirects_and_emits_sanitized_events(status_code):
    import json

    tree = ast.parse((ROOT / "services/ncd-portal/app.py").read_text(encoding="utf-8-sig"))
    function = next(node for node in tree.body if isinstance(node, ast.FunctionDef)
                    and node.name == "normalize_ncd_save_response")
    function.decorator_list = []
    events = []
    audits = []
    namespace = {
        "request": request, "g": g, "uuid": uuid, "json": json,
        "datetime": datetime, "timezone": timezone, "logging": logging,
        "_hashlib": hashlib, "save_failure_contract": save_failure_contract,
        "_authenticated_actor": lambda: "test-actor",
        "_audit_log": lambda *args: audits.append(args),
        "_publish_event": lambda *args: events.append(args),
    }
    exec(compile(ast.Module(body=[function], type_ignores=[]), "ncd-save-response", "exec"), namespace)
    application = Flask(__name__)
    application.add_url_rule("/test/<ncd_id>", endpoint="api_update_instrument",
                             view_func=lambda ncd_id: "", methods=["PUT"])
    with application.test_request_context("/test/TEST-NCD", method="PUT", json={"notes": "private value"}):
        g.request_id = "NCD-TEST"
        response = redirect("/auth/login") if status_code == 302 else jsonify(
            success=status_code == 200, error="database password=private" if status_code == 500 else "Rejected"
        )
        response.status_code = status_code
        normalized = namespace["normalize_ncd_save_response"](response)
        assert normalized.status_code == status_code
        assert normalized.headers["X-Correlation-ID"] == "NCD-TEST"
        if status_code == 302:
            assert normalized.headers["Location"] == "/auth/login"
            assert not events and not audits
        else:
            assert normalized.get_json()["status"] == ("SUCCESS" if status_code == 200 else "BLOCKED")
            assert len(events) == len(audits) == 1
            assert "private" not in str(events)
            assert events[0][1]["payload"] == {"notes": "[REDACTED]"}


def test_evidence_mapping_requires_independent_review_and_never_confirms_funding():
    record = {**_us_record(), "amount": "100", "currency": "USD"}
    proposal = {"action": "propose", "expected_version": 0, "connector_id": "BANK", "provider_transaction_id": "TX-1", "settlement_id": "SET-1"}
    mapping = transition_evidence_mapping(record, proposal, "maker", "2026-09-12T00:00:00Z")
    record["evidence_mapping"] = mapping
    review = {"action": "approve", "expected_version": 1}
    with pytest.raises(PermissionError):
        transition_evidence_mapping(record, review, "maker", "2026-09-12T00:01:00Z")
    approved = transition_evidence_mapping(record, review, "checker", "2026-09-12T00:01:00Z")
    assert approved["status"] == "APPROVED"
    assert approved["verification_status"] == "UNVERIFIED"
    assert approved["version"] == 2
    assert "fundingConfirmed" not in approved
    with pytest.raises(ValueError, match="details changed"):
        transition_evidence_mapping({**record, "amount": "101"}, review, "checker", "now")
    with pytest.raises(ValueError, match="Mapping changed"):
        transition_evidence_mapping(record, {**review, "expected_version": 0}, "checker", "now")
    with pytest.raises(ValueError, match="Provide only"):
        transition_evidence_mapping(record, {**proposal, "expected_version": 1, "verification_status": "VERIFIED"}, "maker", "now")


def test_mapping_rejection_reproposal_and_approval_replay():
    record = {**_us_record(), "amount": "100", "currency": "USD"}
    proposal = {"action": "propose", "expected_version": 0, "connector_id": "BANK", "provider_transaction_id": "TX-1", "settlement_id": "SET-1"}
    record["evidence_mapping"] = transition_evidence_mapping(record, proposal, "maker", "now")
    record["evidence_mapping"] = transition_evidence_mapping(record, {"action": "reject", "expected_version": 1}, "checker", "now")
    assert record["evidence_mapping"]["status"] == "REJECTED"
    with pytest.raises(ValueError, match="No pending"):
        transition_evidence_mapping(record, {"action": "approve", "expected_version": 2}, "checker", "now")
    replacement = transition_evidence_mapping(record, {**proposal, "expected_version": 2, "provider_transaction_id": "TX-2"}, "maker", "now")
    assert replacement["version"] == 3
    assert replacement["status"] == "PENDING_REVIEW"
    assert "reviewed_by" not in replacement
    assert replacement["verification_status"] == "UNVERIFIED"


@pytest.mark.parametrize("field,value", [("connector_id", "../bank"), ("provider_transaction_id", []), ("settlement_id", ""), ("expected_version", True)])
def test_mapping_rejects_invalid_source_identifiers(field, value):
    record = {**_us_record(), "amount": "100", "currency": "USD"}
    proposal = {"action": "propose", "expected_version": 0, "connector_id": "BANK", "provider_transaction_id": "TX-1", "settlement_id": "SET-1", field: value}
    with pytest.raises(ValueError):
        transition_evidence_mapping(record, proposal, "maker", "now")


@pytest.mark.parametrize("changes", [
    {"version": True}, {"version": -1}, {"version": "1"}, {"version": 0},
    {"proposed_by": None}, {"proposed_by": " "},
    {"connector_id": "../bank"}, {"provider_transaction_id": []}, {"settlement_id": ""},
])
def test_mapping_review_rejects_corrupt_stored_proposal(changes):
    record = {**_us_record(), "amount": "100", "currency": "USD"}
    proposal = {"action": "propose", "expected_version": 0, "connector_id": "BANK", "provider_transaction_id": "TX-1", "settlement_id": "SET-1"}
    record["evidence_mapping"] = {
        **transition_evidence_mapping(record, proposal, "maker", "now"), **changes,
    }
    with pytest.raises(ValueError):
        transition_evidence_mapping(record, {"action": "approve", "expected_version": 1}, "checker", "now")


@pytest.mark.parametrize("mapping", [None, [], "", False])
def test_mapping_does_not_reset_malformed_stored_state(mapping):
    record = {**_us_record(), "amount": "100", "currency": "USD", "evidence_mapping": mapping}
    proposal = {"action": "propose", "expected_version": 0, "connector_id": "BANK", "provider_transaction_id": "TX-1", "settlement_id": "SET-1"}
    with pytest.raises(ValueError, match="malformed"):
        transition_evidence_mapping(record, proposal, "maker", "now")


def test_mapping_requires_nonempty_actor():
    with pytest.raises(PermissionError):
        transition_evidence_mapping({}, {}, "", "now")


@pytest.mark.parametrize("status", ["APPROVED", "PENDING_REVIEW"])
@pytest.mark.parametrize("field,value", [("amount", "101"), ("currency", "EUR"), ("isin", "US5949181045"), ("instrument_kore_id", "KORE-2")])
def test_changed_binding_invalidates_mapping_once(status, field, value):
    record = {**_us_record(), "amount": "100", "currency": "USD"}
    binding = {key: record[key] for key in ("instrument_kore_id", "isin", "amount", "currency")}
    record["evidence_mapping"] = {"status": status, "version": 2, "binding": binding, "proposed_by": "maker", "reviewed_by": "checker"}
    record[field] = value
    assert invalidate_stale_evidence_mapping(record) is True
    mapping = record["evidence_mapping"]
    assert mapping["status"] == "STALE"
    assert mapping["version"] == 3
    assert mapping["verification_status"] == "UNVERIFIED"
    assert mapping["binding"] == binding
    assert mapping["reviewed_by"] == "checker"
    assert invalidate_stale_evidence_mapping(record) is False
    assert record["evidence_mapping"]["version"] == 3


def test_unrelated_edit_preserves_mapping_approval():
    record = {**_us_record(), "amount": "100", "currency": "USD", "notes": "changed"}
    record["evidence_mapping"] = {"status": "APPROVED", "version": 2,
        "binding": {key: record[key] for key in ("instrument_kore_id", "isin", "amount", "currency")}}
    assert invalidate_stale_evidence_mapping(record) is False
    assert record["evidence_mapping"]["status"] == "APPROVED"


def test_save_persists_stale_mapping_and_preserves_prior_revision(tmp_path):
    import copy
    import json
    import os

    source = ast.parse((ROOT / "services/ncd-portal/app.py").read_text(encoding="utf-8-sig"))
    function = next(item for item in source.body if isinstance(item, ast.FunctionDef)
                    and item.name == "_save_single_instrument_update")
    original = {**_us_record(), "amount": "100", "currency": "USD"}
    original["evidence_mapping"] = {
        "status": "APPROVED", "version": 2, "reviewed_by": "checker",
        "binding": {key: original[key] for key in ("instrument_kore_id", "isin", "amount", "currency")},
    }
    candidate = {**copy.deepcopy(original), "amount": "101"}
    revisions = []
    audits = []
    registry_path = tmp_path / "registry.json"
    namespace = {
        "invalidate_stale_evidence_mapping": invalidate_stale_evidence_mapping,
        "validate_single_instrument_transition": validate_single_instrument_transition,
        "require_verified_custody_registration": lambda *_: False,
        "ProtectedAssetBoundaryViolation": ProtectedAssetBoundaryViolation,
        "_new_revision": lambda record, operation, actor: {"revision_id": "REV-TEST", "instrument": copy.deepcopy(record)},
        "_pg_registry_enabled": lambda: False,
        "_append_local_revision": revisions.append,
        "_REGISTRY_FILE": str(registry_path), "os": os, "uuid": uuid, "json": json,
        "_audit_log": lambda *args: audits.append(args),
    }
    exec(compile(ast.Module(body=[function], type_ignores=[]), "ncd-save-mapping", "exec"), namespace)
    result = namespace["_save_single_instrument_update"](
        [original], [candidate], original, candidate, operation="UPDATE_INSTRUMENT", actor="editor"
    )
    persisted = json.loads(registry_path.read_text())[0]
    assert persisted["amount"] == "101"
    assert persisted["evidence_mapping"]["status"] == "STALE"
    assert persisted["evidence_mapping"]["version"] == 3
    assert result["evidenceMappingInvalidated"] is True
    assert revisions[0]["instrument"]["evidence_mapping"]["status"] == "APPROVED"
    assert original["evidence_mapping"]["version"] == 2
    assert audits[-1][2]["validationResults"]["evidenceMappingInvalidated"] is True


@pytest.mark.parametrize("allow_bulk", [False, True])
@pytest.mark.parametrize("postgres", [False, True])
def test_registry_save_invalidates_only_changed_mapping(tmp_path, monkeypatch, allow_bulk, postgres):
    import copy
    import json
    import os

    tree = ast.parse((ROOT / "services/ncd-portal/app.py").read_text(encoding="utf-8-sig"))
    function = next(item for item in tree.body if isinstance(item, ast.FunctionDef) and item.name == "_save_registry")
    original = {**_us_record(), "amount": "100", "currency": "USD"}
    original["evidence_mapping"] = {
        "status": "APPROVED", "version": 2, "reviewed_by": "checker",
        "binding": {key: original[key] for key in ("instrument_kore_id", "isin", "amount", "currency")},
    }
    unrelated = {**copy.deepcopy(original), "ncd_id": "NCD-2", "instrument_kore_id": "KORE-2"}
    baseline = [original, unrelated]
    candidates = copy.deepcopy(baseline)
    candidates[0]["amount"] = "101"
    persisted = []
    revisions = []

    def update(record, **kwargs):
        assert kwargs["expected_instrument"] == original
        persisted.append(copy.deepcopy(record))
        return 1

    monkeypatch.setattr(ncd_dashboard_store, "update_instrument", update)
    monkeypatch.setattr(ncd_dashboard_store, "save_registry", lambda records: persisted.extend(copy.deepcopy(records)))
    registry_path = tmp_path / "registry.json"
    namespace = {
        "_load_registry": lambda: copy.deepcopy(baseline),
        "invalidate_stale_evidence_mapping": invalidate_stale_evidence_mapping,
        "validate_single_instrument_transition": validate_single_instrument_transition,
        "validate_instrument_registration": validate_instrument_registration,
        "require_verified_custody_registration": lambda *_: False,
        "ProtectedAssetBoundaryViolation": ProtectedAssetBoundaryViolation,
        "_new_revision": lambda record, operation, actor: {"revision_id": "REV-TEST", "instrument": copy.deepcopy(record), "operation": operation, "actor": actor},
        "_pg_registry_enabled": lambda: postgres, "_append_local_revision": revisions.append,
        "_REGISTRY_FILE": str(registry_path), "os": os, "uuid": uuid, "json": json, "logging": logging,
    }
    exec(compile(ast.Module(body=[function], type_ignores=[]), "ncd-registry-save", "exec"), namespace)
    namespace["_save_registry"](candidates, allow_bulk=allow_bulk)
    if not postgres:
        persisted = json.loads(registry_path.read_text())
    assert persisted[0]["evidence_mapping"]["status"] == "STALE"
    assert persisted[0]["evidence_mapping"]["version"] == 3
    assert persisted[0]["evidence_mapping"]["verification_status"] == "UNVERIFIED"
    assert candidates[1] == unrelated
    if len(persisted) == 2:
        assert persisted[1] == unrelated
    assert original["evidence_mapping"]["status"] == "APPROVED"
    if not postgres and not allow_bulk:
        assert revisions[0]["instrument"] == original


def _euroclear_record() -> dict:
    return {
        **_us_record(),
        "amount": "1000000.00",
        "currency": "USD",
        "include_euroclear": True,
        "pof_euroclear_ref": "EC-ISSUED-1",
        "pof_custody_ref": "CUSTODY-1",
        "pof_account_ref": "ACCOUNT-1",
        "deposit_ref": "DEPOSIT-1",
        "deposit_amount": "1000000.00",
        "deposit_currency": "USD",
        "deposit_status": "CONFIRMED",
    }


def test_one_action_changes_only_selected_record() -> None:
    selected = _us_record()
    unrelated = _us_record("NCD-2", "KORE-2")
    unrelated["isin"] = "US5949181045"
    unrelated["cusip"] = "594918104"
    after = [{**selected, "notes": "updated"}, dict(unrelated)]

    result = validate_single_instrument_transition(
        [selected, unrelated], after, "NCD-1", euroclear_verifier=lambda *_: False
    )

    assert result["affectedRecordCount"] == 1
    assert result["changedRecordIds"] == ["NCD-1"]
    assert result["crossRecordImpactDetected"] is False


def test_cross_record_change_is_blocked() -> None:
    selected = _us_record()
    unrelated = _us_record("NCD-2", "KORE-2")
    unrelated["isin"] = "US5949181045"
    unrelated["cusip"] = "594918104"

    with pytest.raises(ProtectedAssetBoundaryViolation) as caught:
        validate_single_instrument_transition(
            [selected, unrelated],
            [{**selected, "notes": "updated"}, {**unrelated, "notes": "wrong"}],
            "NCD-1",
            euroclear_verifier=lambda *_: False,
        )

    assert caught.value.validation_results["affectedRecordCount"] == 2
    assert caught.value.validation_results["crossRecordImpactDetected"] is True


def test_kore_id_cannot_change() -> None:
    before = _us_record()
    with pytest.raises(ProtectedAssetBoundaryViolation):
        validate_single_instrument_transition(
            [before],
            [{**before, "instrument_kore_id": "KORE-OTHER"}],
            "NCD-1",
            euroclear_verifier=lambda *_: False,
            allow_identifier_change=True,
        )


def test_us_isin_must_embed_exact_cusip() -> None:
    record = {**_us_record(), "cusip": "594918104"}
    with pytest.raises(ProtectedAssetBoundaryViolation) as caught:
        validate_instrument_registration(record, euroclear_verifier=lambda *_: False)
    assert caught.value.validation_results["cusipMatchesIsin"] is False


def test_non_us_identifier_requires_valid_cins() -> None:
    record = {
        **_us_record(),
        "isin": "GB0002634946",
        "cusip": "037833100",
        "cins": "",
    }
    with pytest.raises(ProtectedAssetBoundaryViolation) as caught:
        validate_instrument_registration(record, euroclear_verifier=lambda *_: False)
    assert caught.value.validation_results["cinsRequired"] is True
    assert caught.value.validation_results["cinsValid"] is False

    record["cins"] = "G12345677"
    result = validate_instrument_registration(
        record, euroclear_verifier=lambda *_: False
    )
    assert result["cinsValid"] is True


def test_euroclear_registration_requires_external_verification_and_fund_evidence() -> (
    None
):
    record = _euroclear_record()
    with pytest.raises(ProtectedAssetBoundaryViolation) as caught:
        validate_instrument_registration(record, euroclear_verifier=lambda *_: False)
    assert caught.value.validation_results["euroclearVerification"] is False

    record["deposit_ref"] = ""
    with pytest.raises(ProtectedAssetBoundaryViolation) as caught:
        validate_instrument_registration(record, euroclear_verifier=lambda *_: True)
    assert caught.value.validation_results["fundsEvidenceLinked"] is False


def test_validator_reports_evidence_failures_without_waived_legacy_identifier_checks():
    before = {**_euroclear_record(), "cusip": "594918104"}
    after = {**before, "amount": "1000001.00"}
    with pytest.raises(ProtectedAssetBoundaryViolation) as caught:
        validate_single_instrument_transition(
            [before], [after], "NCD-1", euroclear_verifier=lambda *_: False
        )
    validation = caught.value.validation_results
    assert validation["cusipMatchesIsin"] is False
    assert validation["identifierFieldsUnchanged"] is True
    assert validation["failedChecks"] == [
        "euroclearReferenceMatches", "euroclearVerification", "fundsEvidenceLinked"
    ]
    response = save_failure_contract({"validationResults": validation}, "NCD-TEST", 409)
    assert "CUSIP matching the ISIN" not in response["missing"]
    assert "Funding Evidence" in response["missing"]
    allowed = validate_single_instrument_transition(
        [before], [{**before, "notes": "unrelated correction"}], "NCD-1",
        euroclear_verifier=lambda *_: False,
    )
    assert allowed["failedChecks"] == []


def test_euroclear_update_is_scoped_and_verified() -> None:
    before = _euroclear_record()
    after = {**before, "pof_euroclear_ref": "EC-ISSUED-2"}

    with pytest.raises(ProtectedAssetBoundaryViolation):
        validate_single_instrument_transition(
            [before], [after], "NCD-1", euroclear_verifier=lambda *_: False
        )

    result = validate_single_instrument_transition(
        [before], [after], "NCD-1", euroclear_verifier=lambda *_: True
    )
    assert result["affectedRecordCount"] == 1
    assert result["euroclearVerification"] is True


def test_euroclear_edits_are_not_blocked_without_a_confirmation_source(
    monkeypatch,
) -> None:
    monkeypatch.delenv("KORE_CUSTODY_CONFIRMATIONS", raising=False)
    monkeypatch.delenv("KORE_CUSTODY_CONFIRMATIONS_FILE", raising=False)
    before = _euroclear_record()

    allowed = validate_single_instrument_transition(
        [before], [{**before, "amount": "1000001.00"}], "NCD-1",
        euroclear_verifier=lambda *_: False,
    )
    assert allowed["outcome"] == "ALLOW"
    assert allowed["affectedRecordCount"] == 1
    assert allowed["failedChecks"] == []

    # Withdrawing a claim that carries a real reference stays blocked.
    with pytest.raises(ProtectedAssetBoundaryViolation) as caught:
        validate_single_instrument_transition(
            [before], [{**before, "include_euroclear": False}], "NCD-1",
            euroclear_verifier=lambda *_: False,
        )
    assert caught.value.validation_results["euroclearStateConsistent"] is False


@pytest.mark.parametrize("value", ["Infinity", "-Infinity", "NaN", "sNaN"])
def test_nonfinite_funding_never_counts_as_evidence(value):
    record = {**_euroclear_record(), "amount": value, "deposit_amount": value}
    with pytest.raises(ProtectedAssetBoundaryViolation) as caught:
        validate_instrument_registration(record, euroclear_verifier=lambda *_: True)
    assert caught.value.validation_results["fundsEvidenceLinked"] is False


def test_euroclear_reference_cannot_survive_disabled_registration() -> None:
    before = _euroclear_record()
    after = {**before, "include_euroclear": False}

    with pytest.raises(ProtectedAssetBoundaryViolation) as caught:
        validate_single_instrument_transition(
            [before], [after], "NCD-1", euroclear_verifier=lambda *_: False
        )

    assert caught.value.validation_results["euroclearStateConsistent"] is False
    assert caught.value.validation_results["outcome"] == "BLOCKED"


def test_postgres_update_rejects_stale_before_state(monkeypatch) -> None:
    expected = _us_record()
    current = {**expected, "notes": "concurrent update"}

    class Cursor:
        rowcount = 0

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def execute(self, *_args):
            return None

        def fetchall(self):
            return [(current,)]

    class Connection:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def cursor(self):
            return Cursor()

        def close(self):
            return None

    monkeypatch.setattr(ncd_dashboard_store, "_connect", lambda: Connection())
    monkeypatch.setattr(ncd_dashboard_store, "ensure_schema", lambda _cursor: None)

    with pytest.raises(RuntimeError, match="changed concurrently"):
        ncd_dashboard_store.update_instrument(
            {**expected, "notes": "our update"},
            expected_instrument=expected,
            expected_ncd_id="NCD-1",
            expected_kore_id="KORE-1",
            expected_isin="US0378331005",
        )


def test_rollback_restores_only_selected_issue_and_registration() -> None:
    prior = _euroclear_record()
    prior["notes"] = "prior issue"
    current = {**prior, "notes": "current issue", "pof_euroclear_ref": "EC-ISSUED-2"}
    unrelated = _us_record("NCD-2", "KORE-2")
    unrelated["isin"] = "US5949181045"
    unrelated["cusip"] = "594918104"

    result = validate_single_instrument_transition(
        [current, unrelated],
        [prior, dict(unrelated)],
        "NCD-1",
        euroclear_verifier=lambda *_: {
            "reference": "EC-ISSUED-1",
            "source": "Euroclear custody API",
        },
        allow_identifier_change=True,
    )

    assert result["outcome"] == "ALLOW"
    assert result["affectedRecordCount"] == 1
    assert result["changedRecordIds"] == ["NCD-1"]
    assert result["euroclearReferenceMatches"] is True


def test_rollback_blocks_stale_euroclear_registration_reference() -> None:
    prior = _euroclear_record()
    current = {**prior, "notes": "current issue", "pof_euroclear_ref": "EC-ISSUED-2"}

    with pytest.raises(ProtectedAssetBoundaryViolation) as caught:
        validate_single_instrument_transition(
            [current],
            [prior],
            "NCD-1",
            euroclear_verifier=lambda *_: {
                "reference": "EC-CURRENT-PROVIDER-REF",
                "source": "Euroclear custody API",
            },
            allow_identifier_change=True,
        )

    assert caught.value.validation_results["euroclearReferenceMatches"] is False


def test_postgres_update_captures_revision_in_same_transaction(monkeypatch) -> None:
    expected = _us_record()
    statements = []

    class Cursor:
        rowcount = 1

        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def execute(self, statement, _params=None):
            statements.append(" ".join(statement.split()))

        def fetchall(self):
            return [(expected,)]

    class Connection:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def cursor(self):
            return Cursor()

        def close(self):
            return None

    monkeypatch.setattr(ncd_dashboard_store, "_connect", lambda: Connection())
    monkeypatch.setattr(ncd_dashboard_store, "ensure_schema", lambda _cursor: None)

    affected = ncd_dashboard_store.update_instrument(
        {**expected, "notes": "new issue"},
        expected_instrument=expected,
        expected_ncd_id="NCD-1",
        expected_kore_id="KORE-1",
        expected_isin="US0378331005",
        revision_id="REV-1",
        operation="UPDATE_INSTRUMENT",
        actor="operator@example.test",
    )

    assert affected == 1
    assert any("INSERT INTO ncd_instrument_revisions" in sql for sql in statements)
    assert any("UPDATE ncd_instrument_registry" in sql for sql in statements)
    assert next(
        index
        for index, sql in enumerate(statements)
        if "ncd_instrument_revisions" in sql
    ) < next(
        index
        for index, sql in enumerate(statements)
        if "UPDATE ncd_instrument_registry" in sql
    )


def test_failed_checks_lists_only_genuine_failures() -> None:
    """A passing inverted-sense check must never appear as a failure."""
    selected = _us_record()
    after = [{**selected, "cusip": "594918104", "notes": "updated"}]

    with pytest.raises(ProtectedAssetBoundaryViolation) as excinfo:
        validate_single_instrument_transition(
            [dict(selected)],
            after,
            "NCD-1",
            euroclear_verifier=lambda system, isin: None,
            allow_identifier_change=True,
        )

    failed = excinfo.value.validation_results["failedChecks"]
    assert failed == ["cusipMatchesIsin"]
    # crossRecordImpactDetected is False here, which is the PASSING value.
    assert "noCrossRecordImpact" not in failed
    assert "crossRecordImpactDetected" not in failed


def test_failed_checks_empty_when_allowed() -> None:
    selected = _us_record()
    after = [{**selected, "notes": "updated"}]

    result = validate_single_instrument_transition(
        [dict(selected)],
        after,
        "NCD-1",
        euroclear_verifier=lambda system, isin: None,
    )

    assert result["outcome"] == "ALLOW"
    assert result["failedChecks"] == []


def test_registration_failed_checks_names_the_broken_rule() -> None:
    record = _euroclear_record()
    record["deposit_status"] = "PENDING"

    with pytest.raises(ProtectedAssetBoundaryViolation) as excinfo:
        validate_instrument_registration(
            record, euroclear_verifier=lambda system, isin: None
        )

    failed = excinfo.value.validation_results["failedChecks"]
    assert "fundsEvidenceLinked" in failed
    assert "euroclearVerification" in failed