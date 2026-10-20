"""SQL Server event persistence shared by converted non-Omega services."""

from contextlib import closing
from datetime import datetime
import json
import re
import os
import threading

import pyodbc

_TABLES = {
    "korepay": "dbo.pay_events", "tenant-platform": "dbo.tenant_events",
    "korebilling": "dbo.billing_events", "korechain-settlement": "dbo.chain_events",
    "korecollateral": "dbo.collateral_events", "korecollect": "dbo.collect_events",
    "korecustody": "dbo.custody_events", "korefees": "dbo.fees_events",
    "korefx-treasury": "dbo.fx_events", "koregl": "dbo.gl_events",
    "koreinsure": "dbo.insure_events", "korelend-platform": "dbo.banking_events",
    "korelimit": "dbo.limit_events", "korepricing": "dbo.pricing_events",
    "korerecon": "dbo.recon_events", "korereg": "dbo.reg_events",
    "koretax": "dbo.tax_events", "sars-efiling": "dbo.efiling_events",
    "korebank-ledger": "dbo.bankledger_events",
    "korecard-issuing": "dbo.card_events", "koreid-platform": "dbo.identity_events",
    "koretradex-platform": "dbo.trade_events",
}


def _normalize_ado_to_odbc(dsn):
    """Translate ADO.NET-style attributes into ODBC Driver 18 equivalents."""
    if not dsn:
        return dsn
    out = dsn
    out = re.sub(r"(?i)(?:^|;)\s*Authentication\s*=\s*Active Directory Service Principal\s*;",
                 ";Authentication=ActiveDirectoryServicePrincipal;", out)
    out = re.sub(r"(?i)(?:^|;)\s*Authentication\s*=\s*Active Directory Default\s*;",
                 ";Authentication=ActiveDirectoryDefault;", out)
    out = re.sub(r"(?i)(?:^|;)\s*User Id\s*=", ";UID=", out)
    out = re.sub(r"(?i)(?:^|;)\s*Password\s*=", ";PWD=", out)
    out = re.sub(r"(?i)(?:^|;)\s*Encrypt\s*=\s*(True|False)\s*;",
                 lambda m: ";Encrypt=" + ("yes" if m.group(1).lower() == "true" else "no") + ";", out)
    out = re.sub(r"(?i)(?:^|;)\s*TrustServerCertificate\s*=\s*(True|False)\s*;",
                 lambda m: ";TrustServerCertificate=" + ("yes" if m.group(1).lower() == "true" else "no") + ";", out)
    out = re.sub(r"(?i)(?:^|;)\s*Server\s*=\s*tcp:", ";Server=", out)
    if not re.search(r"(?i)(?:^|;)\s*Driver\s*=", out):
        out = "Driver={ODBC Driver 18 for SQL Server};" + out.lstrip(";")
    return out


class SqlEventStore:
    def __init__(self, service, event_base, error_type, conflict_type, emit_error):
        self._service = service
        self._table = _TABLES[service]
        self._event_base = event_base
        self._error_type = error_type
        self._conflict_type = conflict_type
        self._emit_error = emit_error
        self._lock = threading.RLock()
        self._streams = {}
        self._slug_index = {}
        self._dsn = _normalize_ado_to_odbc(os.getenv("KORENET_SQL_CONNECTION_STRING", "").strip())
        if self._dsn:
            try:
                with closing(self._connect()) as connection:
                    connection.execute(f"SELECT TOP (0) aggregate_id,version,envelope,slug FROM {self._table}").fetchall()
            except Exception as error:
                emit_error("infrastructure", "SQL_INIT_FAILED", "SQL event schema unavailable", correlation_id="startup")
                raise error_type("Configured SQL event persistence is unavailable") from error

    def _connect(self):
        return pyodbc.connect(self._dsn, timeout=10, autocommit=False)

    def _decode(self, envelope):
        if self._service == "sars-efiling":
            allowed = {"DeclarationCreated", "DeclarationValidated", "DeclarationPackaged",
                       "DeclarationSubmitted", "DeclarationAcknowledged", "DeclarationRejected"}
            if envelope["eventType"] not in allowed:
                raise self._error_type("Unknown persisted SARS event type")
            timestamp = envelope["occurredAt"]
            if datetime.fromisoformat(timestamp).tzinfo is None:
                raise self._error_type("SARS event timestamp requires a timezone")
            return self._event_base(event_type=envelope["eventType"], aggregate_id=envelope["aggregateId"],
                                    correlation_id=envelope["correlationId"], event_id=envelope["eventId"],
                                    occurred_at=timestamp, data=envelope["data"])
        for event_type in self._event_base.__subclasses__():
            name = event_type.__name__
            snake = "".join("_" + character.lower() if character.isupper() else character for character in name).lstrip("_")
            if envelope["eventType"].endswith(f".{snake}.v1"):
                event = event_type(aggregate_id=envelope["aggregateId"], correlation_id=envelope["correlationId"],
                                   event_id=envelope["eventId"], occurred_at=datetime.fromisoformat(envelope["occurredAt"]),
                                   **envelope["payload"])
                if event.event_type != envelope["eventType"]:
                    raise self._error_type("Event belongs to another domain")
                return event
        raise self._error_type("Unknown persisted event type")

    def load(self, aggregate_id):
        with self._lock:
            if not self._dsn:
                return list(self._streams.get(aggregate_id, []))
            try:
                with closing(self._connect()) as connection:
                    rows = connection.execute(f"SELECT version,envelope FROM {self._table} WHERE aggregate_id=? ORDER BY version",
                                              (aggregate_id,)).fetchall()
                events = []
                for version, envelope in rows:
                    if version != len(events) + 1:
                        raise self._error_type("Event stream has a version gap")
                    event = self._decode(json.loads(envelope))
                    if event.aggregate_id != aggregate_id:
                        raise self._error_type("Event belongs to another stream")
                    events.append(event)
                return events
            except Exception as error:
                self._emit_error("infrastructure", "SQL_LOAD_FAILED", "SQL event replay failed", correlation_id="event-read")
                raise self._error_type("SQL event replay failed") from error

    def append(self, aggregate_id, expected_version, events):
        if not events:
            return
        if expected_version < 0 or any(event.aggregate_id != aggregate_id for event in events):
            raise self._error_type("Invalid stream identity or expected version")
        with self._lock:
            if not self._dsn:
                stream = self._streams.setdefault(aggregate_id, [])
                if len(stream) != expected_version:
                    raise self._conflict_type("Stale event stream version")
                stream.extend(events)
                return
            try:
                with closing(self._connect()) as connection:
                    with connection:
                        connection.execute("SET XACT_ABORT ON; SET TRANSACTION ISOLATION LEVEL SERIALIZABLE;")
                        count, maximum = connection.execute(f"SELECT COUNT(*),COALESCE(MAX(version),0) FROM {self._table} WITH (UPDLOCK,HOLDLOCK) WHERE aggregate_id=?",
                                                            (aggregate_id,)).fetchone()
                        if count != expected_version or maximum != expected_version:
                            raise self._conflict_type("Stale SQL event stream version")
                        for offset, event in enumerate(events):
                            envelope = event.envelope()
                            slug = envelope["payload"].get("slug") if event.event_type == "korenet.tenant.tenant_registered.v1" else None
                            connection.execute(f"INSERT {self._table} (aggregate_id,version,event_id,event_type,correlation_id,occurred_at,envelope,slug) VALUES (?,?,?,?,?,CAST(? AS datetimeoffset(7)),?,?)",
                                               (aggregate_id, expected_version + offset + 1, event.event_id, event.event_type,
                                                event.correlation_id, envelope["occurredAt"], json.dumps(envelope), slug))
            except self._conflict_type:
                self._emit_error("infrastructure", "SQL_CONCURRENCY_CONFLICT", "Event stream version changed", correlation_id=events[0].correlation_id)
                raise
            except Exception as error:
                self._emit_error("infrastructure", "SQL_APPEND_FAILED", "SQL event append failed; batch rolled back", correlation_id=events[0].correlation_id)
                raise self._error_type("SQL event append failed") from error

    def all_ids(self):
        if not self._dsn:
            return list(self._streams)
        try:
            with closing(self._connect()) as connection:
                return [row[0] for row in connection.execute(f"SELECT DISTINCT aggregate_id FROM {self._table} ORDER BY aggregate_id").fetchall()]
        except Exception as error:
            self._emit_error("infrastructure", "SQL_LIST_FAILED", "SQL event listing failed", correlation_id="event-read")
            raise self._error_type("SQL event listing failed") from error

    def index_slug(self, slug, aggregate_id):
        if self._dsn:
            if self.id_for_slug(slug) != aggregate_id:
                raise self._error_type("Tenant slug has not been durably registered")
        else:
            self._slug_index[slug] = aggregate_id

    def id_for_slug(self, slug):
        if not self._dsn:
            return self._slug_index.get(slug)
        try:
            with closing(self._connect()) as connection:
                row = connection.execute(f"SELECT aggregate_id FROM {self._table} WHERE slug=?", (slug,)).fetchone()
            return row[0] if row else None
        except Exception as error:
            self._emit_error("infrastructure", "SQL_SLUG_QUERY_FAILED", "SQL tenant slug lookup failed", correlation_id="tenant-read")
            raise self._error_type("SQL tenant slug lookup failed") from error

    def slug_taken(self, slug):
        return self.id_for_slug(slug) is not None