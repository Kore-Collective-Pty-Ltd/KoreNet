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

from ncd_update_guard import (  # noqa: E402
    ProtectedAssetBoundaryViolation,
    save_failure_contract,
    validate_instrument_registration,
    validate_single_instrument_transition,
)
from korenet_infrastructure.persistence import ncd_dashboard_store  # noqa: E402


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