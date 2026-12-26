"""Service tests: capture -> persist -> idempotency; gpi fail-closed."""

from __future__ import annotations

import json
import logging

import pytest
from ici import events, service
from ici.config import Settings
from ici.models import AckSource, payload_hash
from ici.parsers import ParseError
from ici.service import (
    capture_gpi,
    capture_message,
    capture_statement,
    capture_system_ack,
)

from .conftest import CAMT054_SAMPLE, MT910_SAMPLE
from .test_ack_formats import MT012_SAMPLE, MT019_SAMPLE

UETR = "8280f2a7-90b7-4a52-ae41-afe56f2b1d3f"


class SqlCursor:
    def __init__(self, rows=(), fail_on=None):
        self.rows = iter(rows)
        self.calls = []
        self.fail_on = fail_on

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def execute(self, sql, params=()):
        self.calls.append((sql, params))
        if self.fail_on and self.fail_on in sql:
            raise RuntimeError("offline database failure")
        assert sql.count("?") == len(params)
        return self

    def fetchone(self):
        return next(self.rows, None)

    def fetchall(self):
        return next(self.rows, [])

    def close(self):
        pass


class SqlConnection:
    def __init__(self, cursor):
        self.test_cursor = cursor
        self.commits = self.rollbacks = self.closes = 0

    def cursor(self):
        return self.test_cursor

    def execute(self, sql):
        assert sql == "SET XACT_ABORT ON"

    def commit(self):
        self.commits += 1

    def rollback(self):
        self.rollbacks += 1

    def close(self):
        self.closes += 1


@pytest.fixture
def sql_store(monkeypatch):
    import sys
    from types import SimpleNamespace

    from ici.store import SqlServerStore

    opened = []
    connections = []

    def connect(connection_string, **kwargs):
        opened.append((connection_string, kwargs))
        return connections[-1]

    monkeypatch.setitem(sys.modules, "pyodbc", SimpleNamespace(connect=connect))
    store = SqlServerStore(
        Settings(
            sql_connection_string="offline-test-driver",
            tenant_id="11111111-1111-1111-1111-111111111111",
        )
    )
    return store, connections, opened


def test_sql_confirmation_exact_and_atomic(sql_store):
    from ici.models import BankRole, InwardConfirmation

    store, connections, opened = sql_store
    cursor = SqlCursor(rows=[("ARMED",), None])
    conn = SqlConnection(cursor)
    connections.append(conn)
    conf = InwardConfirmation(
        UETR,
        "bank-ref",
        AckSource.MT910,
        amount="000123.4500",
        raw_payload="signed source",
        raw_payload_hash=payload_hash("signed source"),
    )
    assert store.upsert(conf, correlation_id="offline-correlation") is True
    insert = next(
        params
        for sql, params in cursor.calls
        if sql.startswith("INSERT INTO settlement.inward_confirmations")
    )
    assert insert[0] == store._tenant_id
    assert insert[7] == BankRole.UNKNOWN.value
    assert insert[8] == "000123.4500"
    assert insert[10] is None
    assert cursor.calls[-1][1][-1] == "offline-correlation"
    assert (conn.commits, conn.rollbacks, conn.closes) == (1, 0, 1)
    assert opened[0][1] == {"timeout": 15, "autocommit": False}


@pytest.mark.parametrize("conflict", [False, True])
def test_sql_duplicate_or_conflicting_replay(sql_store, conflict):
    from ici.models import InwardConfirmation

    store, connections, _ = sql_store
    conf = InwardConfirmation(UETR, "bank-ref", AckSource.MT910)
    fingerprint = "different" if conflict else store._fingerprint(conf)
    cursor = SqlCursor(rows=[("ARMED",), (fingerprint,)])
    conn = SqlConnection(cursor)
    connections.append(conn)
    if conflict:
        with pytest.raises(ValueError, match="Conflicting"):
            store.upsert(conf)
        assert (conn.commits, conn.rollbacks) == (0, 1)
    else:
        assert store.upsert(conf) is False
        assert cursor.calls[-1][1][1] == "confirmation_duplicate"
        assert (conn.commits, conn.rollbacks) == (1, 0)
    assert conn.closes == 1
    assert not any(
        sql.startswith("INSERT INTO settlement.inward_confirmations")
        for sql, _ in cursor.calls
    )
    assert "UPDLOCK,HOLDLOCK" in cursor.calls[1][0]


@pytest.mark.parametrize(
    "fail_on", ["inward_statement_entries", "inward_evidence_audit"]
)
def test_sql_statement_rolls_back_header_entries_and_audit(sql_store, fail_on):
    from ici.models import InwardStatement, StatementEntry

    store, connections, _ = sql_store
    cursor = SqlCursor(rows=[None, (42,)], fail_on=fail_on)
    conn = SqlConnection(cursor)
    connections.append(conn)
    stmt = InwardStatement(
        "stmt-ref", "acct", AckSource.MT940, entries=(StatementEntry(amount="1.2300"),)
    )
    with pytest.raises(RuntimeError, match="offline database failure"):
        store.upsert_statement(stmt)
    assert (conn.commits, conn.rollbacks, conn.closes) == (0, 1, 1)


def test_sql_hash_mismatch_never_connects(sql_store):
    from ici.models import InwardConfirmation

    store, _, opened = sql_store
    with pytest.raises(ValueError, match="hash mismatch"):
        store.upsert(
            InwardConfirmation(
                UETR,
                "bank-ref",
                AckSource.MT910,
                raw_payload="changed",
                raw_payload_hash="wrong",
            )
        )
    assert opened == []


def test_sql_statement_commits_entries_and_audit(sql_store):
    from dataclasses import replace

    from ici.models import InwardStatement, StatementEntry

    store, connections, _ = sql_store
    stmt = InwardStatement(
        "stmt-ref",
        "account",
        AckSource.MT940,
        opening_balance="0.0000",
        closing_balance=None,
        entries=(StatementEntry(amount="123.4500"),),
    )
    cursor = SqlCursor(rows=[None, (42,)])
    conn = SqlConnection(cursor)
    connections.append(conn)
    assert store.upsert_statement(stmt, correlation_id="offline-statement")
    header = cursor.calls[1]
    assert "OUTPUT INSERTED.id" in header[0]
    assert header[1][7] == "0.0000"
    assert header[1][9] is None
    entry = cursor.calls[2]
    assert entry[1][:3] == (store._tenant_id, 42, 1)
    assert entry[1][7] == "123.4500"
    assert cursor.calls[3][1][-1] == "offline-statement"
    assert (conn.commits, conn.rollbacks, conn.closes) == (1, 0, 1)
    assert store._fingerprint(stmt) == store._fingerprint(
        replace(stmt, captured_at="2026-10-12T00:00:00Z")
    )


def test_sql_statement_conflicting_replay_is_a_typed_conflict(sql_store):
    from ici.models import InwardStatement, StatementEntry
    from ici.store import EvidenceConflictError

    store, connections, _ = sql_store
    stmt = InwardStatement(
        "stmt-ref",
        "account",
        AckSource.BANK_API,
        entries=(StatementEntry(amount="123.4500"),),
    )
    cursor = SqlCursor(rows=[("different-content-hash",)])
    conn = SqlConnection(cursor)
    connections.append(conn)
    with pytest.raises(EvidenceConflictError, match="Conflicting evidence replay"):
        store.upsert_statement(stmt, correlation_id="offline-conflict")
    assert (conn.commits, conn.rollbacks, conn.closes) == (0, 1, 1)
    assert not any(
        sql.startswith("INSERT INTO settlement.inward_statements")
        for sql, _ in cursor.calls
    )


def test_sql_system_ack_preserves_negative_delivery(sql_store):
    from ici.models import SystemAck

    store, connections, _ = sql_store
    ack = SystemAck(
        AckSource.MT019,
        mir="mir",
        delivered=False,
        raw_payload="raw",
        raw_payload_hash=payload_hash("raw"),
    )
    cursor = SqlCursor(rows=[None])
    conn = SqlConnection(cursor)
    connections.append(conn)
    assert store.upsert_system_ack(ack, correlation_id="offline-ack")
    assert cursor.calls[1][1][7] is False
    connections.append(
        SqlConnection(
            SqlCursor(
                rows=[
                    (
                        ack.source.value,
                        ack.mir,
                        ack.mur,
                        ack.reason_code,
                        ack.receiver,
                        ack.delivered,
                        ack.raw_payload_hash,
                        ack.captured_at,
                        ack.evidence_ref,
                        ack.raw_payload,
                    )
                ]
            )
        )
    )
    assert store.get_system_ack("mir") == ack


def test_sql_confirmation_unknown_round_trip(sql_store):
    from ici.models import BankRole, InwardConfirmation

    store, connections, _ = sql_store
    conf = InwardConfirmation(
        UETR,
        "ref",
        AckSource.PACS_002,
        amount="0.0000",
        ack_status=None,
        raw_payload="raw",
    )
    cursor = SqlCursor(
        rows=[
            (
                conf.uetr,
                conf.source.value,
                conf.bank_reference,
                conf.swift,
                conf.bank_name,
                conf.bank_role.value,
                conf.amount,
                conf.currency,
                conf.ack_status,
                conf.value_date,
                conf.related_reference,
                conf.raw_payload_hash,
                conf.captured_at,
                conf.evidence_ref,
                conf.raw_payload,
            )
        ]
    )
    connections.append(SqlConnection(cursor))
    result = store.get(UETR)
    assert result == conf
    assert result.bank_role is BankRole.UNKNOWN
    assert result.ack_status is None


def test_sql_migration_is_static_and_append_only():
    from pathlib import Path

    migration = (
        Path(__file__).parents[1]
        / "db"
        / "migrations"
        / "001_inward_evidence_sqlserver.sql"
    ).read_text(encoding="utf-8")
    assert "BEGIN TRANSACTION" in migration
    assert "COMMIT TRANSACTION" in migration
    assert migration.count("INSTEAD OF UPDATE, DELETE") == 5
    assert migration.count("CREATE OR ALTER TRIGGER") == 5
    assert "FK_ici_entry_tenant" in migration
    assert "statement_number_key AS ISNULL" in migration
    assert "amount nvarchar(max)" in migration
    assert "ON CONFLICT" not in migration


def test_sql_reads_are_tenant_scoped(sql_store):
    store, connections, _ = sql_store
    for operation, value in (
        (store.get, UETR),
        (store.get_statements, "account"),
        (store.get_system_ack, "reference"),
    ):
        cursor = SqlCursor(rows=[[]] if operation == store.get_statements else [])
        conn = SqlConnection(cursor)
        connections.append(conn)
        assert not operation(value)
        sql, params = cursor.calls[0]
        assert "tenant_id = ?" in sql
        assert store._tenant_id in params
        assert "TOP (" in sql
        assert conn.closes == 1


def test_sql_config_fail_closed(monkeypatch):
    from ici.store import SqlServerStore, build_store

    with pytest.raises(ValueError, match="ICI_SQL_CONNECTION_STRING"):
        build_store(Settings(sql_connection_string=None, allow_in_memory=False))
    with pytest.raises(ValueError):
        SqlServerStore(Settings(sql_connection_string="offline", tenant_id=None))
    monkeypatch.setenv("ICI_PG_CONNECTION_STRING", "ignored-legacy-postgres")
    monkeypatch.delenv("ICI_SQL_CONNECTION_STRING", raising=False)
    monkeypatch.delenv("KORENET_SQL_CONNECTION_STRING", raising=False)
    assert not Settings().persistence_enabled


def test_persistence_error_is_sanitized(settings, store, monkeypatch):
    emitted = []

    def refuse(*args, **kwargs):
        raise RuntimeError("PRIVATE-SQL-CONNECTION")

    monkeypatch.setattr(store, "upsert", refuse)
    monkeypatch.setattr(
        service, "emit_error", lambda *args, **kwargs: emitted.append(kwargs)
    )
    with pytest.raises(RuntimeError):
        capture_message(
            settings,
            store,
            source=AckSource.MT910,
            raw=MT910_SAMPLE,
            correlation_id="offline-failure",
        )
    assert emitted[0]["correlation_id"] == "offline-failure"
    assert "PRIVATE" not in json.dumps(emitted)


@pytest.mark.parametrize(
    "source", [AckSource.MT910, AckSource.BANK_API, AckSource.MT012, AckSource.MT019]
)
@pytest.mark.parametrize("signed", [False, True])
def test_capture_telemetry_excludes_bank_details(
    source, signed, settings, store, monkeypatch, caplog
):
    marker = "PRIVATE-BANK-EVIDENCE-SENTINEL"
    published = []
    signing_payloads = []

    def record_signature(settings, payload):
        signing_payloads.append(dict(payload))
        return "offline-signature" if signed else None

    monkeypatch.setattr(service, "lick_sign", record_signature)
    monkeypatch.setattr(
        events, "_publish", lambda settings, topic, envelope: published.append(envelope)
    )
    caplog.set_level(logging.INFO, logger="ici.events")
    if source == AckSource.MT910:
        raw = (
            MT910_SAMPLE.replace("1234567890", marker)
            .replace("Credit confirmed to beneficiary", marker)
            .replace("INWARD-SB-000481", marker)
        )
        capture = capture_message
    elif source in (AckSource.MT012, AckSource.MT019):
        raw = MT012_SAMPLE if source == AckSource.MT012 else MT019_SAMPLE
        raw = (
            raw.replace("260813WFBIUS6SAXXX0000000001", marker)
            .replace("OUR-REF-000481", marker)
            .replace("WFBIUS6SXXX", marker)
            .replace("{432:13}", f"{{432:{marker}}}")
        )
        capture = capture_system_ack
    else:
        raw = json.dumps(
            {
                "account": marker,
                "statementReference": marker,
                "bankName": marker,
                "entries": [
                    {
                        "amount": "123.45",
                        "creditDebit": "CRDT",
                        "narrative": marker,
                    }
                ],
            }
        )
        capture = capture_statement

    for is_new in (True, False):
        result = capture(
            settings, store, source=source, raw=raw, correlation_id="capture-privacy"
        )
        assert result.is_new is is_new
        if source == AckSource.MT910:
            stored = store.get(UETR)
        elif source == AckSource.BANK_API:
            stored = store.get_statements(marker)[0]
        else:
            stored = store.get_system_ack(marker)
            assert stored.delivered is (source == AckSource.MT012)
            assert result.to_dict()["mir"] == marker
            assert result.to_dict()["mur"] == marker
        assert stored.raw_payload == raw
        assert result.to_dict()["rawPayload"] == raw
        assert result.to_dict()["evidenceRef"] == stored.evidence_ref
        assert marker in stored.evidence_ref
        expected = {
            "source": source.value,
            "capturedAt": stored.captured_at,
            "evidenceRef": f"sha256:{payload_hash(stored.evidence_ref)}",
            "rawPayloadSha256": payload_hash(raw),
        }
        if source == AckSource.BANK_API:
            expected.update(
                {
                    "messageType": source.value,
                    "channel": stored.channel,
                    "entryCount": str(len(stored.entries)),
                }
            )
        # Canonical payment_truth evidence-class label (additive telemetry
        # field — never upgrades: MT910 posting, bank-api statement posting,
        # SWIFT network acks transport).
        expected["evidenceClass"] = {
            AckSource.MT910: "destination_posting",
            AckSource.BANK_API: "destination_posting",
            AckSource.MT012: "transport_ack",
            AckSource.MT019: "transport_ack",
        }[source]
        assert signing_payloads[-1] == expected
        if signed:
            expected["lickSignature"] = "offline-signature"
        if source == AckSource.MT019:
            assert published[-1]["error"]["code"] == "SWIFT_MESSAGE_ABORTED"
            assert published[-1]["topic"] == settings.settlement_error_topic
            assert published[-1]["correlationId"] == "capture-privacy"
            domain_event = published[-2]
        else:
            domain_event = published[-1]
        assert domain_event["payload"] == expected
        assert domain_event["correlationId"] == "capture-privacy"
        assert domain_event["source"] == "inward-confirmation-ingestor"
        assert domain_event["timestampUtc"]
        assert domain_event["eventType"].endswith("Captured" if is_new else "Duplicate")

    logged = [
        json.loads(record.getMessage())
        for record in caplog.records
        if record.name == "ici.events"
    ]
    assert logged == published
    assert marker not in caplog.text
    assert marker not in json.dumps(published)
    assert "rawPayload" not in domain_event["payload"]


@pytest.mark.parametrize(
    "capture,registry,source,code",
    [
        (
            capture_message,
            service._CONFIRMATION_PARSERS,
            AckSource.MT910,
            "INWARD_PARSE_FAILED",
        ),
        (
            capture_statement,
            service._STATEMENT_PARSERS,
            AckSource.BANK_API,
            "INWARD_STATEMENT_PARSE_FAILED",
        ),
        (
            capture_system_ack,
            service._SYSTEM_ACK_PARSERS,
            AckSource.MT019,
            "INWARD_SYSTEM_ACK_PARSE_FAILED",
        ),
    ],
)
def test_parse_error_telemetry_excludes_bank_details(
    capture, registry, source, code, settings, store, monkeypatch, caplog
):
    marker = "PRIVATE-PARSER-DETAIL-SENTINEL"
    published = []

    def reject_payload(*args, **kwargs):
        raise ParseError(marker)

    monkeypatch.setitem(registry, source, reject_payload)
    monkeypatch.setattr(
        events, "_publish", lambda settings, topic, envelope: published.append(envelope)
    )
    with pytest.raises(ParseError, match=marker):
        capture(
            settings, store, source=source, raw=marker, correlation_id="parse-privacy"
        )

    assert len(published) == 1
    assert published[0]["error"]["code"] == code
    assert published[0]["error"]["message"] == f"{source.value} parse failed"
    assert published[0]["correlationId"] == "parse-privacy"
    assert published[0]["topic"] == settings.settlement_error_topic
    assert marker not in json.dumps(published)
    assert marker not in caplog.text
    assert store.get(UETR) is None
    assert store.get_statements(marker) == []
    assert store.get_system_ack(marker) is None


def test_capture_mt910_persists_and_is_idempotent(settings: Settings, store):
    r1 = capture_message(
        settings, store, source=AckSource.MT910, raw=MT910_SAMPLE, correlation_id="c1"
    )
    assert r1.is_new is True
    assert store.get(UETR).bank_reference == "INWARD-SB-000481"
    # Same message again -> not new (idempotent on uetr/source/bank_reference).
    r2 = capture_message(
        settings, store, source=AckSource.MT910, raw=MT910_SAMPLE, correlation_id="c2"
    )
    assert r2.is_new is False


def test_capture_camt054_persists(settings: Settings, store):
    r = capture_message(
        settings,
        store,
        source=AckSource.CAMT_054,
        raw=CAMT054_SAMPLE,
        correlation_id="c3",
    )
    assert r.is_new is True
    ev = store.get(UETR).evidence_dict()
    assert ev["bankReference"] == "INWARD-SB-000481"
    assert ev["source"] == "camt.054"


def test_gpi_poll_fail_closed_when_unconfigured(settings: Settings, store):
    class _Tracker:
        def poll(self, uetr):  # not configured -> returns None
            return None

    result = capture_gpi(settings, store, _Tracker(), uetr=UETR, correlation_id="c4")
    assert result is None
    assert store.get(UETR) is None  # nothing fabricated


def test_gpi_poll_captures_real_confirmation(settings: Settings, store):
    from ici.models import BankRole, InwardConfirmation

    class _Tracker:
        def poll(self, uetr):
            return InwardConfirmation(
                uetr=uetr,
                bank_reference="GPI-ACCC-77",
                source=AckSource.GPI,
                bank_role=BankRole.BENEFICIARY,
                ack_status="ACCC",
            )

    result = capture_gpi(settings, store, _Tracker(), uetr=UETR, correlation_id="c5")
    assert result is not None
    assert result.confirmation.bank_reference == "GPI-ACCC-77"
    assert store.get(UETR).source == AckSource.GPI


def test_sql_connect_args_use_access_token_for_entra_modes(monkeypatch):
    import sys
    from types import ModuleType, SimpleNamespace

    from ici import store as ici_store

    issued = []

    class ClientSecretCredential:
        def __init__(self, *args):
            issued.append(args)

        def get_token(self, scope):
            return SimpleNamespace(token="tok", expires_on=9_999_999_999)

    identity = ModuleType("azure.identity")
    identity.ClientSecretCredential = ClientSecretCredential
    monkeypatch.setitem(sys.modules, "azure.identity", identity)
    monkeypatch.setattr(ici_store, "_TOKEN_CACHE", {})
    monkeypatch.setenv("AZURE_TENANT_ID", "tenant")

    dsn, attrs = ici_store.sql_connect_args(
        "Driver={ODBC Driver 18 for SQL Server};Server=tcp:db.database.windows.net,1433;"
        "Database=KoreNetProd;Authentication=ActiveDirectoryServicePrincipal;UID=app;PWD=secret;"
    )
    lowered = dsn.lower()
    assert (
        "authentication" not in lowered
        and "uid=" not in lowered
        and "pwd=" not in lowered
    )
    assert issued == [("tenant", "app", "secret")]
    token = "tok".encode("utf-16-le")
    assert attrs == {1256: len(token).to_bytes(4, "little") + token}

    plain = "Driver={ODBC Driver 18 for SQL Server};Server=local;Database=x;UID=u;PWD=p"
    assert ici_store.sql_connect_args(plain) == (plain, {})
