import ast
import asyncio
import importlib.util
import json
import logging
import os
import re
import sys
import types
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import pytest
import requests
from flask import Flask, g, jsonify

ROOT = Path(__file__).parents[1] / "services/crm-portal"
sys.path.insert(0, str(ROOT))
SPEC = importlib.util.spec_from_file_location(
    "crm_operational_forms", ROOT / "operational_forms.py"
)
module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(module)
REVIEW_SPEC = importlib.util.spec_from_file_location(
    "crm_banking_review", ROOT / "banking_review.py"
)
review_module = importlib.util.module_from_spec(REVIEW_SPEC)
REVIEW_SPEC.loader.exec_module(review_module)


def payload(key="transfer"):
    values = {}
    for item in module.WORKFLOW_MAP[key]["fields"]:
        values[item["key"]] = {
            "uuid": str(uuid4()),
            "amount": "12345678901234567890.01",
            "currency": "ZAR",
            "sha": "a" * 40,
            "digest": "sha256:" + "b" * 64,
        }.get(item["kind"], item.get("options", ["Reviewed request"])[0])
    return {"workflow": key, "values": values, "idempotencyKey": str(uuid4())}


@pytest.mark.parametrize("key", list(module.WORKFLOW_MAP))
def test_every_operational_form_validates(key):
    body = payload(key)
    command = module.validate_submission(body, "test-actor")
    assert command["values"] == body["values"]
    assert command["financialExecution"] is False
    assert command["tenantId"] == module.TENANT_ID


def test_vellumpay_selection_is_not_a_provisioning_contract():
    app = Flask(__name__)
    app.secret_key = "test-only"

    @app.before_request
    def identity():
        g._auth_user = {"roles": ["admin"], "email": "fixture@example.test"}

    module.register_operational_forms(
        app, lambda command: ({}, 201), lambda: {}, lambda key: {}
    )
    response = app.test_client().get("/api/admin-forms/operations")
    assert response.status_code == 200
    workflows = response.get_json()["workflows"]
    escrow = next(item for item in workflows if item["key"] == "escrow")
    provider = escrow["provider"]
    assert provider["name"] == "VellumPay"
    assert provider["website"] == "https://vellum.ie/vellumpay"
    assert provider["apiBaseUrl"] is None and provider["custodian"] is None
    assert provider["connectionStatus"] == "NOT_CONNECTED"
    assert provider["centralBankConnectionStatus"] == "UNVERIFIED"
    assert escrow["financialExecution"] is False
    assert all("provider" not in item for item in workflows if item["key"] != "escrow")
    assert not any("vellum" in rule.rule.lower() for rule in app.url_map.iter_rules())


def test_client_cannot_inject_provider_execution_configuration():
    body = payload("escrow")
    body["values"]["apiBaseUrl"] = "https://vellum.ie"
    with pytest.raises(ValueError):
        module.validate_submission(body, "actor")


@pytest.mark.parametrize(
    "amount", [0, 1.25, "0", "-1", "NaN", "Infinity", "1e3", "0.000", "1,000"]
)
def test_invalid_amounts_rejected(amount):
    body = payload()
    body["values"]["amount"] = amount
    with pytest.raises(ValueError):
        module.validate_submission(body, "actor")


def test_actor_and_payload_bound_fingerprint():
    body = payload()
    command = module.validate_submission(body, "actor")
    assert command["values"]["amount"] == "12345678901234567890.01"
    assert command == module.validate_submission(body, "actor")
    assert (
        command["fingerprint"]
        != module.validate_submission(body, "other")["fingerprint"]
    )
    body["values"]["amount"] = "2.01"
    assert (
        command["fingerprint"]
        != module.validate_submission(body, "actor")["fingerprint"]
    )


@pytest.mark.parametrize(
    "role,status", [(None, 401), ("m365_user", 403), ("service", 403), ("admin", 201)]
)
def test_submission_authorized_before_persistence(role, status):
    app = Flask(__name__)
    app.secret_key = "test-only"
    recorded = []

    @app.before_request
    def identity():
        if role:
            g._auth_user = {"roles": [role], "email": "fixture@example.test"}

    def submit(command):
        recorded.append(command)
        return {"status": "OPEN"}, 201

    module.register_operational_forms(app, submit, lambda: {}, lambda key: {})
    response = app.test_client().post("/api/admin-forms/requests", json=payload())
    assert response.status_code == status
    assert bool(recorded) == (status == 201)


def test_lookup_modal_keyboard_and_draft_wiring():
    template = (ROOT / "templates/operational_forms.html").read_text(encoding="utf-8")
    draft = (ROOT / "templates/admin_forms.html").read_text(encoding="utf-8")
    assert "dialog.showModal(); query.focus(); search();" in template
    assert "event.key === 'Escape'" in template
    assert "event.stopPropagation(); closeLookup();" in template
    assert "if (cleanedUp) return;" in template
    assert "if (dialog.open) dialog.close();\n      cleanupLookup();" in template
    assert "trigger?.isConnected" in template
    assert "field.kind === 'uuid' || field.key.endsWith('Id')" in template
    assert "input.dispatchEvent(new Event('input', {bubbles:true}))" in template
    assert "key === 'SourceAccount' || key === 'Destination'" in draft
    assert "operationalForms.openLookup" in draft


def test_unknown_fields_and_actions_rejected():
    body = payload("recovery")
    body["values"]["action"] = "ExecuteWithoutApproval"
    with pytest.raises(ValueError):
        module.validate_submission(body, "actor")


@pytest.mark.parametrize(
    "role,tenant,status",
    [
        (None, module.TENANT_ID, 401),
        ("m365_user", module.TENANT_ID, 403),
        ("admin", "other-tenant", 403),
        ("admin", module.TENANT_ID, 200),
    ],
)
def test_reference_lookup_authorization(role, tenant, status):
    app = Flask(__name__)
    app.secret_key = "test-only"
    calls = []

    @app.before_request
    def identity():
        if role:
            g._auth_user = {"roles": [role], "tid": tenant}

    def lookup(*args):
        calls.append(args)
        return {"results": []}

    module.register_operational_forms(
        app, lambda command: {}, lambda: {}, lambda key: {}, lookup=lookup
    )
    response = app.test_client().get(
        "/api/admin-forms/lookups?workflow=transfer&field=sourceAccountId&q=REF"
    )
    assert response.status_code == status
    assert response.headers["Cache-Control"] == "no-store"
    assert calls == ([("transfer", "sourceAccountId", "REF")] if status == 200 else [])


@pytest.mark.parametrize(
    "workflow_key,field_key,query",
    [
        ("unknown", "vaultId", ""),
        ("transfer", "amount", ""),
        ("transfer", "sourceAccountId", "x" * 201),
        ("insurance", "sourceAccountId", ""),
        ("transfer", "id'; DROP TABLE crm_cases;--", ""),
    ],
)
def test_reference_lookup_rejects_invalid_query(workflow_key, field_key, query):
    app = Flask(__name__)
    app.secret_key = "test-only"

    @app.before_request
    def identity():
        g._auth_user = {"roles": ["admin"]}

    def unexpected(*args):
        raise AssertionError("Invalid search reached persistence")

    module.register_operational_forms(
        app, unexpected, unexpected, unexpected, lookup=unexpected
    )
    response = app.test_client().get(
        "/api/admin-forms/lookups",
        query_string={
            "workflow": workflow_key,
            "field": field_key,
            "q": query,
        },
    )
    assert response.status_code == 400


class FakeTransaction:
    def __init__(self, connection):
        self.connection = connection

    async def __aenter__(self):
        self.snapshot = (dict(self.connection.rows), list(self.connection.events))
        self.connection.in_transaction = True

    async def __aexit__(self, error_type, error, trace):
        self.connection.in_transaction = False
        if error_type:
            self.connection.rows, self.connection.events = self.snapshot


class FakeConnection:
    def __init__(self):
        self.rows = {}
        self.events = []
        self.in_transaction = False
        self.fail_event = False
        self.locks = []

    async def __aenter__(self):
        return self

    async def __aexit__(self, *args):
        pass

    def acquire(self):
        return self

    def transaction(self):
        return FakeTransaction(self)

    async def execute(self, sql, *args):
        if "pg_advisory_xact_lock" in sql:
            assert self.in_transaction
            self.locks.append(args[0])
        elif "INSERT INTO crm_case_events" in sql:
            assert self.in_transaction
            if self.fail_event:
                raise RuntimeError("test audit persistence failure")
            self.events.append(args)
            if "'CREATED'" in sql:
                self.rows[str(args[0])]["intake_meta"] = args[-1]
        else:
            raise AssertionError(sql)

    async def fetchrow(self, sql, *args):
        assert self.in_transaction
        if sql.startswith("SELECT cases.*"):
            assert args[0] == "KOREBANK_ADMIN_FORMS"
            return self.rows.get(args[1])
        assert "INSERT INTO crm_cases" in sql
        row = dict(
            zip(
                [
                    "id",
                    "reference",
                    "desk",
                    "subject",
                    "description",
                    "category",
                    "correlation_id",
                    "source",
                    "tags",
                    "created_by",
                ],
                args,
            )
        )
        row.update(status="OPEN", created_at=datetime.now(timezone.utc))
        self.rows[row["correlation_id"]] = row
        return row


def test_reference_lookup_uses_original_tenant_scoped_records():
    identifier = str(uuid4())

    class LookupConnection(FakeConnection):
        async def fetch(self, sql, *args):
            assert args == (
                "sourceAccountId",
                module.TENANT_ID,
                "transfer",
                "%' OR true--",
            )
            assert "event.event_type='CREATED'" in sql
            assert "event.meta->'request'->>'tenantId'=$2" in sql
            assert "event.meta->'request'->>'workflow'=$3" in sql
            assert "LIMIT 30" in sql and "strpos(" in sql
            assert args[-1] not in sql
            return [{"id": identifier, "label": "CASE-TEST"}]

    store = module.OperationalRequestStore(lambda: LookupConnection())
    result = asyncio.run(store.lookup("transfer", "sourceAccountId", "%' OR true--"))
    assert result == {
        "results": [{"id": identifier, "label": "CASE-TEST"}],
        "limit": 30,
        "source": "prior_request_references",
        "verified": False,
    }


def test_store_replay_is_durable_and_rejects_changed_payload():
    connection = FakeConnection()
    command = module.validate_submission(payload(), "actor")
    store = module.OperationalRequestStore(lambda: connection)
    receipt = asyncio.run(store.submit(command))
    connection.rows[command["idempotencyKey"]][
        "description"
    ] = "Edited case description"
    restarted = module.OperationalRequestStore(lambda: connection)
    replay = asyncio.run(restarted.submit(command))
    assert receipt["requestId"] == replay["requestId"]
    assert not receipt["replayed"] and replay["replayed"]
    assert len(connection.rows) == 1 and len(connection.events) == 2
    assert (
        json.loads(connection.events[0][-1])["eventType"]
        == "crm.admin.request.submitted"
    )
    assert connection.locks == ["crm-admin:" + command["idempotencyKey"]] * 2
    with pytest.raises(module.RequestConflict):
        asyncio.run(store.submit({**command, "fingerprint": "different"}))
    assert len(connection.rows) == 1


def test_store_rolls_back_request_when_audit_write_fails():
    connection = FakeConnection()
    connection.fail_event = True
    store = module.OperationalRequestStore(lambda: connection)
    with pytest.raises(RuntimeError):
        asyncio.run(store.submit(module.validate_submission(payload(), "actor")))
    assert not connection.rows and not connection.events


@pytest.mark.parametrize(
    "tenant,origin,status",
    [
        (module.TENANT_ID, "http://localhost", 201),
        ("other-tenant", "http://localhost", 403),
        (module.TENANT_ID, "https://untrusted.example", 403),
        (module.TENANT_ID, "http://[", 403),
    ],
)
def test_tenant_and_origin_scope(tenant, origin, status):
    app = Flask(__name__)
    app.secret_key = "test-only"

    @app.before_request
    def identity():
        g._auth_user = {
            "roles": ["admin"],
            "email": "fixture@example.test",
            "tid": tenant,
        }

    module.register_operational_forms(
        app, lambda command: ({"status": "OPEN"}, 201), lambda: {}, lambda key: {}
    )
    response = app.test_client().post(
        "/api/admin-forms/requests", json=payload(), headers={"Origin": origin}
    )
    assert response.status_code == status
    assert response.headers["Cache-Control"] == "no-store"


def load_notification_adapter(namespace):
    tree = ast.parse((ROOT / "app.py").read_text(encoding="utf-8"))
    functions = [
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "_admin_request_notify"
    ]
    exec(
        compile(
            ast.Module(body=functions, type_ignores=[]),
            "crm-notification-adapter",
            "exec",
        ),
        namespace,
    )
    return namespace["_admin_request_notify"]


@pytest.mark.parametrize(
    "prior,bus_status,teams_fail,expected_bus,expected_teams",
    [
        ({}, "delivered", False, "delivered", "delivered"),
        ({}, "failed", False, "failed", "delivered"),
        ({}, "delivered", True, "delivered", "failed"),
        (
            {"eventBus": "delivered", "teams": "delivered"},
            "failed",
            True,
            "delivered",
            "delivered",
        ),
    ],
)
def test_notification_retry_and_partial_delivery(
    monkeypatch, prior, bus_status, teams_fail, expected_bus, expected_teams
):
    request_id = str(uuid4())
    recorded = []
    published = []
    posted = []
    monkeypatch.setenv("CRM_CASE_TEAMS_WEBHOOK", "https://fixture.invalid/teams")

    async def detail(key):
        return {
            "reference": "TEST-REFERENCE",
            "desk": "OPS",
            "request": {"workflow": "escrow"},
            "events": (
                [{"eventType": "NOTIFICATION_RESULT", "meta": prior}] if prior else []
            ),
        }

    async def record(key, report):
        recorded.append(report)

    def publish(event, subject, **kwargs):
        published.append((event, subject, kwargs))
        return bus_status

    def post(*args, **kwargs):
        posted.append(kwargs)
        if teams_fail:
            raise requests.RequestException("fixture delivery failure")
        return types.SimpleNamespace(raise_for_status=lambda: None)

    namespace = {
        "run_async": asyncio.run,
        "_admin_request_store": types.SimpleNamespace(
            detail=detail, record_notifications=record
        ),
        "_publish_case_eventbus": publish,
        "os": os,
        "datetime": datetime,
        "timezone": timezone,
        "json": json,
        "jsonify": jsonify,
        "log": logging.getLogger("test"),
        "requests": types.SimpleNamespace(
            post=post, RequestException=requests.RequestException
        ),
        "_admin_request_failure": lambda code, key: (_ for _ in ()).throw(
            AssertionError(code)
        ),
    }
    adapter = load_notification_adapter(namespace)
    app = Flask(__name__)
    with app.test_request_context():
        report = adapter(request_id).get_json()
    assert report["eventBus"] == expected_bus
    assert report["teams"] == expected_teams
    assert recorded == [report]
    if prior:
        assert not published and not posted
    else:
        assert published[0][0]["eventId"] == request_id
        assert published[0][2]["identity_only"] is True
        assert "values" not in published[0][0]


def test_operational_registration_and_sql_schema_compatibility():
    source = (ROOT / "app.py").read_text(encoding="utf-8")
    ast.parse(source)
    assert re.search(
        r"register_operational_forms\(\s*app,\s*_admin_request_submit", source
    )
    schema = (ROOT / "migrations" / "001_main_sqlserver.sql").read_text(
        encoding="utf-8"
    )
    cases = schema.split("CREATE TABLE crm.[crm_cases] (", 1)[1].split(");", 1)[0]
    for column in ("correlation_id", "source", "tags", "sla_due_at", "created_by"):
        assert re.search(rf"^\s*{column} ", cases, re.MULTILINE)
    template = (ROOT / "templates/operational_forms.html").read_text(encoding="utf-8")
    assert "api('/admin-forms/requests'" in template
    assert "idempotencyKey:draft.key" in template
    assert "Number(" not in template and "parseFloat(" not in template


def test_review_client_signs_exact_payload_and_disables_redirects():
    calls = []
    correlation = str(uuid4())
    source_id = str(uuid4())
    result = {
        "requestId": str(uuid4()),
        "sourceAccountId": source_id,
        "status": "pending_checker",
        "financialExecution": False,
        "requiredApprovalCount": 1,
        "requiredApproverRoles": ["CHECKER"],
    }

    def transport(method, url, **kwargs):
        calls.append((method, url, kwargs))
        return types.SimpleNamespace(status_code=200, json=lambda: result)

    client = review_module.BankingReviewClient(
        types.SimpleNamespace(request=transport),
        {
            "KORENET_API_URL": "https://fixture.invalid",
            "LICK_HMAC_KEY": "test-signing-key",
            "BANKING_INTERNAL_TOKEN": "test-token",
        },
    )
    amount = "12345678901234567890.01"
    receipt = client.create(
        {"source_account_id": source_id, "amount": amount}, correlation
    )
    assert receipt["requestId"] == result["requestId"]
    method, url, sent = calls[0]
    assert method == "POST" and url.endswith("/api/banking/transfers")
    assert json.loads(sent["data"])["amount"] == amount
    assert sent["headers"]["X-Correlation-ID"] == correlation
    assert len(sent["headers"]["x-lick-sig"]) == 64
    assert sent["allow_redirects"] is False


@pytest.mark.parametrize(
    "result",
    [
        {},
        {"version": 1},
        {"version": 2, "sourceAccountValidation": False, "financialExecution": False},
        {"version": 2, "sourceAccountValidation": True, "financialExecution": True},
    ],
)
def test_review_contract_refuses_incompatible_api(result):
    client = review_module.BankingReviewClient()
    client.request = lambda *args: result
    with pytest.raises(review_module.ReviewUnavailable):
        client.check_contract(str(uuid4()))


def test_review_client_rejects_missing_auth_before_network():
    client = review_module.BankingReviewClient(
        types.SimpleNamespace(request=lambda *args: pytest.fail("network called")), {}
    )
    with pytest.raises(review_module.ReviewUnavailable):
        client.check_contract(str(uuid4()))


@pytest.mark.parametrize(
    "override",
    [
        {"financialExecution": True},
        {"sourceAccountId": "wrong"},
        {"requiredApprovalCount": True},
        {"requiredApproverRoles": []},
        {"status": "Completed"},
        {"requestId": ""},
    ],
)
def test_review_receipt_rejects_unattested_results(override):
    source_id = str(uuid4())
    result = {
        "requestId": str(uuid4()),
        "sourceAccountId": source_id,
        "financialExecution": False,
        "status": "pending_checker",
        "requiredApprovalCount": 1,
        "requiredApproverRoles": ["CHECKER"],
        **override,
    }
    client = review_module.BankingReviewClient()
    client.request = lambda *args: result
    with pytest.raises(review_module.ReviewUnavailable):
        client.create({"source_account_id": source_id}, str(uuid4()))


@pytest.mark.parametrize("changed_actor", [True, False])
def test_review_preparation_binds_original_human(changed_actor):
    store = module.OperationalRequestStore(
        lambda: pytest.fail("database accessed before identity check")
    )

    async def detail(key):
        return {
            "status": "OPEN",
            "request": {
                "workflow": "transfer",
                "actor": "original",
                "originatorEmail": "maker@example.test",
            },
        }

    store.detail = detail
    with pytest.raises(PermissionError):
        asyncio.run(
            store.prepare_banking_review(
                str(uuid4()),
                "other" if changed_actor else "original",
                "maker@example.test" if changed_actor else "other@example.test",
            )
        )


def test_review_claim_never_repeats_uncertain_dispatch():
    class ClaimConnection(FakeConnection):
        async def fetch(self, sql, *args):
            return [{"event_type": "BANKING_REVIEW_STARTED", "meta": {}}]

    connection = ClaimConnection()
    store = module.OperationalRequestStore(lambda: connection)
    with pytest.raises(module.RequestConflict):
        asyncio.run(store.claim_banking_review(str(uuid4()), "actor"))
    assert not connection.events


@pytest.mark.parametrize("replayed", [False, True])
def test_real_review_callback_claims_before_dispatch_and_records_receipt(replayed):
    order = []
    receipt = {
        "requestId": str(uuid4()),
        "requiredApprovalCount": 2,
        "financialExecution": False,
    }

    async def prepare(*args):
        order.append("prepare")
        return {"amount": "5.01", "source_account_id": str(uuid4())}

    async def claim(*args):
        order.append("claim")
        return receipt if replayed else None

    async def record(*args):
        order.append("record")
        assert args[-1] == receipt

    def check(*args):
        order.append("contract")

    def create(*args):
        order.append("create")
        return receipt

    tree = ast.parse((ROOT / "app.py").read_text(encoding="utf-8"))
    callback = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "_admin_banking_review"
    )
    namespace = {
        "run_async": asyncio.run,
        "jsonify": jsonify,
        "RequestConflict": module.RequestConflict,
        "_admin_request_store": types.SimpleNamespace(
            prepare_banking_review=prepare,
            claim_banking_review=claim,
            record_banking_review=record,
        ),
        "_banking_review_client": types.SimpleNamespace(
            check_contract=check, create=create
        ),
        "_publish_case_eventbus": lambda *args, **kwargs: order.append("event"),
        "_admin_request_failure": lambda *args: pytest.fail("unexpected failure"),
    }
    exec(
        compile(
            ast.Module(body=[callback], type_ignores=[]), "crm-review-callback", "exec"
        ),
        namespace,
    )
    app = Flask(__name__)
    with app.test_request_context():
        result = namespace["_admin_banking_review"](
            str(uuid4()), "actor", "maker@example.test"
        )
    if replayed:
        assert order == ["prepare", "contract", "claim"]
        assert result.get_json()["replayed"] is True
    else:
        assert order == ["prepare", "contract", "claim", "create", "record", "event"]
        assert result[1] == 201


def test_source_aware_banking_contract_is_wired_through_api():
    repo = ROOT.parents[1]
    controller = (
        repo / "KoreNet.API/Controllers/CoreLedgerAccountsController.BankingBff.cs"
    ).read_text(encoding="utf-8")
    service = (repo / "KoreNet.API/Services/ApprovalWorkflowService.cs").read_text(
        encoding="utf-8"
    )
    assert 'HttpGet("api/banking/transfer-review/contract")' in controller
    assert "SourceAccountId = sourceAccountId" in controller
    assert "source_account_not_authorized" in controller
    assert "lower(linked_by) = @originator" in controller
    assert "sourceAccountId = request.SourceAccountId" in service


def insurance_assessment_fixture():
    request = {
        "claimId": str(uuid4()),
        "coverageId": str(uuid4()),
        "amount": "10.01",
        "currency": "ZAR",
    }
    codes = [
        "claim_coverage_match",
        "amount_matches_claim",
        "currency_matches_records",
        "coverage_active",
        "fund_active",
        "event_within_coverage",
        "within_entity_limit",
        "within_event_limit",
        "within_aggregate_ceiling",
        "within_recorded_available_fund",
        "evidence_document_linked",
        "source_hashes_present",
        "claim_open_for_review",
    ]
    result = {
        **request,
        "fundId": str(uuid4()),
        "financialExecution": False,
        "coverageVerified": False,
        "asOfUtc": "2026-09-10T12:00:00Z",
        "status": "RECORD_CHECKS_PASSED",
        "checks": [{"code": code, "passed": True} for code in codes],
        "unverifiedRequirements": ["Human approval", "Reimbursement finality"],
    }
    return request, result


def test_insurance_assessment_preserves_exact_values_and_discrepancies():
    request, result = insurance_assessment_fixture()
    result["checks"][0]["passed"] = False
    result["status"] = "RECORD_DISCREPANCIES"
    client = review_module.BankingReviewClient()
    client.request = lambda *args: result
    assert client.assess_insurance(request, str(uuid4())) == result


@pytest.mark.parametrize(
    "failure",
    ["claim", "amount", "coverage", "execution", "checks", "status", "timezone"],
)
def test_insurance_assessment_rejects_wrong_or_fabricated_results(failure):
    request, result = insurance_assessment_fixture()
    if failure == "claim":
        result["claimId"] = str(uuid4())
    if failure == "amount":
        result["amount"] = 10.01
    if failure == "coverage":
        result["coverageVerified"] = True
    if failure == "execution":
        result["financialExecution"] = True
    if failure == "checks":
        result["checks"].pop()
    if failure == "status":
        result["status"] = "CLAIM_PROCESSED"
    if failure == "timezone":
        result["asOfUtc"] = "2026-09-10T12:00:00"
    client = review_module.BankingReviewClient()
    client.request = lambda *args: result
    with pytest.raises(review_module.ReviewUnavailable):
        client.assess_insurance(request, str(uuid4()))


def test_insurance_prepare_uses_stored_tenant_and_original_operator():
    store = module.OperationalRequestStore(
        lambda: pytest.fail("Unexpected database access")
    )
    command = module.validate_submission(payload("insurance"), "original")

    async def detail(key):
        return {"request": command}

    store.detail = detail
    request_id = str(uuid4())
    assessed = asyncio.run(store.prepare_insurance_assessment(request_id, "original"))
    assert assessed["tenantId"] == module.TENANT_ID
    assert assessed["claimId"] == command["values"]["claimId"]
    assert assessed["coverageId"] == command["values"]["policyId"]
    with pytest.raises(PermissionError):
        asyncio.run(store.prepare_insurance_assessment(request_id, "other"))


def test_real_insurance_callback_records_assessment_before_event():
    order = []
    request, result = insurance_assessment_fixture()

    async def prepare(*args):
        order.append("prepare")
        return request

    async def record(*args):
        order.append("record")
        assert args[-1] == result

    def assess(*args):
        order.append("assess")
        return result

    tree = ast.parse((ROOT / "app.py").read_text(encoding="utf-8"))
    callback = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef)
        and node.name == "_admin_insurance_assessment"
    )
    namespace = {
        "run_async": asyncio.run,
        "jsonify": jsonify,
        "datetime": datetime,
        "timezone": timezone,
        "uuid": types.SimpleNamespace(uuid4=uuid4),
        "_admin_request_store": types.SimpleNamespace(
            prepare_insurance_assessment=prepare, record_insurance_assessment=record
        ),
        "_banking_review_client": types.SimpleNamespace(assess_insurance=assess),
        "_publish_case_eventbus": lambda *args, **kwargs: order.append("event"),
        "_admin_request_failure": lambda *args: pytest.fail("unexpected failure"),
    }
    exec(
        compile(
            ast.Module(body=[callback], type_ignores=[]), "insurance-callback", "exec"
        ),
        namespace,
    )
    with Flask(__name__).test_request_context():
        response = namespace["_admin_insurance_assessment"](str(uuid4()), "original")
    assert response.get_json() == result
    assert order == ["prepare", "assess", "record", "event"]
    body = payload()
    body["values"]["status"] = "Completed"
    with pytest.raises(ValueError):
        module.validate_submission(body, "actor")
