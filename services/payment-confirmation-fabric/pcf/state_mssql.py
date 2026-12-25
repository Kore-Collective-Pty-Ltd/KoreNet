"""Versioned PCF operational state; never a financial posting writer."""

from __future__ import annotations

import hashlib
import json
import os
import time
from contextlib import closing
from decimal import Decimal


class StateConflict(RuntimeError):
    pass


OPS_CASE_PREFIX = "OPS_CASE:"
OPS_CASE_KIND = "BANK_OPERATIONS"


def _connect_with_retry(connect):
    """Retry SQL login establishment only; never retry a state mutation."""
    attempts = int(os.environ.get("PCF_SQL_CONNECT_ATTEMPTS", "3"))
    last = None
    for attempt in range(max(1, attempts)):
        try:
            return connect()
        except Exception as exc:  # noqa: BLE001 - re-raised after retries
            last = exc
            if attempt + 1 < attempts:
                time.sleep(2**attempt)
    raise last


def encode(payload: dict) -> str:
    def exact(value):
        if isinstance(value, Decimal):
            return str(value)
        raise TypeError("Unsupported operational state value")

    return json.dumps(
        payload, sort_keys=True, separators=(",", ":"), default=exact, allow_nan=False
    )


class MssqlStateStore:
    def __init__(self, connect, tenant_id: str, report_error, expected_database=None):
        if not tenant_id:
            raise ValueError("PCF state tenant is required")
        self.connect = connect
        self.tenant_id = tenant_id
        self.report_error = report_error
        self.expected_database = expected_database

    def check_ready(self, connection):
        """Verify state database identity and schema on a caller-owned connection."""
        cursor = connection.cursor()
        try:
            database = cursor.execute("SELECT DB_NAME()").fetchone()
            if not database or (
                self.expected_database is not None
                and database[0] != self.expected_database
            ):
                raise RuntimeError("PCF operational state database identity mismatch")
            cursor.execute(
                "SELECT TOP (0) TenantId,Domain,RecordId,Version,Payload FROM pcf.StateRecords"
            )
            cursor.execute(
                "SELECT TOP (0) TenantId,Domain,RecordId,Version,OperationId,CorrelationId,PayloadHash,Payload FROM pcf.StateHistory"
            )
            rows = cursor.execute(
                "SELECT cc.definition "
                "FROM sys.check_constraints cc "
                "JOIN sys.tables t ON t.object_id = cc.parent_object_id "
                "JOIN sys.schemas s ON s.schema_id = t.schema_id "
                "JOIN sys.columns c ON c.object_id = t.object_id AND c.name = 'Domain' "
                "WHERE s.name = 'pcf' AND t.name = 'StateRecords' "
                "AND (cc.parent_column_id = c.column_id OR (cc.parent_column_id = 0 "
                "AND cc.name = 'CK_pcf_StateRecords_Domain')) "
                "AND cc.is_disabled = 0 AND cc.is_not_trusted = 0"
            ).fetchall()
            required = (
                "TRANSACTION_TWIN",
                "CASE_STATE",
                "PAYMENT_COVERAGE",
                "FAILED_RESPONSE_INCIDENT",
                "LEDGER_OUTBOX",
                "LEDGER_INBOX",
                "LEDGER_BALANCE_OBSERVATION",
            )
            definitions = [str(row[0]).upper() for row in rows]
            if not any(
                all(domain in definition for domain in required)
                for definition in definitions
            ):
                raise RuntimeError(
                    "pcf.StateRecords Domain constraint does not admit the required operational/outbox state domains"
                )
        finally:
            cursor.close()

    def assert_ready(self):
        with closing(self.connect()) as connection:
            self.check_ready(connection)

    def _decode(self, row):
        if len(row) != 4 or not isinstance(row[1], str) or row[1] != row[3]:
            raise RuntimeError("PCF operational state history integrity mismatch")
        if hashlib.sha256(row[1].encode()).hexdigest() != row[2]:
            raise RuntimeError("PCF operational state payload integrity mismatch")
        return row[0], json.loads(row[1])

    def load(self, domain: str, record_id: str):
        try:
            with closing(self.connect()) as connection:
                row = (
                    connection.cursor()
                    .execute(
                        "SELECT records.Version,records.Payload,history.PayloadHash,history.Payload "
                        "FROM pcf.StateRecords records LEFT JOIN pcf.StateHistory history "
                        "ON history.TenantId=records.TenantId AND history.Domain=records.Domain "
                        "AND history.RecordId=records.RecordId AND history.Version=records.Version "
                        "WHERE records.TenantId=? AND records.Domain=? AND records.RecordId=?",
                        self.tenant_id,
                        domain,
                        record_id,
                    )
                    .fetchone()
                )
                return self._decode(row) if row else None
        except Exception:
            from uuid import uuid4

            self.report_error("PCF_STATE_READ_FAILED", str(uuid4()))
            raise

    def load_operation(self, domain: str, operation_id: str, record_id: str):
        try:
            with closing(self.connect()) as connection:
                row = (
                    connection.cursor()
                    .execute(
                        "SELECT RecordId,Version,Payload,PayloadHash FROM pcf.StateHistory "
                        "WHERE TenantId=? AND Domain=? AND OperationId=?",
                        self.tenant_id,
                        domain,
                        operation_id,
                    )
                    .fetchone()
                )
                if row is None:
                    return None
                if row[0] != record_id:
                    raise StateConflict("Operation ID reused for another state record")
                return self._decode((row[1], row[2], row[3], row[2]))
        except Exception:
            from uuid import uuid4

            self.report_error("PCF_STATE_OPERATION_READ_FAILED", str(uuid4()))
            raise

    def records(self, domain: str):
        try:
            with closing(self.connect()) as connection:
                rows = (
                    connection.cursor()
                    .execute(
                        "SELECT records.Version,records.Payload,history.PayloadHash,history.Payload "
                        "FROM pcf.StateRecords records LEFT JOIN pcf.StateHistory history "
                        "ON history.TenantId=records.TenantId AND history.Domain=records.Domain "
                        "AND history.RecordId=records.RecordId AND history.Version=records.Version "
                        "WHERE records.TenantId=? AND records.Domain=? ORDER BY records.RecordId",
                        self.tenant_id,
                        domain,
                    )
                    .fetchall()
                )
                return [self._decode(row) for row in rows]
        except Exception:
            from uuid import uuid4

            self.report_error("PCF_STATE_READ_FAILED", str(uuid4()))
            raise

    def record_items(self, domain: str):
        try:
            with closing(self.connect()) as connection:
                rows = (
                    connection.cursor()
                    .execute(
                        "SELECT records.RecordId,records.Version,records.Payload,history.PayloadHash,history.Payload "
                        "FROM pcf.StateRecords records LEFT JOIN pcf.StateHistory history "
                        "ON history.TenantId=records.TenantId AND history.Domain=records.Domain "
                        "AND history.RecordId=records.RecordId AND history.Version=records.Version "
                        "WHERE records.TenantId=? AND records.Domain=? ORDER BY records.RecordId",
                        self.tenant_id,
                        domain,
                    )
                    .fetchall()
                )
                return [(row[0], *self._decode(row[1:])) for row in rows]
        except Exception:
            from uuid import uuid4

            self.report_error("PCF_STATE_READ_FAILED", str(uuid4()))
            raise

    def outbox_items(self, limit=500, now=None, domain="LEDGER_OUTBOX"):
        if domain not in ("LEDGER_OUTBOX", "LEDGER_INBOX"):
            raise ValueError("Invalid durable queue domain")
        if (
            not isinstance(limit, int)
            or isinstance(limit, bool)
            or not 1 <= limit <= 5000
        ):
            raise ValueError("Invalid outbox query limit")
        due = (
            (
                " AND COALESCE(TRY_CONVERT(float,JSON_VALUE(records.Payload,'$.nextAttemptAt')),0)<=?"
                " AND COALESCE(TRY_CONVERT(float,JSON_VALUE(records.Payload,'$.leaseUntil')),0)<=?"
            )
            if now is not None
            else ""
        )
        parameters = [limit, self.tenant_id, domain]
        if now is not None:
            parameters.extend([now, now])
        try:
            with closing(self.connect()) as connection:
                rows = (
                    connection.cursor()
                    .execute(
                        "SELECT TOP (?) records.RecordId,records.Version,records.Payload,history.PayloadHash,history.Payload "
                        "FROM pcf.StateRecords records LEFT JOIN pcf.StateHistory history "
                        "ON history.TenantId=records.TenantId AND history.Domain=records.Domain "
                        "AND history.RecordId=records.RecordId AND history.Version=records.Version "
                        "WHERE records.TenantId=? AND records.Domain=? "
                        "AND COALESCE(JSON_VALUE(records.Payload,'$.status'),'') NOT IN ('DELIVERED','DEAD_LETTERED')"
                        + due
                        + " ORDER BY TRY_CONVERT(float,JSON_VALUE(records.Payload,'$.createdAt')),records.RecordId",
                        *parameters,
                    )
                    .fetchall()
                )
                return [(row[0], *self._decode(row[1:])) for row in rows]
        except Exception:
            from uuid import uuid4

            self.report_error("PCF_OUTBOX_READ_FAILED", str(uuid4()))
            raise

    def outbox_counts(self, domain="LEDGER_OUTBOX"):
        if domain not in ("LEDGER_OUTBOX", "LEDGER_INBOX"):
            raise ValueError("Invalid durable queue domain")
        try:
            with closing(self.connect()) as connection:
                rows = (
                    connection.cursor()
                    .execute(
                        "SELECT JSON_VALUE(Payload,'$.status'),COUNT_BIG(*) FROM pcf.StateRecords "
                        "WHERE TenantId=? AND Domain=? GROUP BY JSON_VALUE(Payload,'$.status')",
                        self.tenant_id,
                        domain,
                    )
                    .fetchall()
                )
                return dict(rows)
        except Exception:
            from uuid import uuid4

            self.report_error("PCF_OUTBOX_READ_FAILED", str(uuid4()))
            raise

    def save(
        self,
        domain: str,
        record_id: str,
        payload: dict,
        *,
        expected_version: int,
        operation_id: str,
        correlation_id: str,
    ) -> int:
        allowed_domains = (
            "TRANSACTION_TWIN",
            "CASE_STATE",
            "PAYMENT_COVERAGE",
            "FAILED_RESPONSE_INCIDENT",
            "LEDGER_OUTBOX",
            "LEDGER_INBOX",
            "LEDGER_BALANCE_OBSERVATION",
        )
        if (
            domain not in allowed_domains
            or not record_id
            or not operation_id
            or not correlation_id
            or expected_version < 0
        ):
            raise ValueError("Invalid PCF state write contract")
        body = encode(payload)
        digest = hashlib.sha256(body.encode()).hexdigest()
        try:
            with closing(self.connect()) as connection:
                try:
                    cursor = connection.cursor()
                    cursor.execute(
                        "SET XACT_ABORT ON; SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;"
                    )
                    prior = cursor.execute(
                        "SELECT RecordId,PayloadHash,Version FROM pcf.StateHistory WITH (UPDLOCK,HOLDLOCK) WHERE TenantId=? AND Domain=? AND OperationId=?",
                        self.tenant_id,
                        domain,
                        operation_id,
                    ).fetchone()
                    if prior:
                        if prior[0] != record_id or prior[1] != digest:
                            raise StateConflict(
                                "Operation ID reused with different state"
                            )
                        connection.rollback()
                        return prior[2]
                    current = cursor.execute(
                        "SELECT Version FROM pcf.StateRecords WITH (UPDLOCK,HOLDLOCK) WHERE TenantId=? AND Domain=? AND RecordId=?",
                        self.tenant_id,
                        domain,
                        record_id,
                    ).fetchone()
                    if (current[0] if current else 0) != expected_version:
                        raise StateConflict("Stale PCF state version")
                    version = expected_version + 1
                    if current:
                        cursor.execute(
                            "UPDATE pcf.StateRecords SET Version=?,Payload=? WHERE TenantId=? AND Domain=? AND RecordId=? AND Version=?",
                            version,
                            body,
                            self.tenant_id,
                            domain,
                            record_id,
                            expected_version,
                        )
                        if cursor.rowcount != 1:
                            raise StateConflict(
                                "PCF state update affected an unexpected row count"
                            )
                    else:
                        cursor.execute(
                            "INSERT pcf.StateRecords (TenantId,Domain,RecordId,Version,Payload) VALUES (?,?,?,?,?)",
                            self.tenant_id,
                            domain,
                            record_id,
                            version,
                            body,
                        )
                    cursor.execute(
                        "INSERT pcf.StateHistory (TenantId,Domain,RecordId,Version,OperationId,CorrelationId,PayloadHash,Payload) VALUES (?,?,?,?,?,?,?,?)",
                        self.tenant_id,
                        domain,
                        record_id,
                        version,
                        operation_id,
                        correlation_id,
                        digest,
                        body,
                    )
                    connection.commit()
                    return version
                except Exception:
                    connection.rollback()
                    raise
        except Exception:
            self.report_error("PCF_STATE_WRITE_FAILED", correlation_id)
            raise


def from_env(report_error):
    if os.environ.get("PCF_STATE_TEST_MODE", "").strip().lower() == "true":
        raise RuntimeError(
            "PCF test-mode case storage is not permitted for production state configuration"
        )
    dsn = os.environ.get("PCF_STATE_SQL_WRITER_CONNECTION_STRING", "").strip()
    tenant = os.environ.get("PCF_STATE_TENANT_ID", "").strip()
    if not dsn or not tenant:
        raise RuntimeError(
            "PCF operational state requires a dedicated SQL writer and tenant"
        )
    from .mssql_source import _normalize_dsn, pyodbc_connect

    normalized = _normalize_dsn(dsn).replace(";ApplicationIntent=ReadOnly", "")
    database = os.environ.get("PCF_STATE_SQL_DATABASE", "KoreNetProd").strip()
    if not database:
        raise RuntimeError("PCF operational state database is required")
    return MssqlStateStore(
        lambda: _connect_with_retry(
            lambda: pyodbc_connect(normalized, normalize=False, autocommit=False)
        ),
        tenant,
        report_error,
        expected_database=database,
    )


class MssqlCaseRegister:
    def __init__(self, store):
        self.store = store

    def _restore(self, version, payload):
        from copy import deepcopy

        from .assurance import Case

        register = self

        class DurableCase(Case):
            def transition(self, to_state, *, actor, at=None, note=""):
                candidate = deepcopy(self)
                if not Case.transition(
                    candidate, to_state, actor=actor, at=at, note=note
                ):
                    return False
                register._save(candidate, self._version)
                self.__dict__.update(candidate.__dict__)
                return True

            def escalate(self, level, *, actor, at=None):
                candidate = deepcopy(self)
                Case.escalate(candidate, level, actor=actor, at=at)
                register._save(candidate, self._version)
                self.__dict__.update(candidate.__dict__)

        case = DurableCase(
            case_id=payload["caseId"],
            payment_key=payload["paymentKey"],
            protected_entity=payload["protectedEntity"],
            state=payload["state"],
            opened_at=payload["openedAt"],
            history=payload["history"],
            evidence_links=payload["evidenceLinks"],
            escalations=payload["escalations"],
        )
        case._version = version
        return case

    def _save(self, case, version):
        from uuid import uuid4

        case._version = self.store.save(
            "CASE_STATE",
            case.payment_key,
            case.as_dict(),
            expected_version=version,
            operation_id=str(uuid4()),
            correlation_id=case.payment_key,
        )

    def for_payment(self, payment_key):
        if payment_key.startswith(OPS_CASE_PREFIX):
            raise ValueError("Reserved operations case namespace")
        stored = self.store.load("CASE_STATE", payment_key)
        return self._restore(*stored) if stored else None

    def open(self, payment_key, *, protected_entity=None, actor="assurance-engine"):
        from datetime import datetime, timezone

        from .assurance import Case

        existing = self.for_payment(payment_key)
        if existing:
            if (
                protected_entity is not None
                and existing.protected_entity != protected_entity
            ):
                raise StateConflict(
                    "Case protected entity does not match existing state"
                )
            return existing
        identity = hashlib.sha256(
            (self.store.tenant_id + ":" + payment_key).encode()
        ).hexdigest()
        case = Case(
            "CASE-" + identity,
            payment_key,
            protected_entity,
            opened_at=datetime.now(timezone.utc).isoformat(),
        )
        try:
            self._save(case, 0)
        except StateConflict:
            existing = self.for_payment(payment_key)
            if existing is None:
                raise
            if (
                protected_entity is not None
                and existing.protected_entity != protected_entity
            ):
                raise StateConflict(
                    "Concurrent case protected entity does not match existing state"
                ) from None
            return existing
        return self._restore(case._version, case.as_dict())

    def all(self):
        return [
            self._restore(*row)
            for row in self.store.records("CASE_STATE")
            if row[1].get("recordKind") != OPS_CASE_KIND
        ]

    def get(self, case_id):
        return next((case for case in self.all() if case.case_id == case_id), None)


class MssqlOpsCaseRegister:
    def __init__(self, store):
        self.store = store

    def _key(self, problem_key):
        if not isinstance(problem_key, str) or not problem_key:
            raise ValueError("Operations problem key is required")
        return OPS_CASE_PREFIX + hashlib.sha256(problem_key.encode()).hexdigest()

    def _restore(self, version, payload, index):
        from copy import deepcopy

        from .opsmessaging import OpsCase

        register = self

        class DurableOpsCase(OpsCase):
            def record_reply(self, reply_state, *, at, detail=""):
                candidate = deepcopy(self)
                result = OpsCase.record_reply(
                    candidate, reply_state, at=at, detail=detail
                )
                register._save(candidate)
                self.__dict__.update(candidate.__dict__)
                return result

            def close(self, *, verified, actor, at=None):
                candidate = deepcopy(self)
                result = OpsCase.close(candidate, verified=verified, actor=actor, at=at)
                if not result:
                    return False
                register._save(candidate)
                self.__dict__.update(candidate.__dict__)
                return result

            def mark_sla(self, segment, at, *, first_only=False):
                candidate = deepcopy(self)
                OpsCase.mark_sla(candidate, segment, at, first_only=first_only)
                if candidate.sla_marks != self.sla_marks:
                    register._save(candidate)
                    self.__dict__.update(candidate.__dict__)

        if payload.get("recordKind") != OPS_CASE_KIND or not payload.get("cases"):
            raise RuntimeError("Invalid operations case state")
        data = payload["cases"][index]
        if data["problemKey"] != payload["problemKey"]:
            raise RuntimeError("Operations case problem identity mismatch")
        case = DurableOpsCase(
            case_id=data["caseId"],
            problem_key=data["problemKey"],
            bank=data["bank"],
            message_type=data["messageType"],
            destination=data["destination"],
            opened_at=data["openedAt"],
            kore_id=data["koreId"],
            uetr=data["uetr"],
            replies=deepcopy(data["replies"]),
            state=data["state"],
            sla_marks=deepcopy(data["slaMarks"]),
        )
        case._version = version
        case._payload = deepcopy(payload)
        case._index = index
        return case

    def _save(self, case):
        from copy import deepcopy
        from uuid import uuid4

        payload = deepcopy(case._payload)
        payload["cases"][case._index] = case.as_dict()
        version = self.store.save(
            "CASE_STATE",
            self._key(case.problem_key),
            payload,
            expected_version=case._version,
            operation_id=str(uuid4()),
            correlation_id=payload["correlationId"],
        )
        case._version = version
        case._payload = payload

    def open(self, problem_key, *, bank, message_type, destination, payment):
        from copy import deepcopy
        from datetime import datetime, timezone
        from uuid import uuid4

        from .opsmessaging import MESSAGE_TYPES, OPS_DESTINATIONS, OpsCase

        record_id = self._key(problem_key)
        if (
            not bank
            or message_type not in MESSAGE_TYPES
            or destination not in OPS_DESTINATIONS
        ):
            raise ValueError("Invalid operations case contract")
        stored = self.store.load("CASE_STATE", record_id)
        if stored:
            existing = self._restore(*stored, -1)
            if (existing.bank, existing.kore_id, existing.uetr) != (
                bank,
                payment.get("kore_id"),
                payment.get("uetr"),
            ):
                raise StateConflict(
                    "Operations case identity does not match existing state"
                )
            if existing.state not in ("VERIFIED_CLOSED", "CLOSED_UNRESOLVED"):
                return existing
            version = stored[0]
            payload = deepcopy(stored[1])
        else:
            version = 0
            payload = {
                "recordKind": OPS_CASE_KIND,
                "problemKey": problem_key,
                "correlationId": str(
                    payment.get("correlation_id") or payment.get("uetr") or record_id
                ),
                "cases": [],
            }
        case = OpsCase(
            "BOPS-" + uuid4().hex.upper(),
            problem_key,
            bank,
            message_type,
            destination,
            datetime.now(timezone.utc).isoformat(),
            kore_id=payment.get("kore_id"),
            uetr=payment.get("uetr"),
        )
        payload["cases"].append(case.as_dict())
        try:
            saved_version = self.store.save(
                "CASE_STATE",
                record_id,
                payload,
                expected_version=version,
                operation_id=str(uuid4()),
                correlation_id=payload["correlationId"],
            )
        except StateConflict:
            committed = self.store.load("CASE_STATE", record_id)
            if committed is None:
                raise
            existing = self._restore(*committed, -1)
            if (existing.bank, existing.kore_id, existing.uetr) != (
                bank,
                payment.get("kore_id"),
                payment.get("uetr"),
            ):
                raise StateConflict(
                    "Concurrent operations case identity mismatch"
                ) from None
            return existing
        return self._restore(saved_version, payload, len(payload["cases"]) - 1)

    def all(self):
        return [
            self._restore(version, payload, index)
            for version, payload in self.store.records("CASE_STATE")
            if payload.get("recordKind") == OPS_CASE_KIND
            for index in range(len(payload["cases"]))
        ]

    def get(self, case_id):
        return next((case for case in self.all() if case.case_id == case_id), None)


class OperationalState:
    def __init__(self):
        self._store = None
        self._cases = None
        self._ops_cases = None

    def ops_cases(self):
        if self._ops_cases is None:
            self._ops_cases = MssqlOpsCaseRegister(self.store())
        return self._ops_cases

    def store(self):
        if self._store is None:
            from .ledger_api import OUTBOX

            self._store = from_env(OUTBOX.report_infrastructure_error)
        return self._store

    def cases(self):
        if self._cases is None:
            if os.environ.get("PCF_STATE_TEST_MODE") == "true":
                from .assurance import CaseRegister

                self._cases = CaseRegister()
            else:
                self._cases = MssqlCaseRegister(self.store())
        return self._cases

    def twin_version(self, payment_key: str) -> int:
        prior = self.store().load("TRANSACTION_TWIN", payment_key)
        return prior[0] if prior else 0

    def save_twin(
        self, twin, correlation_id: str, *, expected_version: int | None = None
    ) -> int:
        from uuid import uuid4

        store = self.store()
        prior = store.load("TRANSACTION_TWIN", twin.payment_key)
        current_version = prior[0] if prior else 0
        if expected_version is not None and (
            type(expected_version) is not int or expected_version < 0
        ):
            raise ValueError("Invalid twin snapshot version")
        if expected_version is not None and expected_version != current_version:
            store.report_error("PCF_TWIN_SNAPSHOT_CONFLICT", correlation_id)
            raise StateConflict("Twin changed since evidence collection began")
        if prior and prior[1] == twin.as_dict():
            return prior[0]
        if prior and expected_version is None:
            store.report_error("PCF_TWIN_EVIDENCE_VERSION_REQUIRED", correlation_id)
            raise StateConflict(
                "Changed twin requires an evidence-collection baseline version; source ordering is unavailable"
            )
        return store.save(
            "TRANSACTION_TWIN",
            twin.payment_key,
            twin.as_dict(),
            expected_version=expected_version if expected_version is not None else 0,
            operation_id=str(uuid4()),
            correlation_id=correlation_id,
        )


STATE = OperationalState()
