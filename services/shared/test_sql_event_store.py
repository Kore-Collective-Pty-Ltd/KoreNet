from contextlib import closing
from dataclasses import dataclass, field
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
from uuid import uuid4

import pytest

spec = importlib.util.spec_from_file_location("sql_event_store", Path(__file__).with_name("sql_event_store.py"))
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class StoreError(Exception):
    pass


class Conflict(StoreError):
    pass


@dataclass
class Event:
    aggregate_id: str
    correlation_id: str
    event_id: str = field(default_factory=lambda: str(uuid4()))
    occurred_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass
class TenantRegistered(Event):
    slug: str = "example"

    @property
    def event_type(self):
        return "korenet.tenant.tenant_registered.v1"

    def envelope(self):
        return dict(aggregateId=self.aggregate_id, correlationId=self.correlation_id, eventId=self.event_id,
                    occurredAt=self.occurred_at.isoformat(), eventType=self.event_type, payload={"slug": self.slug})


def test_sql_event_replay_slug_uniqueness_and_rollback(monkeypatch):
    if os.getenv("KORENET_RUN_LOCALDB_TESTS") != "true":
        pytest.skip("Enable disposable SQL Server event-store validation explicitly")
    import pyodbc

    database = "KoreSharedEventSqlTest"
    master_dsn = "DRIVER={ODBC Driver 17 for SQL Server};SERVER=(localdb)\\MSSQLLocalDB;DATABASE=master;Trusted_Connection=yes;"
    with closing(pyodbc.connect(master_dsn, autocommit=True)) as master:
        assert master.execute("SELECT DB_ID(?)", (database,)).fetchone()[0] is None
        master.execute("CREATE DATABASE [KoreSharedEventSqlTest]")
        try:
            dsn = f"DRIVER={{ODBC Driver 17 for SQL Server}};SERVER=(localdb)\\MSSQLLocalDB;DATABASE={database};Trusted_Connection=yes;"
            with closing(pyodbc.connect(dsn, autocommit=True)) as connection:
                connection.execute("""CREATE TABLE dbo.tenant_events (aggregate_id nvarchar(128), version int,
                    event_id nvarchar(128) UNIQUE, event_type nvarchar(256), correlation_id nvarchar(128),
                    occurred_at datetimeoffset(7), envelope nvarchar(max), slug nvarchar(64), PRIMARY KEY(aggregate_id,version));
                    CREATE UNIQUE INDEX tenant_slug ON dbo.tenant_events(slug) WHERE slug IS NOT NULL;""")
            monkeypatch.setenv("KORENET_SQL_CONNECTION_STRING", dsn)
            errors = []
            store = module.SqlEventStore("tenant-platform", Event, StoreError, Conflict, lambda *args, **kwargs: errors.append(args))
            event = TenantRegistered("first", "test")
            store.append("first", 0, [event])
            restarted = module.SqlEventStore("tenant-platform", Event, StoreError, Conflict, lambda *args, **kwargs: errors.append(args))
            assert restarted.load("first") == [event]
            assert restarted.id_for_slug("example") == "first"
            with pytest.raises(Conflict):
                restarted.append("first", 0, [event])
            with pytest.raises(StoreError):
                restarted.append("second", 0, [TenantRegistered("second", "test")])
            assert restarted.load("second") == []
            assert restarted.all_ids() == ["first"]
            assert errors
        finally:
            master.execute("ALTER DATABASE [KoreSharedEventSqlTest] SET SINGLE_USER WITH ROLLBACK IMMEDIATE")
            master.execute("DROP DATABASE [KoreSharedEventSqlTest]")