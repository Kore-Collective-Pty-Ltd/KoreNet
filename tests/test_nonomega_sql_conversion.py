from contextlib import closing
import os
from pathlib import Path
import subprocess
import sys

import pytest


SERVICES = ["korepay", "tenant-platform", "korebilling", "korechain-settlement", "korecollateral",
            "korecollect", "korecustody", "korefees", "korefx-treasury", "koregl", "koreinsure",
            "korelend-platform", "korelimit", "korepricing", "korerecon", "korereg", "koretax", "sars-efiling",
            "korebank-ledger", "korecard-issuing", "koreid-platform", "koretradex-platform"]


@pytest.mark.parametrize("service", SERVICES)
def test_actual_domain_sql_restart_and_atomic_failure(service):
    if os.getenv("KORENET_RUN_LOCALDB_TESTS") != "true":
        pytest.skip("Enable disposable SQL Server domain replay checks explicitly")
    import pyodbc

    root = Path(__file__).resolve().parents[1]
    database = "KoreEventReplay_" + service.replace("-", "_")
    master_dsn = "DRIVER={ODBC Driver 17 for SQL Server};SERVER=(localdb)\\MSSQLLocalDB;DATABASE=master;Trusted_Connection=yes;"
    with closing(pyodbc.connect(master_dsn, autocommit=True)) as master:
        assert master.execute("SELECT DB_ID(?)", (database,)).fetchone()[0] is None
        master.execute(f"CREATE DATABASE [{database}]")
        try:
            dsn = f"DRIVER={{ODBC Driver 17 for SQL Server}};SERVER=(localdb)\\MSSQLLocalDB;DATABASE={database};Trusted_Connection=yes;"
            migration = (root / "services" / service / "sql" / "001_events.sql").read_text()
            with closing(pyodbc.connect(dsn, autocommit=True)) as connection:
                connection.execute(migration)
                connection.execute(migration)
            environment = os.environ.copy()
            environment["KORENET_SQL_CONNECTION_STRING"] = dsn
            environment["PYTHONPATH"] = str(root / "services" / "shared")
            environment.pop("KORENET_PG_CONNECTION_STRING", None)
            code = """
import sys
from dataclasses import replace
from store import EventStore, ConcurrencyError
if sys.argv[1] == 'korepay':
    from domain import PaymentInitiated as Event, PayError as StoreError
    event = Event(aggregate_id='first', correlation_id='sql-test', amount={'amount':'123.45','currency':'USD'})
elif sys.argv[1] == 'tenant-platform':
    from domain import TenantRegistered as Event, TenantError as StoreError
    event = Event(aggregate_id='first', correlation_id='sql-test', slug='sql-example')
elif sys.argv[1] == 'sars-efiling':
    from domain import DeclarationCreated, EfilingDomainError as StoreError
    event = DeclarationCreated('first', 'sql-test', {'declaration': {'amount': '123.45'}})
elif sys.argv[1] == 'korebank-ledger':
    from domain import Ledger, LedgerError
    StoreError = (LedgerError, RuntimeError)
    event = Ledger.create(aggregate_id='first').open_account(account_id='cash', account_type='asset',
        currency='USD', holder_kore_id='test-owner', correlation_id='sql-test')
else:
    from domain import DomainEvent
    StoreError = ConcurrencyError.__bases__[0]
    Event = DomainEvent.__subclasses__()[0]
    event = Event(aggregate_id='first', correlation_id='sql-test')
store = EventStore()
if sys.argv[1] == 'korebank-ledger':
    store.assert_ready()
store.append('first', 0, [event])
restarted = EventStore()
assert restarted.load('first') == [event]
assert restarted.all_ids() == ['first']
if sys.argv[1] == 'koreid-platform':
    assert restarted.all_streams() == {'first': [event]}
if sys.argv[1] == 'koretradex-platform':
    assert restarted.durable and restarted.backend == 'sqlserver'
try:
    restarted.append('first', 0, [event])
    raise AssertionError('Stale version accepted')
except ConcurrencyError:
    pass
if sys.argv[1] == 'tenant-platform':
    assert restarted.id_for_slug('sql-example') == 'first'
    duplicate = Event(aggregate_id='second', correlation_id='sql-test', slug='sql-example')
else:
    duplicate = replace(event, aggregate_id='second')
try:
    restarted.append('second', 0, [duplicate])
    raise AssertionError('Duplicate accepted')
except StoreError:
    pass
assert restarted.load('second') == []
"""
            result = subprocess.run([sys.executable, "-c", code, service], cwd=root / "services" / service,
                                    env=environment, capture_output=True, text=True, timeout=60)
            assert result.returncode == 0, result.stderr
        finally:
            master.execute(f"ALTER DATABASE [{database}] SET SINGLE_USER WITH ROLLBACK IMMEDIATE")
            master.execute(f"DROP DATABASE [{database}]")


def test_nonomega_sql_packaging_is_consistent():
    import yaml

    root = Path(__file__).resolve().parents[1]
    shared = (root / "services/shared/sql_event_store.py").read_text(encoding="utf-8")
    for service in SERVICES:
        directory = root / "services" / service
        assert (directory / "sql_event_store.py").read_text(encoding="utf-8") == shared
        assert "psycopg" not in (directory / "requirements.txt").read_text(encoding="utf-8")
        assert "pyodbc" in (directory / "requirements.txt").read_text(encoding="utf-8")
        docker = (directory / "Dockerfile").read_text(encoding="utf-8")
        assert "msodbcsql18" in docker
        assert f"COPY {service}/sql_event_store.py" in docker
        deployment = list(yaml.safe_load_all((directory / "k8s.yaml").read_text(encoding="utf-8")))[0]
        environment = deployment["spec"]["template"]["spec"]["containers"][0]["env"]
        sql = next(item for item in environment if item["name"] == "KORENET_SQL_CONNECTION_STRING")
        reference = sql["valueFrom"]["secretKeyRef"]
        expected_key = "KORENET_SQL_CONNECTION_STRING" if service == "koretradex-platform" else "sqlConnectionString"
        assert reference["key"] == expected_key
        assert reference.get("optional", False) is False
        assert not any("_PG_" in item["name"] for item in environment)