"""Validated operational intake contracts; submissions never execute financial actions."""

import hashlib
import json
import re
from datetime import datetime, timezone
from decimal import Decimal
from uuid import UUID
from urllib.parse import urlsplit

from flask import g, jsonify, request, session

from admin_forms import HANDOFF
from korenet_auth import require_role


TENANT_ID = "c44685be-fd01-4433-a3b6-c46d3e11b82c"
ADMIN_ROLES = ("admin", "superadmin", "crm_admin")

VELLUMPAY_PROVIDER = {
    "id": "vellumpay",
    "name": "VellumPay",
    "website": "https://vellum.ie/vellumpay",
    "selectionSource": "owner_request",
    "connectionStatus": "NOT_CONNECTED",
    "apiBaseUrl": None,
    "custodian": None,
    "centralBankConnectionStatus": "UNVERIFIED",
    "sourceCheckedAt": "2026-09-10",
    "disclosure": "Vellum states that it does not hold client funds; licensed financial partners handle settlement.",
    "requiredEvidence": [
        "Partner API specification and sandbox access",
        "Licensed escrow custodian and jurisdiction",
        "Provisioning, custody and release-finality contracts",
        "SARB / other central-bank node authorization evidence",
        "Webhook authentication and idempotency contract",
    ],
}


def field(key, label, kind="text", options=None):
    result = {"key": key, "label": label, "kind": kind, "required": True}
    if options is not None:
        result["options"] = options
    return result


COMMON = [field("reference", "Reference"), field("reason", "Reason / instructions", "textarea")]
MONEY = [field("amount", "Amount", "amount"), field("currency", "Currency", "currency")]
TRANSFER = [
    field("sourceAccountId", "Source account ID", "uuid"),
    field("destinationId", "Verified destination ID", "uuid"),
    field("transferType", "Transfer type", "select", HANDOFF["universalTransferForms"]["supportedTransferTypes"]),
    field("channel", "Originating channel", "select", HANDOFF["universalTransferForms"]["channels"]),
    field("rail", "Payment rail"),
    *MONEY,
    field("approvalRouting", "Requested approval routing"),
]


def workflow(key, label, desk, fields, workspace, provider=None):
    result = {"key": key, "label": label, "desk": desk, "fields": [*fields, *COMMON],
              "workspace": workspace, "submissionKind": "operational_request",
              "financialExecution": False}
    if provider is not None:
        result["provider"] = provider
    return result


WORKFLOWS = [
    workflow("transfer", "Universal Transfer", "OPS", TRANSFER, "payments"),
    workflow("account", "Account Administration", "SUPPORT", [
        field("accountId", "Account ID", "uuid"),
        field("action", "Account service", "select", HANDOFF["modules"]["Accounts"]["features"]),
    ], "accounts"),
    workflow("etransfer", "ETransfer", "OPS", [*TRANSFER,
        field("service", "ETransfer service", "select", HANDOFF["modules"]["ETransfer"]["features"]),
    ], "payments"),
    workflow("cards", "Card Administration", "SUPPORT", [
        field("cardId", "Card ID", "uuid"),
        field("action", "Card service", "select", HANDOFF["modules"]["Cards"]["features"]),
    ], "cards"),
    workflow("payroll", "Payroll Request", "OPS", [
        field("payrollRunId", "Payroll run reference"),
        field("action", "Payroll service", "select", HANDOFF["modules"]["Payroll"]["features"]),
        field("evidenceId", "Approved payroll evidence ID", "uuid"),
    ], "payroll"),
    workflow("savings", "Savings Vault", "OPS", [
        field("vaultId", "Vault ID", "uuid"),
        field("action", "Savings service", "select", HANDOFF["modules"]["Vault"]["features"]),
        field("mandateId", "Customer mandate ID", "uuid"),
    ], "vaults"),
    workflow("settlement", "Settlement Request", "OPS", [
        field("transactionId", "Transaction ID", "uuid"),
        field("sourceType", "Settlement source", "select", HANDOFF["settlementEngine"]["settlementSources"]),
        field("sourceId", "Settlement source ID", "uuid"), *MONEY,
        field("approvalId", "Approval evidence ID", "uuid"),
    ], "payments"),
    workflow("escrow", "Escrow Hold / Release", "OPS", [
        field("escrowId", "Escrow account ID", "uuid"),
        field("action", "Escrow action", "select", HANDOFF["escrowSystem"]["features"]),
        field("agreementId", "Escrow agreement ID", "uuid"),
        field("conditionEvidenceId", "Release / hold condition evidence ID", "uuid"), *MONEY,
    ], "vaults", provider=VELLUMPAY_PROVIDER),
    workflow("insurance", "Insurance Claim", "OPS", [
        field("claimId", "Registered insurance claim ID", "uuid"),
        field("vaultId", "Insurance vault ID", "uuid"),
        field("policyId", "Coverage record ID", "uuid"),
        field("transactionId", "Original transaction ID", "uuid"),
        field("coverageType", "Coverage type", "select", HANDOFF["insuranceVault"]["coverageTypes"]),
        field("failureEvidenceId", "Failure evidence ID", "uuid"), *MONEY,
    ], "vaults"),
    workflow("treasury", "Treasury Vault Settlement", "TREASURY_OPS", [
        field("vaultId", "Treasury vault ID", "uuid"),
        field("destinationId", "Destination account ID", "uuid"),
        field("mandateId", "Treasury mandate ID", "uuid"), *MONEY,
    ], "treasuries"),
    workflow("nostro", "Nostro Operations", "TREASURY_OPS", [
        field("accountId", "Nostro account ID", "uuid"),
        field("action", "Nostro action", "select", [*HANDOFF["nostro"]["features"], "NostroRebalance"]),
        field("statementId", "Statement evidence ID", "uuid"), *MONEY,
    ], "nostros"),
    workflow("vostro", "Vostro Operations", "TREASURY_OPS", [
        field("accountId", "Vostro account ID", "uuid"),
        field("action", "Vostro action", "select", HANDOFF["vostro"]["features"]),
        field("statementId", "Statement evidence ID", "uuid"),
    ], "vostros"),
    workflow("recovery", "Settlement Recovery", "OPS", [
        field("transactionId", "Original transaction ID", "uuid"),
        field("action", "Recovery action", "select", HANDOFF["operationsRecovery"]["actions"]),
        field("evidenceId", "Current outcome evidence ID", "uuid"),
        field("resourceVersion", "Current resource version"),
    ], "payments"),
    workflow("force-settlement", "Force Settlement Review", "OPS", [
        field("transactionId", "Original transaction ID", "uuid"),
        field("action", "Requested action", "select", HANDOFF["forceSettlementIntegration"]["features"]),
        field("bankEvidenceId", "Bank acknowledgement / outcome evidence ID", "uuid"),
        field("resourceVersion", "Current resource version"),
    ], "payments"),
    workflow("reconciliation", "Reconciliation Exception", "OPS", [
        field("transactionId", "Transaction ID", "uuid"),
        field("statementId", "Statement evidence ID", "uuid"),
        field("exceptionId", "Exception ID", "uuid"),
        field("resolution", "Proposed resolution", "textarea"),
    ], "audit"),
    workflow("delivery", "Delivery Investigation", "OPS", [
        field("transactionId", "Transaction ID", "uuid"),
        field("bankEvidenceId", "Bank evidence ID", "uuid"),
        field("category", "Monitoring category", "select", HANDOFF["deliveryMonitoring"]["dashboardWidgets"]),
    ], "payments"),
    workflow("audit", "Audit Evidence Request", "SUPPORT", [
        field("category", "Audit scope", "select", HANDOFF["audit"]["track"]),
        field("evidenceId", "Source evidence ID", "uuid"),
    ], "audit"),
    workflow("security", "Security Review", "SUPPORT", [
        field("control", "Q.U.E.S.T control", "select", HANDOFF["security"]["controls"]),
        field("resourceId", "Resource reference"),
        field("evidenceId", "Review evidence ID", "uuid"),
    ], "users"),
    workflow("integration", "Integration / Event Routing", "SUPPORT", [
        field("channel", "Channel", "select", HANDOFF["universalTransferForms"]["channels"]),
        field("eventType", "Event contract", "select", HANDOFF["eventBus"]["events"]),
        field("changeId", "Reviewed change ID", "uuid"),
    ], "orchestration"),
    workflow("deployment", "Release Review", "SUPPORT", [
        field("sourceSha", "Reviewed source SHA", "sha"),
        field("imageDigest", "Image SHA-256 digest", "digest"),
        field("evidenceId", "Release evidence ID", "uuid"),
        field("rollbackDigest", "Prior image SHA-256 digest", "digest"),
    ], "control-center"),
]
WORKFLOW_MAP = {item["key"]: item for item in WORKFLOWS}


class RequestConflict(ValueError):
    pass


class OperationalRequestStore:
    def __init__(self, pool):
        self.pool = pool

    async def submit(self, command):
        request_id = command["idempotencyKey"]
        async with self.pool().acquire() as conn:
            async with conn.transaction():
                await conn.execute("SELECT pg_advisory_xact_lock(hashtextextended($1, 0))", "crm-admin:" + request_id)
                previous = await conn.fetchrow(
                    """SELECT cases.*, events.meta AS intake_meta FROM crm_cases cases
                       JOIN crm_case_events events ON events.case_id=cases.id
                       AND events.event_type='CREATED'
                       WHERE cases.source=$1 AND cases.correlation_id=$2""",
                    "KOREBANK_ADMIN_FORMS", request_id,
                )
                if previous:
                    meta = previous["intake_meta"]
                    saved = (json.loads(meta) if isinstance(meta, str) else meta)["request"]
                    if saved["fingerprint"] != command["fingerprint"]:
                        raise RequestConflict("Idempotency key already belongs to a different request")
                    return self.receipt(previous, replayed=True)
                case_id = UUID(request_id)
                reference = "KB-" + request_id.upper()
                description = json.dumps(command, sort_keys=True)
                row = await conn.fetchrow(
                    """INSERT INTO crm_cases
                       (id, reference, kind, desk, subject, description, category, priority,
                        status, correlation_id, source, tags, sla_due_at, created_by)
                       VALUES ($1,$2,'CASE',$3,$4,$5,$6,'MEDIUM','OPEN',$7,$8,$9,
                               NOW() + INTERVAL '24 hours',$10) RETURNING *""",
                    case_id, reference, command["desk"], command["label"], description,
                    command["workflow"], request_id, "KOREBANK_ADMIN_FORMS",
                    ["korebank", "operational-request", command["workflow"]], command["actor"],
                )
                event = {"eventId": request_id, "eventType": "crm.admin.request.submitted",
                         "tenantId": TENANT_ID, "correlationId": request_id,
                         "causationId": command["causationId"],
                         "timestampUtc": datetime.now(timezone.utc).isoformat(),
                         "workflow": command["workflow"], "fingerprint": command["fingerprint"],
                         "financialExecution": False, "request": command}
                await conn.execute(
                    """INSERT INTO crm_case_events (case_id,event_type,body,actor,meta)
                       VALUES ($1,'CREATED',$2,$3,$4::jsonb)""",
                    case_id, "Operational request submitted for human review",
                    command["actor"], json.dumps(event),
                )
                await conn.execute(
                    """INSERT INTO crm_case_events (case_id,event_type,body,actor,meta)
                       VALUES ($1,'NOTIFICATION_PENDING',$2,$3,$4::jsonb)""",
                    case_id, "EventBus and Teams delivery pending", command["actor"],
                    json.dumps(event),
                )
                return self.receipt(row, replayed=False)

    @staticmethod
    def receipt(row, replayed=False):
        return {"requestId": str(row["id"]), "reference": row["reference"],
                "status": row["status"], "desk": row["desk"],
                "correlationId": row["correlation_id"], "financialExecution": False,
                "replayed": replayed, "notificationStatus": "pending_or_unverified"}

    async def listing(self):
        async with self.pool().acquire() as conn:
            rows = await conn.fetch(
                """SELECT id,reference,status,desk,correlation_id,subject,created_at
                   FROM crm_cases WHERE source=$1 ORDER BY created_at DESC LIMIT 100""",
                "KOREBANK_ADMIN_FORMS",
            )
        return {"requests": [{**self.receipt(row), "subject": row["subject"],
                              "createdAt": row["created_at"].isoformat()} for row in rows],
                "limit": 100}

    async def lookup(self, workflow_key, field_key, query):
        async with self.pool().acquire() as conn:
            rows = await conn.fetch(
                """SELECT DISTINCT event.meta->'request'->'values'->>$1 AS id,
                          cases.reference AS label
                   FROM crm_case_events AS event
                   JOIN crm_cases AS cases ON cases.id=event.case_id
                   WHERE cases.source='KOREBANK_ADMIN_FORMS'
                     AND event.event_type='CREATED'
                     AND event.meta->'request'->>'tenantId'=$2
                     AND event.meta->'request'->>'workflow'=$3
                     AND COALESCE(event.meta->'request'->'values'->>$1, '')<>''
                     AND (strpos(lower(event.meta->'request'->'values'->>$1),lower($4))>0
                          OR strpos(lower(cases.reference),lower($4))>0)
                   ORDER BY label,id LIMIT 30""",
                field_key, TENANT_ID, workflow_key, query,
            )
        return {"results": [dict(row) for row in rows], "limit": 30,
                "source": "prior_request_references", "verified": False}

    async def detail(self, request_id):
        async with self.pool().acquire() as conn:
            row = await conn.fetchrow("SELECT * FROM crm_cases WHERE id=$1 AND source=$2",
                                      UUID(request_id), "KOREBANK_ADMIN_FORMS")
            if not row:
                return None
            events = await conn.fetch(
                """SELECT event_type,body,meta,created_at FROM crm_case_events
                   WHERE case_id=$1 ORDER BY created_at ASC,id ASC""", UUID(request_id),
            )
        timeline = [{"eventType": event["event_type"], "body": event["body"],
                            "meta": json.loads(event["meta"]) if isinstance(event["meta"], str) else event["meta"],
                    "timestampUtc": event["created_at"].isoformat()} for event in events]
        intake = next(event["meta"]["request"] for event in timeline if event["eventType"] == "CREATED")
        return {**self.receipt(row), "request": intake, "events": timeline}

    async def record_notifications(self, request_id, report):
        async with self.pool().acquire() as conn:
            await conn.execute(
                """INSERT INTO crm_case_events (case_id,event_type,body,actor,meta)
                   VALUES ($1,'NOTIFICATION_RESULT',$2,'crm-admin-forms',$3::jsonb)""",
                UUID(request_id), "Notification delivery attempt recorded", json.dumps(report),
            )

    async def prepare_banking_review(self, request_id, actor, email):
        detail = await self.detail(request_id)
        if detail is None:
            raise ValueError("Operational request not found")
        command = detail["request"]
        if command["workflow"] != "transfer":
            raise ValueError("This workflow does not use the bank transfer review adapter")
        if command["actor"] != actor or command.get("originatorEmail") != email:
            raise PermissionError("Only the original authenticated human may submit this review")
        if detail["status"] != "OPEN":
            raise RequestConflict("Case is no longer open for review dispatch")
        values = command["values"]
        async with self.pool().acquire() as conn:
            beneficiary = await conn.fetchrow(
                """SELECT id,name,account_number,COALESCE(swift_code,bic) AS bic,currency
                   FROM crm_beneficiaries WHERE id=$1 AND tenant_id=$2
                     AND status='ACTIVE' AND screening_status='CLEAR'""",
                UUID(values["destinationId"]), TENANT_ID,
            )
        if not beneficiary or not beneficiary["account_number"] or not beneficiary["name"]:
            raise ValueError("Active, tenant-scoped, screened beneficiary with bank details required")
        if beneficiary["currency"] != values["currency"]:
            raise ValueError("Beneficiary currency does not match the transfer")
        return {"source_account_id": str(UUID(values["sourceAccountId"])),
                "beneficiary": beneficiary["account_number"], "beneficiary_name": beneficiary["name"],
                "swift_bic": beneficiary["bic"], "amount": values["amount"],
                "currency": values["currency"], "rail": values["rail"],
                "reference": detail["reference"], "originator_email": email}

    async def claim_banking_review(self, request_id, actor):
        async with self.pool().acquire() as conn:
            async with conn.transaction():
                await conn.execute("SELECT pg_advisory_xact_lock(hashtextextended($1, 0))", "crm-review:" + request_id)
                records = await conn.fetch(
                    """SELECT event_type,meta FROM crm_case_events WHERE case_id=$1
                       AND event_type IN ('BANKING_REVIEW_STARTED','BANKING_REVIEW_CREATED')
                       ORDER BY created_at ASC,id ASC""", UUID(request_id),
                )
                for record in records:
                    if record["event_type"] == "BANKING_REVIEW_CREATED":
                        meta = record["meta"]
                        return json.loads(meta) if isinstance(meta, str) else meta
                if records:
                    raise RequestConflict("Review dispatch already attempted; reconcile the upstream outcome before retrying")
                await conn.execute(
                    """INSERT INTO crm_case_events (case_id,event_type,body,actor,meta)
                       VALUES ($1,'BANKING_REVIEW_STARTED',$2,$3,$4::jsonb)""",
                    UUID(request_id), "Human banking review dispatch started", actor,
                    json.dumps({"correlationId": request_id, "financialExecution": False}),
                )
        return None

    async def record_banking_review(self, request_id, actor, result):
        async with self.pool().acquire() as conn:
            await conn.execute(
                """INSERT INTO crm_case_events (case_id,event_type,body,actor,meta)
                   VALUES ($1,'BANKING_REVIEW_CREATED',$2,$3,$4::jsonb)""",
                UUID(request_id), "Banking maker-checker review created", actor, json.dumps(result),
            )

    async def prepare_insurance_assessment(self, request_id, actor):
        detail = await self.detail(request_id)
        if detail is None:
            raise ValueError("Operational request not found")
        command = detail["request"]
        if command["workflow"] != "insurance":
            raise ValueError("Insurance record checks require an insurance request")
        if command["actor"] != actor or command["tenantId"] != TENANT_ID:
            raise PermissionError("Only the original submitting operator may assess these records")
        values = command["values"]
        if not values.get("claimId"):
            raise ValueError("A registered claim ID is required; this older request has none")
        return {"tenantId": command["tenantId"], "claimId": values["claimId"],
                "coverageId": values["policyId"], "evidenceId": values["failureEvidenceId"],
                "amount": values["amount"], "currency": values["currency"]}

    async def record_insurance_assessment(self, request_id, actor, result):
        async with self.pool().acquire() as conn:
            await conn.execute(
                """INSERT INTO crm_case_events (case_id,event_type,body,actor,meta)
                   VALUES ($1,'INSURANCE_RECORDS_ASSESSED',$2,$3,$4::jsonb)""",
                UUID(request_id), "Insurance record checks; coverage and reimbursement remain unverified",
                actor, json.dumps(result),
            )


def validate_submission(body, actor, originator_email=None):
    if not isinstance(body, dict) or set(body) != {"workflow", "values", "idempotencyKey"}:
        raise ValueError("workflow, values and idempotencyKey are required")
    key = body["workflow"]
    if not isinstance(key, str) or key not in WORKFLOW_MAP:
        raise ValueError("Unknown operational workflow")
    try:
        request_id = str(UUID(body["idempotencyKey"]))
    except (ValueError, TypeError, AttributeError):
        raise ValueError("idempotencyKey must be a UUID") from None
    values = body["values"]
    schema = WORKFLOW_MAP[key]
    if not isinstance(values, dict) or set(values) != {item["key"] for item in schema["fields"]}:
        raise ValueError("Fields do not match the operational form")
    for item in schema["fields"]:
        value = values[item["key"]]
        if not isinstance(value, str) or not value.strip() or len(value) > 2000:
            raise ValueError(f"{item['label']} requires bounded text")
        kind = item["kind"]
        if kind == "select" and value not in item["options"]:
            raise ValueError(f"Unsupported {item['label']}")
        if kind == "uuid":
            try:
                UUID(value)
            except ValueError:
                raise ValueError(f"{item['label']} must be a UUID reference") from None
        if kind == "amount" and (
            not re.fullmatch(r"[0-9]{1,28}(?:\.[0-9]{1,18})?", value)
            or Decimal(value) <= 0
        ):
            raise ValueError("Amount must be positive exact decimal text")
        if kind == "currency" and not re.fullmatch(r"[A-Z]{3}", value):
            raise ValueError("Currency must be a three-letter uppercase code")
        if kind == "sha" and not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", value):
            raise ValueError("Source SHA must be a full lowercase commit hash")
        if kind == "digest" and not re.fullmatch(r"sha256:[0-9a-f]{64}", value):
            raise ValueError("Image digest must be an immutable SHA-256 digest")
    canonical = {"workflow": key, "values": values, "actor": actor, "tenantId": TENANT_ID}
    if originator_email:
        canonical["originatorEmail"] = originator_email.strip().lower()
    fingerprint = hashlib.sha256(json.dumps(canonical, sort_keys=True).encode()).hexdigest()
    return {**canonical, "idempotencyKey": request_id, "fingerprint": fingerprint,
            "desk": schema["desk"], "label": schema["label"],
            "correlationId": request_id, "causationId": request_id,
            "financialExecution": False}


def register_operational_forms(app, submit, listing, detail, notify=None, review=None, insurance=None, lookup=None):
    @app.before_request
    def operational_scope():
        if not request.path.startswith(("/api/admin-forms/requests", "/api/admin-forms/operations", "/api/admin-forms/lookups")):
            return None
        user = getattr(g, "_auth_user", None) or session.get("user") or {}
        if user.get("tid", TENANT_ID) != TENANT_ID or user.get("tenantId", TENANT_ID) != TENANT_ID:
            return jsonify({"error": "Tenant scope mismatch"}), 403
        if request.method == "POST" and request.headers.get("Origin"):
            try:
                origin = urlsplit(request.headers["Origin"])
            except ValueError:
                return jsonify({"error": "Invalid origin"}), 403
            if origin.netloc != request.host or origin.scheme not in ("http", "https"):
                return jsonify({"error": "Cross-origin submission rejected"}), 403
        return None

    @app.after_request
    def operational_cache_policy(response):
        if request.path.startswith(("/api/admin-forms/requests", "/api/admin-forms/operations", "/api/admin-forms/lookups")):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/api/admin-forms/operations")
    @require_role(*ADMIN_ROLES)
    def operation_catalogue():
        routes = {rule.rule for rule in app.url_map.iter_rules() if "GET" in rule.methods}
        integrations = [
            {"label": label, "path": path, "registered": path in routes}
            for label, path in [
                ("Ecosystem topology", "/api/ecosystem/topology"),
                ("Service and agent directory", "/api/ecosystem/surfaces"),
                ("Orchestration processes", "/api/control-panel/processes"),
                ("Service desk", "/api/cases"),
                ("Payment monitoring", "/api/payments"),
                ("Nostro liquidity", "/api/nostros"),
                ("Vostro reconciliation", "/api/vostros"),
            ]
        ]
        response = jsonify({"workflows": WORKFLOWS, "submissionKind": "operational_request",
                            "integrations": integrations})
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.get("/api/admin-forms/lookups")
    @require_role(*ADMIN_ROLES)
    def operation_lookup():
        workflow_key = request.args.get("workflow", "")
        field_key = request.args.get("field", "")
        query = request.args.get("q", "").strip()
        schema = WORKFLOW_MAP.get(workflow_key)
        if not schema or not any(item["key"] == field_key and
                                 (item["kind"] == "uuid" or field_key.endswith("Id"))
                                 for item in schema["fields"]) or len(query) > 200:
            return jsonify({"error": "Invalid lookup field or query"}), 400
        if lookup is None:
            return jsonify({"error": "Reference search unavailable"}), 503
        return lookup(workflow_key, field_key, query)

    @app.post("/api/admin-forms/requests")
    @require_role(*ADMIN_ROLES)
    def operation_submit():
        if not request.is_json:
            return jsonify({"error": "JSON required"}), 415
        if (request.content_length or 0) > 65536:
            return jsonify({"error": "Request exceeds 64 KiB"}), 413
        user = getattr(g, "_auth_user", None) or session.get("user") or {}
        actor = user.get("oid") or user.get("email") or user.get("upn")
        if not actor:
            return jsonify({"error": "Authenticated actor ID required"}), 403
        try:
            command = validate_submission(request.get_json(silent=True), actor,
                                          user.get("email") or user.get("upn"))
        except ValueError as exc:
            return jsonify({"error": str(exc)}), 400
        return submit(command)

    @app.get("/api/admin-forms/requests")
    @require_role(*ADMIN_ROLES)
    def operation_list():
        return listing()

    @app.get("/api/admin-forms/requests/<uuid:request_id>")
    @require_role(*ADMIN_ROLES)
    def operation_detail(request_id):
        return detail(str(request_id))

    @app.post("/api/admin-forms/requests/<uuid:request_id>/notifications")
    @require_role(*ADMIN_ROLES)
    def operation_notify(request_id):
        if not request.is_json:
            return jsonify({"error": "JSON required"}), 415
        if notify is None:
            return jsonify({"error": "Notification adapter unavailable"}), 503
        return notify(str(request_id))

    @app.post("/api/admin-forms/requests/<uuid:request_id>/banking-review")
    @require_role(*ADMIN_ROLES)
    def operation_review(request_id):
        if not request.is_json:
            return jsonify({"error": "JSON required"}), 415
        if review is None:
            return jsonify({"error": "Banking review adapter unavailable"}), 503
        user = getattr(g, "_auth_user", None) or session.get("user") or {}
        actor = user.get("oid") or user.get("email") or user.get("upn")
        email = user.get("email") or user.get("upn")
        if not actor or not isinstance(email, str) or "@" not in email:
            return jsonify({"error": "Authenticated human email required"}), 403
        return review(str(request_id), actor, email.strip().lower())

    @app.post("/api/admin-forms/requests/<uuid:request_id>/insurance-assessment")
    @require_role(*ADMIN_ROLES)
    def operation_insurance_assessment(request_id):
        if not request.is_json:
            return jsonify({"error": "JSON required"}), 415
        if insurance is None:
            return jsonify({"error": "Insurance evidence adapter unavailable"}), 503
        user = getattr(g, "_auth_user", None) or session.get("user") or {}
        actor = user.get("oid") or user.get("email") or user.get("upn")
        if not actor:
            return jsonify({"error": "Authenticated operator identity required"}), 403
        return insurance(str(request_id), actor)