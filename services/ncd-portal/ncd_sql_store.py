"""Tenant-scoped SQL Server persistence for NCD, with no startup DDL or import."""

import hashlib
import json
import os
from contextlib import contextmanager
from decimal import Decimal
from uuid import UUID, uuid4


def encode(document):
    def exact(value):
        if isinstance(value, Decimal):
            if not value.is_finite():
                raise ValueError("NCD decimal values must be finite")
            return str(value)
        raise TypeError("Unsupported NCD persistence value")

    return json.dumps(
        document, sort_keys=True, separators=(",", ":"), default=exact, allow_nan=False
    )


class NcdSqlStore:
    def __init__(self, connect, tenant):
        self.connect = connect
        self.tenant = str(UUID(tenant))

    @contextmanager
    def transaction(self):
        connection = self.connect()
        try:
            cursor = connection.cursor()
            cursor.execute(
                "SET XACT_ABORT ON; SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;"
            )
            yield cursor
            connection.commit()
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def records(self, collection):
        with self.transaction() as cursor:
            rows = cursor.execute(
                "SELECT Payload FROM ncd.Documents WHERE TenantId=? AND Collection=? ORDER BY Position,RecordId",
                self.tenant,
                collection,
            ).fetchall()
            return [json.loads(row[0]) for row in rows]

    def get(self, collection, identity):
        with self.transaction() as cursor:
            row = cursor.execute(
                "SELECT Payload FROM ncd.Documents WHERE TenantId=? AND Collection=? AND RecordId=?",
                self.tenant,
                collection,
                identity,
            ).fetchone()
            return json.loads(row[0]) if row else None

    def change(
        self,
        collection,
        identity,
        document,
        *,
        expected=None,
        operation="UPDATE",
        position=0,
        revision_id=None,
        actor="system",
        revision_operation=None,
    ):
        if not identity or operation not in ("INSERT", "UPDATE", "DELETE"):
            raise ValueError("NCD identity and supported operation required")
        for field in ("tenant_id", "tenantId"):
            if (
                document.get(field) is not None
                and str(UUID(str(document[field]))) != self.tenant
            ):
                raise ValueError("NCD SQL tenant mismatch")
        body = encode(document)
        revision = revision_id or str(uuid4())
        correlation = document.get("correlationId") or revision
        with self.transaction() as cursor:
            previous = cursor.execute(
                "SELECT Payload,Version FROM ncd.Documents WITH (UPDLOCK,HOLDLOCK) WHERE TenantId=? AND Collection=? AND RecordId=?",
                self.tenant,
                collection,
                identity,
            ).fetchone()
            if operation == "INSERT":
                if previous:
                    raise RuntimeError(
                        "Protected Asset Boundary Violation: identifier collision"
                    )
            elif (
                not previous
                or expected is None
                or json.loads(previous[0]) != json.loads(encode(expected))
            ):
                raise RuntimeError(
                    "Protected Asset Boundary Violation: selected instrument changed concurrently"
                )
            version = previous[1] + 1 if previous else 1
            if collection == "dashboard":
                if document.get("ncd_id") != identity or not document.get(
                    "instrument_kore_id"
                ):
                    raise ValueError("NCD ID and original KoreID required")
                if expected and any(
                    document.get(field) != expected.get(field)
                    for field in ("ncd_id", "instrument_kore_id")
                ):
                    raise ValueError("NCD identity cannot change")
                for field in ("instrument_kore_id", "isin", "cusip", "cins", "uetr"):
                    value = document.get(field)
                    if value:
                        collision = cursor.execute(
                            "SELECT RecordId FROM ncd.Identifiers WITH (UPDLOCK,HOLDLOCK) WHERE TenantId=? AND Kind=? AND Value=? AND RecordId<>?",
                            self.tenant,
                            field,
                            str(value),
                            identity,
                        ).fetchone()
                        if collision:
                            raise RuntimeError(
                                "Protected Asset Boundary Violation: identifier collision"
                            )
                cursor.execute(
                    "DELETE FROM ncd.Identifiers WHERE TenantId=? AND RecordId=?",
                    self.tenant,
                    identity,
                )
                if operation != "DELETE":
                    for field in (
                        "instrument_kore_id",
                        "isin",
                        "cusip",
                        "cins",
                        "uetr",
                    ):
                        if document.get(field):
                            cursor.execute(
                                "INSERT ncd.Identifiers (TenantId,Kind,Value,RecordId) VALUES (?,?,?,?)",
                                self.tenant,
                                field,
                                str(document[field]),
                                identity,
                            )
            if operation == "DELETE":
                cursor.execute(
                    "DELETE FROM ncd.Documents WHERE TenantId=? AND Collection=? AND RecordId=?",
                    self.tenant,
                    collection,
                    identity,
                )
            elif previous:
                cursor.execute(
                    "UPDATE ncd.Documents SET Payload=?,Version=? WHERE TenantId=? AND Collection=? AND RecordId=? AND Version=?",
                    body,
                    version,
                    self.tenant,
                    collection,
                    identity,
                    previous[1],
                )
            else:
                cursor.execute(
                    "INSERT ncd.Documents (TenantId,Collection,RecordId,Payload,Version,Position) VALUES (?,?,?,?,?,?)",
                    self.tenant,
                    collection,
                    identity,
                    body,
                    version,
                    position,
                )
            if cursor.rowcount != 1:
                raise RuntimeError("NCD change affected an unexpected row count")
            cursor.execute(
                "INSERT ncd.Revisions (TenantId,Collection,RecordId,RevisionId,Version,Operation,Actor,PreviousPayload,Payload,CorrelationId) VALUES (?,?,?,?,?,?,?,?,?,?)",
                self.tenant,
                collection,
                identity,
                revision,
                version,
                revision_operation or operation,
                actor,
                previous[0] if previous else None,
                body,
                correlation,
            )
            if collection == "dashboard":
                from korenet_infrastructure.persistence import ncd_event_outbox

                if (
                    ncd_event_outbox.enabled()
                    and ncd_event_outbox.tenant_id() != self.tenant
                ):
                    raise ValueError("NCD outbox tenant mismatch")
                ncd_event_outbox.stage_change(cursor, operation, document)
        return 1

    def load_registry(self):
        return self.records("dashboard")

    def reconcile_registry(self, source):
        def index(records):
            result = {}
            for record in records:
                identity = record.get("ncd_id")
                if not identity or identity in result:
                    raise ValueError("Missing or duplicate original NCD identity")
                result[identity] = encode(record)
            return result

        original = index(source)
        target = index(self.load_registry())
        return {
            "matched": original == target,
            "missing": sorted(original.keys() - target.keys()),
            "extra": sorted(target.keys() - original.keys()),
            "changed": sorted(
                identity
                for identity in original.keys() & target.keys()
                if original[identity] != target[identity]
            ),
        }

    def restore_revision(self, ncd_id, revision_id, *, expected_instrument, actor):
        revision = self.get_instrument_revision(ncd_id, revision_id)
        if revision is None:
            raise ValueError("Original NCD revision is unavailable")
        return self.update_instrument(
            revision["instrument"],
            expected_instrument=expected_instrument,
            expected_ncd_id=ncd_id,
            expected_kore_id=expected_instrument["instrument_kore_id"],
            expected_isin=expected_instrument.get("isin", ""),
            actor=actor,
        )

    def save_registry(self, instruments):
        raise RuntimeError(
            "SQL bulk replacement is forbidden; use reconciled import into an empty target"
        )

    def insert_instrument(self, instrument, *, position):
        return self.change(
            "dashboard",
            instrument.get("ncd_id"),
            instrument,
            operation="INSERT",
            position=position,
        )

    def update_instrument(
        self,
        instrument,
        *,
        expected_instrument,
        expected_ncd_id,
        expected_kore_id,
        expected_isin,
        revision_id="",
        operation="UPDATE_INSTRUMENT",
        actor="system",
    ):
        if (
            expected_instrument.get("ncd_id") != expected_ncd_id
            or expected_instrument.get("instrument_kore_id", "") != expected_kore_id
            or expected_instrument.get("isin", "") != expected_isin
        ):
            raise ValueError(
                "Protected Asset Boundary Violation: expected identity mismatch"
            )
        return self.change(
            "dashboard",
            expected_ncd_id,
            instrument,
            expected=expected_instrument,
            revision_id=revision_id or None,
            actor=actor,
            revision_operation=operation,
        )

    def delete_instrument(
        self, *, expected_instrument, expected_ncd_id, expected_kore_id, expected_isin
    ):
        if (
            expected_instrument.get("ncd_id") != expected_ncd_id
            or expected_instrument.get("instrument_kore_id", "") != expected_kore_id
            or expected_instrument.get("isin", "") != expected_isin
        ):
            raise ValueError(
                "Protected Asset Boundary Violation: expected identity mismatch"
            )
        return self.change(
            "dashboard",
            expected_ncd_id,
            expected_instrument,
            expected=expected_instrument,
            operation="DELETE",
        )

    def list_instrument_revisions(self, ncd_id, *, limit=100):
        with self.transaction() as cursor:
            rows = cursor.execute(
                "SELECT TOP (?) RevisionId,Operation,Actor,CONVERT(varchar(40),RecordedAt,127),PreviousPayload FROM ncd.Revisions WHERE TenantId=? AND Collection='dashboard' AND RecordId=? AND PreviousPayload IS NOT NULL ORDER BY Version DESC",
                max(1, min(int(limit), 500)),
                self.tenant,
                ncd_id,
            ).fetchall()
            return [
                dict(
                    revision_id=row[0],
                    operation=row[1],
                    actor=row[2],
                    recorded_at=str(row[3]),
                    instrument=json.loads(row[4]),
                )
                for row in rows
            ]

    def get_instrument_revision(self, ncd_id, revision_id):
        with self.transaction() as cursor:
            row = cursor.execute(
                "SELECT RevisionId,Operation,Actor,CONVERT(varchar(40),RecordedAt,127),PreviousPayload FROM ncd.Revisions WHERE TenantId=? AND Collection='dashboard' AND RecordId=? AND RevisionId=?",
                self.tenant,
                ncd_id,
                revision_id,
            ).fetchone()
            return (
                dict(
                    revision_id=row[0],
                    operation=row[1],
                    actor=row[2],
                    recorded_at=str(row[3]),
                    instrument=json.loads(row[4]),
                )
                if row and row[4]
                else None
            )

    def load_global_isin_registry(self):
        return self.get("global", "global_isin_registry")

    def save_global_isin_registry(self, payload, *, expected_payload=None):
        current = self.load_global_isin_registry()
        return self.change(
            "global",
            "global_isin_registry",
            payload,
            expected=current if expected_payload is None else expected_payload,
            operation="INSERT" if current is None else "UPDATE",
        )

    def append_audit(self, record):
        identity = record.get("audit_id") or record.get("id") or str(uuid4())
        with self.transaction() as cursor:
            row = cursor.execute(
                "SELECT COALESCE(MAX(Position),-1) FROM ncd.Documents WITH (UPDLOCK,HOLDLOCK) WHERE TenantId=? AND Collection='audit'",
                self.tenant,
            ).fetchone()
            position = row[0] + 1
            cursor.execute(
                "INSERT ncd.Documents (TenantId,Collection,RecordId,Payload,Version,Position) VALUES (?,'audit',?,?,1,?)",
                self.tenant,
                identity,
                encode(record),
                position,
            )
            return 1

    def iter_audit(self, limit=1000):
        with self.transaction() as cursor:
            if limit is None:
                rows = cursor.execute(
                    "SELECT Payload FROM ncd.Documents WHERE TenantId=? AND Collection='audit' ORDER BY Position DESC",
                    self.tenant,
                ).fetchall()
            else:
                rows = cursor.execute(
                    "SELECT TOP (?) Payload FROM ncd.Documents WHERE TenantId=? AND Collection='audit' ORDER BY Position DESC",
                    max(1, int(limit)),
                    self.tenant,
                ).fetchall()
            return [json.loads(row[0]) for row in rows]


def configured():
    return bool(os.environ.get("NCD_SQL_WRITER_CONNECTION_STRING", "").strip())


def from_env():
    dsn = os.environ.get("NCD_SQL_WRITER_CONNECTION_STRING", "").strip()
    if not dsn:
        raise RuntimeError(
            "NCD requires a dedicated SQL writer; file/Postgres fallback is forbidden"
        )
    from korenet_infrastructure.persistence.sync_ledger_schema import (
        parse_sql_connect_kwargs,
        pyodbc_connect,
    )

    # Prefer token auth via the shared connector: the Entra token is cached
    # process-wide, so each connect skips the driver-side AAD handshake that
    # intermittently blows the login timeout (HYT00). The raw DSN (driver-side
    # service-principal auth) remains as the fallback candidate.
    kwargs = parse_sql_connect_kwargs(dsn)
    token_dsn = ";".join(
        (
            f"Server=tcp:{kwargs.get('host', '')},{kwargs.get('port') or '1433'}",
            f"Database={kwargs.get('database', '')}",
            "Encrypt=yes",
        )
    )
    attempts = max(1, int(os.environ.get("NCD_SQL_CONNECT_ATTEMPTS", "3")))

    def connect():
        last = None
        for _ in range(attempts):
            for candidate in (token_dsn, dsn):
                try:
                    return pyodbc_connect(candidate, timeout=30)
                except Exception as exc:
                    last = exc
        raise last

    return NcdSqlStore(connect, os.environ["NCD_EVENT_TENANT_ID"])
