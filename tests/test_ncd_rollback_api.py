from __future__ import annotations

import ast
import copy
import hashlib
import importlib.util
import json
import logging
import os
import re
import sys
import threading
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest
from portal_import import load_portal_app

ROOT = Path(__file__).resolve().parent.parent
PORTAL_DIR = ROOT / "services" / "ncd-portal"
SERVICE_KEY = "test-ncd-service-key"
SERVICE_HEADERS = {"X-KoreNet-Service-Key": SERVICE_KEY}


def test_archive_preview_is_read_only_and_marks_protected_records(isolated_save_app):
    client, namespace, _, _, saved = isolated_save_app
    namespace["_load_registry"] = lambda: [
        {"ncd_id": "NCD-1", "amount": "1.00", "currency": "USD"},
        {
            "ncd_id": "NCD-2",
            "amount": "1",
            "currency": "ZAR",
            "identifiers_locked": True,
            "status": "CERTIFIED",
        },
        {"ncd_id": "NCD-3", "amount": "1", "currency": "USD", "is_archived": True},
        {"ncd_id": "NCD-4", "amount": "2", "currency": "USD"},
    ]
    result = client.get("/api/instruments/unit-value-archive-candidates").get_json()
    assert [item["ncd_id"] for item in result["instruments"]] == ["NCD-1", "NCD-2"]
    assert [item["blocked"] for item in result["instruments"]] == [False, True]
    assert saved == []


def test_creation_boundary_rejection_reports_actionable_error_without_persisting():
    from flask import Flask, g, jsonify, request

    sys.path.insert(0, str(PORTAL_DIR))
    from ncd_update_guard import (
        ProtectedAssetBoundaryViolation,
        save_failure_contract,
        save_input_errors,
    )

    tree = ast.parse((PORTAL_DIR / "app.py").read_text(encoding="utf-8-sig"))
    handler = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "api_generate"
    )
    handler.decorator_list = []
    normalizer = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef)
        and node.name == "normalize_ncd_save_response"
    )
    normalizer.decorator_list = []
    app = Flask("ncd-creation-rejection")
    saved, events, audits = [], [], []

    def blocked_generation(params):
        raise ProtectedAssetBoundaryViolation(
            {"isinValid": False, "fundsEvidenceLinked": False}
        )

    namespace = {
        "request": request,
        "jsonify": jsonify,
        "uuid": uuid,
        "g": g,
        "datetime": datetime,
        "timezone": timezone,
        "logging": logging,
        "json": json,
        "_hashlib": hashlib,
        "ProtectedAssetBoundaryViolation": ProtectedAssetBoundaryViolation,
        "save_failure_contract": save_failure_contract,
        "save_input_errors": save_input_errors,
        "generate_ncd_pack": blocked_generation,
        "_append_instrument": saved.append,
        "_validate_swift_bic": lambda value: True,
        "_authenticated_actor": lambda: "test-user",
        "_audit_log": lambda *args: audits.append(args),
        "_publish_event": lambda *args: events.append(args),
    }
    exec(
        compile(
            ast.Module(body=[handler, normalizer], type_ignores=[]),
            "ncd-create-slice",
            "exec",
        ),
        namespace,
    )
    app.add_url_rule(
        "/api/generate", view_func=namespace["api_generate"], methods=["POST"]
    )
    app.after_request(namespace["normalize_ncd_save_response"])
    response = app.test_client().post(
        "/api/generate",
        json={
            "bank_name": "Test bank",
            "swift_code": "TESTUS33",
            "amount": "100.00",
        },
    )
    body = response.get_json()
    assert response.status_code == 409
    assert body["success"] is False
    assert "Valid ISIN" in body["error"]
    assert "Funding Evidence" in body["error"]
    assert body["correlationId"] == response.headers["X-Correlation-ID"]
    assert audits[-1][2]["correlationId"] == body["correlationId"]
    assert events[-1][0] == "NCD.ValidationFailed"
    assert events[-1][1]["correlationId"] == body["correlationId"]
    assert saved == []


@pytest.mark.parametrize("term", ["5", "5.0", "5e0", 5, 5.0])
def test_creation_generator_accepts_validated_whole_year_terms(term):
    tree = ast.parse((PORTAL_DIR / "app.py").read_text(encoding="utf-8-sig"))
    generator = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "generate_ncd_pack"
    )
    assignment = next(
        node
        for node in generator.body
        if isinstance(node, ast.Assign)
        and any(
            isinstance(target, ast.Name) and target.id == "period_years"
            for target in node.targets
        )
    )
    namespace = {"params": {"period_years": term}, "Decimal": Decimal}
    exec(
        compile(
            ast.Module(body=[assignment], type_ignores=[]), "creation-term", "exec"
        ),
        namespace,
    )
    assert namespace["period_years"] == 5


def test_creation_pack_policy_requires_external_euroclear_evidence(monkeypatch):
    sys.path.insert(0, str(PORTAL_DIR))
    from ncd_update_guard import (
        ProtectedAssetBoundaryViolation,
        validate_instrument_registration,
    )

    # Euroclear checks arm only against a confirmation source.
    monkeypatch.setenv("KORE_CUSTODY_CONFIRMATIONS", "{}")
    monkeypatch.delenv("KORE_CUSTODY_CONFIRMATIONS_FILE", raising=False)

    tree = ast.parse((PORTAL_DIR / "app.py").read_text(encoding="utf-8-sig"))
    policy = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef)
        and node.name == "_apply_locked_pack_policy"
    )
    namespace = {"STANDARD_PACK_VERSION": "test-pack"}
    exec(
        compile(
            ast.Module(body=[policy], type_ignores=[]), "creation-pack-policy", "exec"
        ),
        namespace,
    )
    requested = {
        "ncd_id": "TEST-CREATION",
        "instrument_kore_id": "TEST-KORE-ID",
        "isin": "US5949181045",
        "cusip": "594918104",
        "cins": "",
        "amount": "1.00",
        "currency": "USD",
        "include_euroclear": False,
    }
    declined = namespace["_apply_locked_pack_policy"](requested)
    assert declined["include_euroclear"] is False

    candidate = namespace["_apply_locked_pack_policy"](
        {**requested, "include_euroclear": True}
    )
    assert candidate["include_euroclear"] is True
    with pytest.raises(ProtectedAssetBoundaryViolation) as caught:
        validate_instrument_registration(
            candidate, euroclear_verifier=lambda *args: None
        )
    assert set(caught.value.validation_results["failedChecks"]) == {
        "euroclearVerification",
        "euroclearReferenceMatches",
        "fundsEvidenceLinked",
    }


def test_creation_preserves_exact_decimal_input(isolated_save_app):
    client, namespace, _, _, _ = isolated_save_app
    generated, registered = [], []
    namespace["generate_ncd_pack"] = lambda params: generated.append(
        copy.deepcopy(params)
    ) or {
        "success": True,
        "manifest": {"ncd_id": "TEST-NCD"},
    }
    namespace["_append_instrument"] = registered.append
    payload = {
        "bank_name": "Test bank",
        "swift_code": "TESTUS33",
        "amount": "9007199254740993.01",
        "coupon_rate": "5.000000000000000001",
        "period_years": "5",
        "currency": "USD",
    }
    response = client.post("/api/generate", json=payload)
    assert response.status_code == 200
    assert generated == [payload]
    assert registered == [{"ncd_id": "TEST-NCD"}]


@pytest.mark.parametrize(
    "override",
    [
        {"amount": "NaN"},
        {"amount": "Infinity"},
        {"amount": "not-money"},
        {"amount": True},
        {"amount": []},
        {"coupon_rate": "NaN"},
        {"period_years": 1.5},
        {"period_years": True},
        {"swift_code": {}},
        {"bank_name": " "},
        {"currency": []},
    ],
)
def test_creation_rejects_invalid_input_before_generation(isolated_save_app, override):
    client, namespace, events, _, saved = isolated_save_app
    generated = []
    namespace["generate_ncd_pack"] = lambda params: generated.append(params) or {
        "success": False
    }
    response = client.post(
        "/api/generate",
        json={
            "bank_name": "Test bank",
            "swift_code": "TESTUS33",
            "amount": "100.00",
            **override,
        },
    )
    assert response.status_code == 400
    assert response.get_json()["code"] == "NCD-VAL-001"
    assert generated == []
    assert saved == []
    assert events[-1][0] == "NCD.ValidationFailed"


@pytest.mark.parametrize("raw", ["[1]", '"text"', "{broken", "null"])
def test_creation_rejects_non_object_or_malformed_json(isolated_save_app, raw):
    client, _, _, _, saved = isolated_save_app
    response = client.post("/api/generate", data=raw, content_type="application/json")
    assert response.status_code == 400
    assert response.get_json()["code"] == "NCD-VAL-001"
    assert saved == []


def test_new_ncd_handlers_are_unique_and_role_protected():
    tree = ast.parse((PORTAL_DIR / "app.py").read_text(encoding="utf-8-sig"))
    for name in (
        "api_generate",
        "api_unlock_identifiers",
        "api_archive_instrument",
        "api_unit_value_archive_candidates",
    ):
        nodes = [
            node
            for node in tree.body
            if isinstance(node, ast.FunctionDef) and node.name == name
        ]
        assert len(nodes) == 1
        assert any(
            isinstance(decorator, ast.Call)
            and isinstance(decorator.func, ast.Name)
            and decorator.func.id == "require_role"
            for decorator in nodes[0].decorator_list
        )


@pytest.mark.parametrize(
    "overrides,expected_status",
    [
        ({}, 200),
        ({"amount": "2"}, 409),
        ({"currency": "EUR"}, 409),
        ({"identifiers_locked": True, "status": "CERTIFIED"}, 403),
        ({"is_archived": True}, 200),
    ],
)
def test_unit_archive_rechecks_value_and_preserves_other_rows(
    isolated_save_app, overrides, expected_status
):
    client, namespace, _, _, saved = isolated_save_app
    target = {"ncd_id": "NCD-1", "amount": "1.00", "currency": "USD", **overrides}
    other = {"ncd_id": "NCD-2", "amount": "999", "currency": "USD"}
    namespace["_load_registry"] = lambda: copy.deepcopy([target, other])
    response = client.post(
        "/api/instruments/NCD-1/archive", json={"require_unit_value": True}
    )
    assert response.status_code == expected_status
    if expected_status == 200 and not target.get("is_archived"):
        before, after, target_before, target_after = saved[0]
        assert before == [target, other]
        assert after[1] == other
        assert target_before == target
        assert target_after == {**target, "is_archived": True}
    else:
        assert saved == []


@pytest.mark.parametrize(
    "amount,currency,kind,expected",
    [
        ("1", "ZAR", "NCD", True),
        ("1.00", "USD", "CORPORATE_NCD", True),
        ("1e0", "USD", "NCD", True),
        (1, "USD", "NCD", True),
        ("1.00000000000000001", "USD", "NCD", False),
        ("0.99", "ZAR", "NCD", False),
        ("0", "USD", "NCD", False),
        ("-1", "USD", "NCD", False),
        ("1", "EUR", "NCD", False),
        ("1", "USD", "TREASURY_BILL", False),
        ("NaN", "USD", "NCD", False),
        (None, "USD", "NCD", False),
        (True, "USD", "NCD", False),
        ("Infinity", "USD", "NCD", False),
    ],
)
def test_unit_value_archive_uses_exact_amount_and_currency(
    isolated_save_app, amount, currency, kind, expected
):
    _, namespace, _, _, _ = isolated_save_app
    assert (
        namespace["_is_unit_value_ncd"](
            {"amount": amount, "currency": currency, "instrument_type": kind}
        )
        is expected
    )


def test_unlock_changes_only_selected_identifier_locks(isolated_save_app):
    from ncd_update_guard import validate_single_instrument_transition

    client, namespace, events, _, saved = isolated_save_app
    original = {
        "ncd_id": "NCD-1",
        "instrument_kore_id": "KORE-TEST-1",
        "isin": "US5949181045",
        "cusip": "594918104",
        "amount": "1.00",
        "currency": "USD",
        "identifiers_locked": True,
        "isin_immutable": True,
        "cusip_immutable": True,
        "cins_immutable": True,
    }
    other = {"ncd_id": "NCD-2", "identifiers_locked": True}
    namespace["_load_registry"] = lambda: copy.deepcopy([original, other])
    response = client.post(
        "/api/instruments/NCD-1/unlock-identifiers",
        json={
            "reason": "Operator correction request",
            "confirm": "UNLOCK IDENTIFIERS NCD-1",
        },
    )
    assert response.status_code == 200
    before, after, target_before, target = saved[0]
    assert before == [original, other]
    assert after[1] == other
    assert target_before == original
    for field in ("isin", "amount", "currency"):
        assert target[field] == original[field]
    for field in (
        "identifiers_locked",
        "isin_immutable",
        "cusip_immutable",
        "cins_immutable",
    ):
        assert target[field] is False
    validation = validate_single_instrument_transition(
        before,
        after,
        "NCD-1",
        euroclear_verifier=lambda *args: pytest.fail(
            "No custody verification should be requested"
        ),
    )
    assert validation["outcome"] == "ALLOW"
    assert any(event[0] == "INSTRUMENT_IDENTIFIERS_UNLOCKED" for event in events)


@pytest.mark.parametrize(
    "protection",
    [
        {"status": "CERTIFIED"},
        {"sovereign_certified": True},
        {"pof_euroclear_ref": "TEST-REF"},
        {"pof_clearstream_ref": "TEST-REF"},
        {"pof_custody_ref": "TEST-REF"},
        {"pof_account_ref": "TEST-REF"},
        {"include_euroclear": True},
        {"include_clearstream": True},
    ],
)
def test_unlock_preserves_protected_records(isolated_save_app, protection):
    client, namespace, _, _, saved = isolated_save_app
    namespace["_load_registry"] = lambda: [
        {"ncd_id": "NCD-1", "identifiers_locked": True, **protection}
    ]
    response = client.post(
        "/api/instruments/NCD-1/unlock-identifiers",
        json={
            "reason": "Operator correction request",
            "confirm": "UNLOCK IDENTIFIERS NCD-1",
        },
    )
    assert response.status_code in (403, 409)
    assert saved == []


@pytest.mark.parametrize(
    "payload",
    [
        None,
        [],
        {},
        {
            "reason": "Operator correction request",
            "confirm": "UNLOCK IDENTIFIERS NCD-2",
        },
    ],
)
def test_unlock_requires_selected_record_confirmation(isolated_save_app, payload):
    client, _, _, _, saved = isolated_save_app
    response = client.post("/api/instruments/NCD-1/unlock-identifiers", json=payload)
    assert response.status_code == 400
    assert saved == []


@pytest.fixture
def isolated_save_app():
    from flask import Flask, g, jsonify, request
    from services.shared.custody_registration_guard import (
        CustodyRegistrationUnverifiedError,
    )

    sys.path.insert(0, str(PORTAL_DIR))
    from ncd_update_guard import (
        ProtectedAssetBoundaryViolation,
        save_failure_contract,
        save_input_errors,
    )

    tree = ast.parse((PORTAL_DIR / "app.py").read_text(encoding="utf-8-sig"))
    names = {
        "api_generate",
        "api_update_instrument",
        "api_unlock_identifiers",
        "api_archive_instrument",
        "api_unit_value_archive_candidates",
        "_is_unit_value_ncd",
        "normalize_ncd_save_response",
        "_handle_uncaught_error",
        "_save_registry",
        "_post_edit_instrument_sync",
    }
    nodes = [
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name in names
    ]
    for node in nodes:
        node.decorator_list = []
    events = []
    audits = []
    saved = []
    app = Flask("ncd-save-isolated")
    namespace = {
        "request": request,
        "g": g,
        "jsonify": jsonify,
        "Decimal": Decimal,
        "re": re,
        "json": json,
        "uuid": uuid,
        "datetime": datetime,
        "timezone": timezone,
        "logging": logging,
        "_hashlib": hashlib,
        "_registry_lock": threading.RLock(),
        "ProtectedAssetBoundaryViolation": ProtectedAssetBoundaryViolation,
        "CustodyRegistrationUnverifiedError": CustodyRegistrationUnverifiedError,
        "save_failure_contract": save_failure_contract,
        "save_input_errors": save_input_errors,
        "_validate_swift_bic": lambda value: bool(
            re.fullmatch(r"[A-Z]{4}[A-Z]{2}[A-Z0-9]{2}([A-Z0-9]{3})?", value)
        ),
        "_load_registry": lambda: [
            copy.deepcopy(_record("NCD-1", "KORE-1", "current"))
        ],
        "_apply_locked_pack_policy": lambda record: record,
        "_sync_holder_contact_fields": lambda record: record,
        "_resolve_beneficiary_fields": lambda record: record,
        "_identifier_registry": lambda: SimpleNamespace(
            publish_public=lambda *args: None
        ),
        "_authenticated_actor": lambda: "test-user",
        "_audit_log": lambda *args: audits.append(args),
        "_publish_event": lambda *args: events.append(args),
        "_save_single_instrument_update": lambda *args, **kwargs: saved.append(args)
        or {"outcome": "ALLOW"},
    }
    exec(
        compile(ast.Module(body=nodes, type_ignores=[]), "ncd-save-slice", "exec"),
        namespace,
    )
    app.add_url_rule(
        "/api/instruments/<ncd_id>",
        "api_update_instrument",
        namespace["api_update_instrument"],
        methods=["PUT"],
    )
    app.add_url_rule(
        "/api/generate", "api_generate", namespace["api_generate"], methods=["POST"]
    )
    app.add_url_rule(
        "/api/instruments/<ncd_id>/unlock-identifiers",
        "api_unlock_identifiers",
        namespace["api_unlock_identifiers"],
        methods=["POST"],
    )
    app.add_url_rule(
        "/api/instruments/<ncd_id>/archive",
        "api_archive_instrument",
        namespace["api_archive_instrument"],
        methods=["POST"],
    )
    app.add_url_rule(
        "/api/instruments/unit-value-archive-candidates",
        "api_unit_value_archive_candidates",
        namespace["api_unit_value_archive_candidates"],
    )
    app.after_request(namespace["normalize_ncd_save_response"])
    app.register_error_handler(Exception, namespace["_handle_uncaught_error"])
    return app.test_client(), namespace, events, audits, saved


@pytest.mark.parametrize(
    "payload",
    [{"amount": 0}, {"currency": "US"}, {"isin": "changed"}, {"swift_code": "bad"}, {}],
)
def test_save_failures_have_contract_and_correlation(isolated_save_app, payload):
    client, _, events, audits, saved = isolated_save_app
    response = client.put("/api/instruments/NCD-1", json=payload)
    body = response.get_json()
    assert response.status_code == 400
    assert body["status"] == "BLOCKED"
    assert body["correlationId"] == response.headers["X-Correlation-ID"]
    assert body["code"] == "NCD-VAL-001"
    assert events[-1][0] == "NCD.ValidationFailed"
    assert audits[-1][2]["correlationId"] == body["correlationId"]
    assert saved == []


@pytest.mark.parametrize(
    "payload",
    [
        {"amount": "Infinity"},
        {"amount": "NaN"},
        {"amount": "sNaN"},
        {"deposit_amount": "Infinity"},
        {"deposit_amount": "NaN"},
        {"period_years": 1.5},
        {"period_years": True},
        {"period_years": "Infinity"},
        {"bank_jurisdiction": " "},
        {"issuer_name": ""},
        {"issuer_name": []},
        {"swift_code": {}},
        {"beneficiary_swift_code": []},
        {"currency": []},
    ],
)
def test_invalid_input_is_rejected_before_registry_access(isolated_save_app, payload):
    client, namespace, _, _, saved = isolated_save_app

    def unexpected_read():
        pytest.fail("Invalid input must not access the registry")

    namespace["_load_registry"] = unexpected_read
    response = client.put("/api/instruments/NCD-1", json=payload)
    assert response.status_code == 400
    assert response.get_json()["missing"]
    assert response.get_json()["correlationId"]
    assert saved == []


def test_pre_save_validation_reports_all_invalid_fields(isolated_save_app):
    client, _, _, _, saved = isolated_save_app
    response = client.put(
        "/api/instruments/NCD-1",
        json={"issuer_name": "", "bank_jurisdiction": " ", "amount": "NaN"},
    )
    body = response.get_json()
    assert response.status_code == 400
    assert set(body["validationResults"]) == {
        "issuer_name",
        "bank_jurisdiction",
        "amount",
    }
    assert len(body["missing"]) == 3
    assert saved == []


def test_pre_save_validation_preserves_exact_amount(isolated_save_app):
    client, _, _, _, saved = isolated_save_app
    amount = "12345678901234567890.123456789"
    response = client.put(
        "/api/instruments/NCD-1",
        json={"amount": amount, "period_years": "5", "currency": " usd "},
    )
    assert response.status_code == 200
    assert saved[0][3]["amount"] == amount
    assert saved[0][3]["period_years"] == 5
    assert saved[0][3]["currency"] == "USD"


def test_malformed_save_is_json_with_correlation(isolated_save_app):
    client, *_ = isolated_save_app
    response = client.put(
        "/api/instruments/NCD-1", data="{", content_type="application/json"
    )
    assert response.status_code == 400
    assert response.get_json()["correlationId"]


def test_guard_failure_returns_actionable_requirements(isolated_save_app):
    client, namespace, events, _, _ = isolated_save_app

    def reject(*args, **kwargs):
        raise namespace["ProtectedAssetBoundaryViolation"](
            {"fundsEvidenceLinked": False, "euroclearVerification": False}
        )

    namespace["_save_single_instrument_update"] = reject
    response = client.put("/api/instruments/NCD-1", json={"notes": "private note"})
    assert response.status_code == 409
    assert response.get_json()["missing"] == [
        "Euroclear Verification",
        "Funding Evidence",
    ]
    assert "private note" not in str(events)


def test_database_failure_is_redacted_and_audited(isolated_save_app):
    client, namespace, events, _, _ = isolated_save_app

    def reject(*args, **kwargs):
        raise RuntimeError("database password=secret")

    namespace["_save_single_instrument_update"] = reject
    response = client.put("/api/instruments/NCD-1", json={"notes": "changed"})
    assert response.status_code == 500
    assert "secret" not in response.get_data(as_text=True)
    assert events[-1][0] == "NCD.SaveFailed"
    assert events[-1][1]["exceptionType"] == "RuntimeError"


def test_save_success_preserves_existing_response(isolated_save_app):
    client, _, events, _, saved = isolated_save_app
    response = client.put("/api/instruments/NCD-1", json={"notes": "changed"})
    assert response.status_code == 200
    assert response.get_json()["success"] is True
    assert response.get_json()["status"] == "SUCCESS"
    assert events[-1][0] == "NCD.Saved"
    assert len(saved) == 1


def test_registry_save_preserves_validation_exception(isolated_save_app):
    _, namespace, _, _, _ = isolated_save_app
    duplicate = _record("NCD-1", "KORE-1", "duplicate")
    with pytest.raises(namespace["ProtectedAssetBoundaryViolation"]) as caught:
        namespace["_save_registry"]([duplicate, duplicate])
    assert caught.value.validation_results["singleRecordMatch"] is False


def test_rejected_save_never_publishes_identifier_index(isolated_save_app):
    client, namespace, _, _, _ = isolated_save_app
    published = []
    namespace["_identifier_registry"] = lambda: SimpleNamespace(
        publish_public=lambda *args: published.append(args)
    )

    def reject(*args, **kwargs):
        raise namespace["ProtectedAssetBoundaryViolation"](
            {"fundsEvidenceLinked": False}
        )

    namespace["_save_single_instrument_update"] = reject
    response = client.put("/api/instruments/NCD-1", json={"notes": "changed"})
    assert response.status_code == 409
    assert published == []


def test_identifier_index_publication_follows_commit(isolated_save_app):
    client, namespace, _, _, saved = isolated_save_app
    published = []

    def publish(*args):
        assert len(saved) == 1
        published.append(args)

    namespace["_identifier_registry"] = lambda: SimpleNamespace(publish_public=publish)
    response = client.put("/api/instruments/NCD-1", json={"notes": "changed"})
    assert response.status_code == 200
    assert len(published) == 1


def test_index_failure_reports_committed_save_without_retry(isolated_save_app):
    client, namespace, events, audits, saved = isolated_save_app

    def reject(*args):
        raise RuntimeError("private provider failure")

    namespace["_identifier_registry"] = lambda: SimpleNamespace(publish_public=reject)
    response = client.put("/api/instruments/NCD-1", json={"notes": "changed"})
    body = response.get_json()
    assert response.status_code == 200
    assert body["success"] is True
    assert body["warnings"][0]["code"] == "NCD-SYNC-001"
    assert len(saved) == 1
    assert "private provider failure" not in response.get_data(as_text=True)
    assert events[-1][0] == "NCD.SyncFailed"
    assert audits[-1][2]["correlationId"] == body["correlationId"]


@pytest.fixture
def mapping_client():
    from flask import Flask, g, jsonify, request

    sys.path.insert(0, str(ROOT / "services" / "shared"))
    sys.path.insert(0, str(PORTAL_DIR))
    from ncd_update_guard import (
        ProtectedAssetBoundaryViolation,
        assess_evidence_mapping,
        save_failure_contract,
        transition_evidence_mapping,
    )

    from korenet_auth import require_role

    tree = ast.parse((PORTAL_DIR / "app.py").read_text(encoding="utf-8-sig"))
    functions = [
        item
        for item in tree.body
        if isinstance(item, ast.FunctionDef)
        and item.name in {"api_evidence_mapping", "normalize_ncd_save_response"}
    ]
    for function in functions:
        function.decorator_list = []
    records = [
        {**_record("NCD-1", "KORE-1", "current"), "amount": "100", "currency": "USD"}
    ]
    identity = {
        "sub": "maker",
        "tenant": "c44685be-fd01-4433-a3b6-c46d3e11b82c",
        "roles": ["ncd_admin"],
        "method": "m365",
    }
    events = []

    def save(before, after, *args, **kwargs):
        assert before == records
        records[:] = copy.deepcopy(after)

    namespace = {
        "request": request,
        "g": g,
        "jsonify": jsonify,
        "uuid": uuid,
        "json": json,
        "_hashlib": hashlib,
        "datetime": datetime,
        "timezone": timezone,
        "logging": logging,
        "_registry_lock": threading.RLock(),
        "_load_registry": lambda: copy.deepcopy(records),
        "_save_single_instrument_update": save,
        "transition_evidence_mapping": transition_evidence_mapping,
        "assess_evidence_mapping": assess_evidence_mapping,
        "ProtectedAssetBoundaryViolation": ProtectedAssetBoundaryViolation,
        "save_failure_contract": save_failure_contract,
        "_authenticated_actor": lambda: identity["sub"],
        "_audit_log": lambda *args: None,
        "_publish_event": lambda *args: events.append(args),
    }
    exec(
        compile(ast.Module(body=functions, type_ignores=[]), "mapping-api", "exec"),
        namespace,
    )
    app = Flask("mapping-tests")

    @app.before_request
    def authenticate():
        g._auth_user = identity
        g._auth_method = identity["method"]

    app.add_url_rule(
        "/api/instruments/<ncd_id>/evidence-mapping",
        "api_evidence_mapping",
        require_role("admin", "superadmin", "ncd_admin")(
            namespace["api_evidence_mapping"]
        ),
        methods=["GET", "POST"],
    )
    app.after_request(namespace["normalize_ncd_save_response"])
    return app.test_client(), identity, records, events


def test_mapping_http_proposal_review_and_replay(mapping_client):
    client, identity, records, events = mapping_client
    path = "/api/instruments/NCD-1/evidence-mapping"
    headers = {"X-Requested-With": "XMLHttpRequest"}
    proposal = {
        "action": "propose",
        "expected_version": 0,
        "connector_id": "BANK",
        "provider_transaction_id": "TX-1",
        "settlement_id": "SET-1",
    }
    response = client.post(path, json=proposal, headers=headers)
    assert response.status_code == 200
    assert response.json["mapping"]["status"] == "PENDING_REVIEW"
    assert response.json["correlationId"]
    review = {"action": "approve", "expected_version": 1}
    assert client.post(path, json=review, headers=headers).status_code == 403
    identity["sub"] = "checker"
    response = client.post(path, json=review, headers=headers)
    assert response.status_code == 200
    assert records[0]["evidence_mapping"]["status"] == "APPROVED"
    assert records[0]["evidence_mapping"]["verification_status"] == "UNVERIFIED"
    assert response.json["assessment"]["reviewReadyForVerification"] is True
    assert response.json["assessment"]["providerVerification"] == "NOT_PERFORMED"
    assert client.post(path, json=review, headers=headers).status_code == 409
    assert client.get(path).json["mapping"]["version"] == 2
    assert any(event[0] == "NCD.EvidenceMappingRecorded" for event in events)


@pytest.mark.parametrize(
    "changes",
    [
        {"method": "service_key"},
        {"tenant": "foreign"},
        {"sub": ""},
        {"roles": ["service"]},
    ],
)
def test_mapping_denies_nonhuman_foreign_or_unprivileged_identity(
    mapping_client, changes
):
    client, identity, records, _ = mapping_client
    identity.update(changes)
    response = client.post(
        "/api/instruments/NCD-1/evidence-mapping",
        json={},
        headers={"X-Requested-With": "XMLHttpRequest"},
    )
    assert response.status_code == 403
    assert response.json["correlationId"]
    assert "evidence_mapping" not in records[0]


@pytest.mark.parametrize("delivery", ["accepted", "rejected", "unconfigured"])
def test_event_publisher_reports_acknowledgment_without_background_threads(
    monkeypatch, caplog, delivery
):
    from contextlib import nullcontext

    import azure.servicebus

    tree = ast.parse((PORTAL_DIR / "app.py").read_text(encoding="utf-8-sig"))
    function = next(
        item
        for item in tree.body
        if isinstance(item, ast.FunctionDef) and item.name == "_publish_event"
    )
    messages = []
    alerts = []

    def send(message, **kwargs):
        assert kwargs == {"timeout": 10}
        if delivery == "rejected":
            raise OSError("private-connection-string")
        messages.append(message)

    def sender(**kwargs):
        assert kwargs == {"topic_name": "test-topic", "socket_timeout": 5}
        return nullcontext(SimpleNamespace(send_messages=send))

    def client(connection, **kwargs):
        assert kwargs == {"retry_total": 2}
        return nullcontext(SimpleNamespace(get_topic_sender=sender))

    monkeypatch.setattr(
        azure.servicebus.ServiceBusClient, "from_connection_string", client
    )
    namespace = {
        "datetime": datetime,
        "timezone": timezone,
        "json": json,
        "uuid": uuid,
        "logging": logging,
        "_SERVICEBUS_CONN": "test-only" if delivery != "unconfigured" else "",
        "_SERVICEBUS_TOPIC": "test-topic",
        "_obs": SimpleNamespace(
            logger=SimpleNamespace(error=lambda *args, **kwargs: alerts.append(kwargs))
        ),
    }
    exec(
        compile(ast.Module(body=[function], type_ignores=[]), "ncd-event", "exec"),
        namespace,
    )
    result = namespace["_publish_event"](
        "NCD.Saved", {"correlationId": "event-test", "documents": ["excluded"]}
    )
    assert result["published"] is (delivery == "accepted")
    assert result["correlationId"] == "event-test"
    if delivery == "accepted":
        assert messages[0].correlation_id == "event-test"
        body = json.loads(str(messages[0]))
        assert body["eventType"] == body["event_type"] == "NCD.Saved"
        assert body["causationId"] == "event-test"
        assert "documents" not in body["instrument"]
        assert alerts == []
    else:
        assert alerts[0]["category"] == "infrastructure"
        assert "private-connection-string" not in caplog.text
        assert messages == []


def test_event_failure_warns_without_rejecting_committed_save(isolated_save_app):
    client, namespace, _, _, saved = isolated_save_app
    namespace["_publish_event"] = lambda *args: {"published": False}
    response = client.put("/api/instruments/NCD-1", json={"amount": "150"})
    assert response.status_code == 200
    assert response.json["success"] is True
    assert len(saved) == 1
    assert any(item["code"] == "NCD-EVENT-001" for item in response.json["warnings"])


def test_audit_failure_warns_without_misreporting_committed_save(isolated_save_app):
    client, namespace, events, _, saved = isolated_save_app
    namespace["_audit_log"] = lambda *args: {"persisted": False}
    response = client.put("/api/instruments/NCD-1", json={"amount": "150"})
    assert response.status_code == 200
    assert response.json["success"] is True
    assert len(saved) == 1
    warning = next(
        item for item in response.json["warnings"] if item["code"] == "NCD-AUDIT-001"
    )
    assert warning["correlationId"] == response.json["correlationId"]
    assert any(event[0] == "NCD.Saved" for event in events)


@pytest.mark.parametrize(
    "fail_write,routing_fails", [(False, False), (True, False), (True, True)]
)
def test_audit_writer_reports_persistence_and_sanitizes_failure(
    tmp_path, caplog, fail_write, routing_fails
):
    tree = ast.parse((PORTAL_DIR / "app.py").read_text(encoding="utf-8-sig"))
    function = next(
        item
        for item in tree.body
        if isinstance(item, ast.FunctionDef) and item.name == "_audit_log"
    )
    events = []
    alerts = []
    path = tmp_path / "audit.jsonl"

    def route_error(*args, **kwargs):
        alerts.append((args, kwargs))
        if routing_fails:
            raise OSError("private-routing-error")

    namespace = {
        "datetime": datetime,
        "timezone": timezone,
        "_hashlib": hashlib,
        "json": json,
        "os": os,
        "uuid": uuid,
        "logging": logging,
        "_AUDIT_LOG_PATH": str(path),
        "build_instrument_sovereign_envelope": lambda: {},
        "_publish_event": lambda *args: events.append(args),
        "_obs": SimpleNamespace(logger=SimpleNamespace(error=route_error)),
    }
    if fail_write:

        def broken_open(*args, **kwargs):
            raise OSError("private-file-path-and-token")

        namespace["open"] = broken_open
    exec(
        compile(ast.Module(body=[function], type_ignores=[]), "ncd-audit", "exec"),
        namespace,
    )
    result = namespace["_audit_log"](
        "NCD.Saved",
        "hashed-actor",
        {"correlationId": "audit-test", "private": "source-value"},
    )
    assert result["persisted"] is not fail_write
    if fail_write:
        assert events[0][0] == "NCD.AuditPersistenceFailed"
        assert events[0][1]["correlationId"] == "audit-test"
        assert alerts[0][1]["category"] == "infrastructure"
        assert "private-file-path" not in caplog.text + repr(events) + repr(alerts)
        assert "source-value" not in caplog.text + repr(events) + repr(alerts)
        assert "private-routing-error" not in caplog.text
        if routing_fails:
            assert "NCD.ErrorRoutingFailed" in caplog.text
    else:
        assert json.loads(path.read_text())["event"] == "NCD.Saved"
        assert events == alerts == []


@pytest.mark.parametrize("database_fails", [False, True])
def test_audit_uses_authoritative_postgres_without_file_fallback(
    tmp_path, monkeypatch, caplog, database_fails
):
    from korenet_infrastructure.persistence import ncd_dashboard_store

    tree = ast.parse((PORTAL_DIR / "app.py").read_text(encoding="utf-8-sig"))
    function = next(
        item
        for item in tree.body
        if isinstance(item, ast.FunctionDef) and item.name == "_audit_log"
    )
    records = []
    events = []
    path = tmp_path / "audit.jsonl"

    def append(record):
        if database_fails:
            raise OSError("private-database-connection")
        records.append(record)

    monkeypatch.setattr(ncd_dashboard_store, "pg_enabled", lambda: True)
    monkeypatch.setattr(ncd_dashboard_store, "append_audit", append)
    namespace = {
        "datetime": datetime,
        "timezone": timezone,
        "_hashlib": hashlib,
        "json": json,
        "os": os,
        "uuid": uuid,
        "logging": logging,
        "_AUDIT_LOG_PATH": str(path),
        "build_instrument_sovereign_envelope": lambda: {},
        "_publish_event": lambda *args: events.append(args),
    }
    exec(
        compile(ast.Module(body=[function], type_ignores=[]), "ncd-pg-audit", "exec"),
        namespace,
    )
    result = namespace["_audit_log"](
        "NCD.Saved", "hashed-actor", {"correlationId": "pg-audit-test"}
    )
    assert result["persisted"] is not database_fails
    assert not path.exists()
    if database_fails:
        assert records == []
        assert events[0][0] == "NCD.AuditPersistenceFailed"
        assert "private-database-connection" not in caplog.text + repr(events)
    else:
        assert records[0]["event"] == "NCD.Saved"
        assert records[0]["data"]["correlationId"] == "pg-audit-test"
        assert events == []


@pytest.mark.parametrize("source", ["postgres", "file", "database_error", "malformed"])
def test_audit_readers_share_authoritative_store_and_report_failures(
    tmp_path, monkeypatch, caplog, source
):
    from flask import Flask, jsonify, request

    from korenet_infrastructure.persistence import ncd_dashboard_store

    records = [
        {"event": "NCD.Saved", "data": {"ncd_id": "NCD-1"}},
        {"event": "NCD.Saved", "data": {"ncd_id": "NCD-2"}},
    ]
    path = tmp_path / "audit.jsonl"
    path.write_text(
        (
            "\n".join(json.dumps(record) for record in records)
            if source == "file"
            else "not-json"
        ),
        encoding="utf-8",
    )

    def read(*, limit):
        assert limit is None
        if source == "database_error":
            raise OSError("private-database-connection")
        return records

    monkeypatch.setattr(
        ncd_dashboard_store,
        "pg_enabled",
        lambda: source in {"postgres", "database_error"},
    )
    monkeypatch.setattr(ncd_dashboard_store, "iter_audit", read)
    tree = ast.parse((PORTAL_DIR / "app.py").read_text(encoding="utf-8-sig"))
    names = {
        "_read_audit_entries",
        "_audit_read_failure",
        "api_audit_trail",
        "api_audit_full",
        "_gather_audit_for",
    }
    functions = [
        item
        for item in tree.body
        if isinstance(item, ast.FunctionDef) and item.name in names
    ]
    app = Flask(__name__)
    events = []
    namespace = {
        "app": app,
        "jsonify": jsonify,
        "request": request,
        "os": os,
        "json": json,
        "datetime": datetime,
        "timezone": timezone,
        "uuid": uuid,
        "logging": logging,
        "_AUDIT_LOG_PATH": str(path),
        "_publish_event": lambda *args: events.append(args),
    }
    exec(
        compile(ast.Module(body=functions, type_ignores=[]), "ncd-audit-read", "exec"),
        namespace,
    )
    client = app.test_client()
    failed = source in {"database_error", "malformed"}
    for route in ("/api/audit/NCD-1", "/api/audit/full?page=2&limit=1"):
        response = client.get(route)
        assert response.status_code == (503 if failed else 200)
        if failed:
            assert response.json["code"] == "NCD-AUDIT-READ-001"
            assert (
                response.headers["X-Correlation-ID"] == response.json["correlationId"]
            )
            assert "total" not in response.json and "audit_count" not in response.json
        elif route.startswith("/api/audit/full"):
            assert response.json["total"] == 2
            assert response.json["entries"] == [records[1]]
        else:
            assert response.json["audit_trail"] == [records[0]]
    if failed:
        with pytest.raises(RuntimeError, match="Audit trail unavailable"):
            namespace["_gather_audit_for"](["NCD-1"])
        assert events[0][0] == "NCD.AuditReadFailed"
        assert "private-database-connection" not in caplog.text + repr(events)
    else:
        assert namespace["_gather_audit_for"](["NCD-1"]) == [records[0]]
    for query in ("page=0", "limit=-1", "page=invalid"):
        assert client.get("/api/audit/full?" + query).status_code == 400


@pytest.mark.parametrize("limit", [None, 2])
def test_postgres_audit_reader_preserves_default_bound_and_all_entry_mode(
    monkeypatch, limit
):
    from unittest.mock import MagicMock

    from korenet_infrastructure.persistence import ncd_dashboard_store

    connection = MagicMock()
    cursor = connection.cursor.return_value.__enter__.return_value
    cursor.fetchall.return_value = [({"event": "NCD.Saved"},)]
    monkeypatch.setattr(ncd_dashboard_store, "_connect", lambda: connection)
    monkeypatch.setattr(ncd_dashboard_store, "ensure_schema", lambda cursor: None)
    assert ncd_dashboard_store.iter_audit(limit=limit) == [{"event": "NCD.Saved"}]
    query = cursor.execute.call_args.args
    if limit is None:
        assert "ORDER BY recorded_at ASC, id ASC" in query[0]
        assert len(query) == 1
    else:
        assert "LIMIT %s" in query[0]
        assert query[1] == (2,)
    connection.close.assert_called_once()


def test_mapping_read_exposes_correlated_assessment_without_mutation(mapping_client):
    client, _, records, events = mapping_client
    before = copy.deepcopy(records)
    response = client.get("/api/instruments/NCD-1/evidence-mapping")
    assert response.status_code == 200
    assert response.headers["Cache-Control"] == "no-store"
    assert response.json["assessment"]["reviewReadyForVerification"] is False
    assert response.json["assessment"]["registryReadiness"] == "NOT_DETERMINED"
    assert response.json["correlationId"] == events[-1][1]["correlationId"]
    assert (
        events[-1][1]["evidenceAssessment"]["providerVerification"] == "NOT_PERFORMED"
    )
    assert "binding" not in events[-1][1]["evidenceAssessment"]
    assert records == before


def test_mapping_denies_cross_origin_or_missing_request_header(mapping_client):
    client, _, records, _ = mapping_client
    path = "/api/instruments/NCD-1/evidence-mapping"
    assert client.post(path, json={}).status_code == 403
    assert (
        client.post(
            path,
            json={},
            headers={
                "X-Requested-With": "XMLHttpRequest",
                "Origin": "https://foreign.invalid",
            },
        ).status_code
        == 403
    )
    assert "evidence_mapping" not in records[0]


@pytest.fixture(scope="module")
def portal_module():
    os.environ["AUTH_SESSION_SECRET"] = "test-session-secret-32-characters-minimum"
    os.environ["AUTH_BYPASS_PATHS"] = "/,/auth,/static,/health,/ready"
    os.environ["KORENET_SERVICE_SECRET"] = SERVICE_KEY
    os.environ["KORENET_NCD_PG_REGISTRY"] = "0"
    if str(PORTAL_DIR) not in sys.path:
        sys.path.insert(0, str(PORTAL_DIR))
    return load_portal_app(PORTAL_DIR, "ncd_rollback_app")


def _record(ncd_id: str, kore_id: str, notes: str) -> dict:
    return {
        "ncd_id": ncd_id,
        "instrument_kore_id": kore_id,
        "isin": "US0378331005" if ncd_id == "NCD-1" else "US5949181045",
        "cusip": "037833100" if ncd_id == "NCD-1" else "594918104",
        "cins": "",
        "include_euroclear": False,
        "status": "ACTIVE",
        "notes": notes,
    }


def test_rollback_route_restores_only_selected_record(
    portal_module, monkeypatch
) -> None:
    current = _record("NCD-1", "KORE-1", "current")
    unrelated = _record("NCD-2", "KORE-2", "untouched")
    prior = {**current, "notes": "prior"}
    captured = {}

    monkeypatch.setattr(portal_module, "_load_registry", lambda: [current, unrelated])
    monkeypatch.setattr(
        portal_module,
        "_get_instrument_revision",
        lambda ncd_id, revision_id: {
            "revision_id": revision_id,
            "ncd_id": ncd_id,
            "instrument": prior,
        },
    )
    monkeypatch.setattr(
        portal_module,
        "validate_instrument_registration",
        lambda *_args, **_kwargs: {"outcome": "ALLOW"},
    )

    def save(before, after, target_before, target_after, **kwargs):
        captured.update(
            before=before,
            after=after,
            target_before=target_before,
            target_after=target_after,
            kwargs=kwargs,
        )
        assert after[1] == unrelated
        return {"outcome": "ALLOW", "affectedRecordCount": 1}

    monkeypatch.setattr(portal_module, "_save_single_instrument_update", save)
    monkeypatch.setattr(portal_module, "_publish_event", lambda *_args, **_kwargs: None)

    response = portal_module.app.test_client().post(
        "/api/instruments/NCD-1/rollback",
        json={"revision_id": "REV-1"},
        headers=SERVICE_HEADERS,
    )

    assert response.status_code == 200
    assert response.get_json()["instrument"]["notes"] == "prior"
    assert captured["target_after"]["ncd_id"] == "NCD-1"
    assert captured["kwargs"]["allow_identifier_change"] is True


def test_rollback_route_rejects_client_snapshot(portal_module, monkeypatch) -> None:
    called = False

    def get_revision(*_args):
        nonlocal called
        called = True
        return None

    monkeypatch.setattr(portal_module, "_get_instrument_revision", get_revision)
    response = portal_module.app.test_client().post(
        "/api/instruments/NCD-1/rollback",
        json={"revision_id": "REV-1", "instrument": {"notes": "forged"}},
        headers=SERVICE_HEADERS,
    )

    assert response.status_code == 400
    assert response.get_json()["status"] == "BLOCKED"
    assert called is False


def test_rollback_route_blocks_unverified_registration(
    portal_module, monkeypatch
) -> None:
    from ncd_update_guard import ProtectedAssetBoundaryViolation

    prior = _record("NCD-1", "KORE-1", "prior")
    prior["include_euroclear"] = True
    monkeypatch.setattr(
        portal_module,
        "_get_instrument_revision",
        lambda *_args: {"revision_id": "REV-1", "instrument": prior},
    )
    monkeypatch.setattr(
        portal_module,
        "validate_instrument_registration",
        lambda *_args, **_kwargs: (_ for _ in ()).throw(
            ProtectedAssetBoundaryViolation(
                {"euroclearVerification": False, "outcome": "BLOCKED"}
            )
        ),
    )

    response = portal_module.app.test_client().post(
        "/api/instruments/NCD-1/rollback",
        json={"revision_id": "REV-1"},
        headers=SERVICE_HEADERS,
    )

    assert response.status_code == 409
    assert response.get_json()["validationResults"]["euroclearVerification"] is False


def test_rollback_requires_authorized_role(portal_module) -> None:
    response = portal_module.app.test_client().post(
        "/api/instruments/NCD-1/rollback", json={"revision_id": "REV-1"}
    )

    assert response.status_code == 401


@pytest.mark.parametrize(
    "payload",
    [
        {"amount": "not-a-number"},
        {"amount": 0},
        {"coupon_rate": 101},
        {"period_years": 0},
        {"currency": "US"},
    ],
)
def test_update_rejects_invalid_financial_terms(
    portal_module, monkeypatch, payload
) -> None:
    monkeypatch.setattr(
        portal_module,
        "_load_registry",
        lambda: [_record("NCD-1", "KORE-1", "current")],
    )

    response = portal_module.app.test_client().put(
        "/api/instruments/NCD-1", json=payload, headers=SERVICE_HEADERS
    )

    assert response.status_code == 400
