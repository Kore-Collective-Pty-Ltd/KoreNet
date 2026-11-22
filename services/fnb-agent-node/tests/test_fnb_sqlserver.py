"""Offline SQL contract tests; no network or bank execution."""

import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
spec = importlib.util.spec_from_file_location("fnb_sqlserver", ROOT / "sqlserver.py")
sqlserver = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sqlserver)


class Connection:
    def __init__(self, permissions=()):
        self.permissions = permissions
        self.calls = []
        self.committed = self.rolled_back = self.closed = False

    def cursor(self):
        return self

    def execute(self, statement, parameters=()):
        self.calls.append((statement, parameters))

    def fetchone(self):
        return ("KoreNetProd",)

    def fetchall(self):
        return self.permissions

    def commit(self):
        self.committed = True

    def rollback(self):
        self.rolled_back = True

    def close(self):
        self.closed = True


@pytest.mark.parametrize("read_only", [True, False])
def test_connection_lifecycle(monkeypatch, read_only):
    connection = Connection()
    monkeypatch.setitem(
        sys.modules,
        "pyodbc",
        SimpleNamespace(connect=lambda *args, **kwargs: connection),
    )
    with sqlserver.connect("offline", read_only=read_only):
        pass
    assert connection.closed
    assert connection.committed is not read_only
    assert connection.rolled_back is read_only


def test_read_principal_with_write_permission_fails_closed(monkeypatch):
    connection = Connection([("UPDATE",)])
    monkeypatch.setitem(
        sys.modules,
        "pyodbc",
        SimpleNamespace(connect=lambda *args, **kwargs: connection),
    )
    with pytest.raises(RuntimeError, match="write authority"):
        with sqlserver.connect("offline", read_only=True):
            pytest.fail("read connection must reject write authority")
    assert connection.rolled_back and connection.closed and not connection.committed


def test_failure_rolls_back(monkeypatch):
    connection = Connection()
    monkeypatch.setitem(
        sys.modules,
        "pyodbc",
        SimpleNamespace(connect=lambda *args, **kwargs: connection),
    )
    with pytest.raises(ValueError):
        with sqlserver.connect("offline"):
            raise ValueError("persistence failed")
    assert connection.rolled_back and connection.closed and not connection.committed


@pytest.mark.parametrize("value", ["0.0000001", "1e32", "NaN", "Infinity"])
def test_money_rejects_rounding_and_overflow(value):
    with pytest.raises(ValueError):
        sqlserver.exact_amount(value)


def test_money_is_exact():
    assert (
        str(sqlserver.exact_amount("12345678901234567890123456789012.123456"))
        == "12345678901234567890123456789012.123456"
    )


def test_maximum_money_is_not_rounded_by_decimal_context():
    value = "99999999999999999999999999999999.999999"
    assert str(sqlserver.exact_amount(value)) == value


def test_read_cursor_never_enters_driver_commit_context(monkeypatch):
    class Cursor(Connection):
        def __enter__(self):
            pytest.fail("pyodbc cursor context may commit a read transaction")

    connection = Cursor()
    monkeypatch.setitem(
        sys.modules,
        "pyodbc",
        SimpleNamespace(connect=lambda *args, **kwargs: connection),
    )
    with sqlserver.connect("offline", read_only=True) as session:
        with session.cursor() as cursor:
            cursor.execute("SELECT 1")
    assert connection.rolled_back and not connection.committed


def test_yaml_storage_bindings():
    import yaml

    # fnb-agent-node-secrets carries no SQL keys; FNB reads the shared strings.
    fnb = {
        "KORENET_SQL_CONNECTION_STRING": (
            "korenet-secrets",
            "KORENET_SQL_ODBC_CONNECTION_STRING",
        ),
        "KORENET_SQL_READ_CONNECTION_STRING": (
            "korenet-secrets",
            "KORENET_SQL_READ_CONNECTION_STRING",
        ),
    }
    bank_workers = {
        "KORENET_SQL_CONNECTION_STRING": (
            "bank-ledger-sync-secrets",
            "sqlConnectionString",
        ),
        "KORENET_SQL_READ_CONNECTION_STRING": (
            "bank-ledger-sync-secrets",
            "sqlReadConnectionString",
        ),
    }
    containers = [
        (path.name, container)
        for path in ROOT.glob("k8s*.yaml")
        for document in yaml.safe_load_all(path.read_text(encoding="utf-8"))
        if document and document.get("kind") == "Deployment"
        for container in document["spec"]["template"]["spec"]["containers"]
    ]
    assert len(containers) == 15
    for filename, container in containers:
        bindings = {entry["name"]: entry for entry in container.get("env", [])}
        assert "KORENET_PG_CONNECTION_STRING" not in bindings
        expected = bank_workers if filename == "k8s-ledger-sync-workers.yaml" else fnb
        for name, (secret, key) in expected.items():
            ref = bindings[name]["valueFrom"]["secretKeyRef"]
            assert (ref["name"], ref["key"]) == (secret, key), (filename, name)
            assert ref["optional"] is True


def test_static_schema_only_and_provenance_guards():
    migration = (ROOT / "migrations" / "001_sqlserver.sql").read_text(encoding="utf-8")
    for table in (
        "bank_agent_node",
        "bank_node_readiness",
        "bank_shadow_ledger",
        "bank_ledger_sync",
        "bank_reconciliation",
        "bank_vault_binding",
    ):
        assert f"IF OBJECT_ID(N'railsync.{table}', N'U') IS NULL" in migration
    assert "amount decimal(38,6)" in migration
    assert "event_timestamp datetimeoffset(6)" in migration
    assert "UNIQUE (shadow_id, attempt)" in migration
    assert "WHERE outcome='POSTED'" in migration
    assert "OR UPDATE(causation_id)" in migration
    for module in ("shadow_ledger.py", "sync_worker.py", "sqlserver.py"):
        source = (ROOT / module).read_text(encoding="utf-8")
        assert "psycopg2" not in source
        assert "CREATE TABLE " not in source
        assert "ON CONFLICT" not in source


class LedgerCursor:
    def __init__(self, rows):
        self.rows = iter(rows)
        self.calls = []
        self.failed = False

    def __enter__(self):
        return self

    def __exit__(self, kind, value, trace):
        self.failed = kind is not None

    def cursor(self):
        return self

    def execute(self, statement, parameters=()):
        assert statement.count("?") == len(parameters)
        for forbidden in ("%s", "ON CONFLICT", "RETURNING", "now()", "LIMIT "):
            assert forbidden not in statement
        self.calls.append((statement, parameters))

    def fetchone(self):
        return next(self.rows)


def observation():
    import shadow_ledger

    return shadow_ledger.canonicalize(
        {
            "bankTransactionId": "offline-observation",
            "amount": "12345678901234567890123456789012.123456",
            "currency": "ZAR",
            "direction": "CREDIT",
            "valueDate": "2026-10-11",
            "eventTimestamp": "2026-10-11T10:00:00+02:00",
        },
        bank_id="FNB",
        environment="development",
        source_node_id="offline-source",
        destination_node_id="offline-destination",
    )


def test_observation_insert_exact_money_and_source_timestamp(monkeypatch):
    from decimal import Decimal

    import shadow_ledger

    cursor = LedgerCursor([None])
    store = shadow_ledger.LedgerStore("offline")
    monkeypatch.setattr(store, "_connect", lambda: cursor)
    canonical = observation()
    result = store.record_observation(
        canonical,
        raw_hash="a" * 64,
        idempotency_key=shadow_ledger.derive_idempotency_key(canonical),
        correlation_id="00000000-0000-4000-8000-000000000001",
    )
    assert result["duplicate"] is False
    assert "UPDLOCK, HOLDLOCK" in cursor.calls[0][0]
    values = cursor.calls[1][1]
    assert values[11] == Decimal(canonical["amount"])
    assert values[15] == "2026-10-11T10:00:00.000000+02:00"
    assert values[16] == "a" * 64
    assert values[18] == shadow_ledger.schemas.canonical_json(canonical)


@pytest.mark.parametrize(
    "change,conflict",
    [
        ({}, False),
        ({"amount": "1.000000"}, True),
        ({"correlationId": "delivery-other"}, False),
    ],
)
def test_duplicate_observation_preserves_original_evidence(
    monkeypatch, change, conflict
):
    import shadow_ledger

    canonical = observation()
    cursor = LedgerCursor(
        [
            (
                "original-id",
                "CANONICALIZED",
                "UNRESOLVED",
                shadow_ledger.canonical_hash(canonical),
                shadow_ledger.schemas.canonical_json(canonical),
            )
        ]
    )
    store = shadow_ledger.LedgerStore("offline")
    monkeypatch.setattr(store, "_connect", lambda: cursor)
    result = store.record_observation(
        {**canonical, **change},
        raw_hash="b" * 64,
        idempotency_key=shadow_ledger.derive_idempotency_key(canonical),
        correlation_id="00000000-0000-4000-8000-000000000001",
    )
    assert result["shadowId"] == "original-id"
    assert result["duplicate"] and result["conflict"] is conflict
    assert len(cursor.calls) == 1


def test_sync_attempt_qmark_contract_and_atomic_failure(monkeypatch):
    import shadow_ledger

    cursor = LedgerCursor([("persisted-sync-id",)])
    store = shadow_ledger.LedgerStore("offline")
    monkeypatch.setattr(store, "_connect", lambda: cursor)
    result = store.record_sync_attempt(
        shadow_id="offline-shadow",
        idempotency_key="a" * 64,
        bank_id="FNB",
        attempt=1,
        outcome="REJECTED",
        correlation_id="00000000-0000-4000-8000-000000000001",
    )
    assert result["syncId"] == "persisted-sync-id"
    assert "UPDLOCK, HOLDLOCK" in cursor.calls[0][0]
    assert cursor.calls[-1][1] == ("SYNC_FAILED", 1, "offline-shadow")


def test_reconciliation_qmark_contract(monkeypatch):
    import shadow_ledger

    cursor = LedgerCursor([("persisted-reconciliation-id",)])
    store = shadow_ledger.LedgerStore("offline")
    monkeypatch.setattr(store, "_connect", lambda: cursor)
    result = store.record_reconciliation(
        shadow_id="offline-shadow",
        bank_id="FNB",
        environment="development",
        verdict="MISSING",
        source_side={"evidence": "offline-only"},
        correlation_id="00000000-0000-4000-8000-000000000001",
    )
    assert result["reconciliationId"] == "persisted-reconciliation-id"
    assert len(cursor.calls) == 3
    assert cursor.calls[-1][1] == ("MISSING", "offline-shadow")


def test_node_registration_qmark_contract(monkeypatch):
    import shadow_ledger

    cursor = LedgerCursor([])
    store = shadow_ledger.LedgerStore("offline")
    monkeypatch.setattr(store, "_connect", lambda: cursor)
    store.register_node(
        {
            "nodeId": "offline",
            "bankId": "FNB",
            "bankName": "offline",
            "nodeSide": "KORENET",
            "environment": "development",
            "region": "offline",
            "tenantId": "00000000-0000-4000-8000-000000000001",
            "protocol": "https",
            "apiVersion": "v1",
        }
    )
    assert len(cursor.calls[0][1]) == 27
    assert "IF @@ROWCOUNT = 0" in cursor.calls[0][0]


def test_readiness_qmark_contract(monkeypatch):
    import shadow_ledger

    cursor = LedgerCursor([])
    store = shadow_ledger.LedgerStore("offline")
    monkeypatch.setattr(store, "_connect", lambda: cursor)
    store.record_readiness(
        node_id="offline",
        bank_id="FNB",
        environment="development",
        state="NOT_CONFIGURED",
        checks=[],
        blocking_gaps=["offline"],
        correlation_id="00000000-0000-4000-8000-000000000001",
    )
    assert len(cursor.calls) == 2


def test_primary_iso_timestamp_offset_is_preserved(monkeypatch):
    import sync_worker

    class ReaderCursor(LedgerCursor):
        def fetchall(self):
            return next(self.rows)

    row = (
        "offline-id",
        "1.000000",
        "ZAR",
        "CREDIT",
        "2026-10-11T10:00:00+02:00",
        "offline-uetr",
        None,
        None,
        None,
        None,
        None,
    )
    cursor = ReaderCursor([("KoreNetProd", 1), [row]])
    reader = sync_worker.PrimaryLedgerReader("offline")
    monkeypatch.setattr(reader, "_connect", lambda: cursor)
    entry, count = reader.find({"uetr": "offline-uetr"})
    assert count == 1
    assert entry["eventTimestamp"] == "2026-10-11T10:00:00+02:00"


def test_odbc_image_dependencies():
    dockerfile = (ROOT / "Dockerfile").read_text(encoding="utf-8")
    for dependency in ("unixodbc", "libgssapi-krb5-2", "msodbcsql18", "sqlserver.py"):
        assert dependency in dockerfile
    assert "pyodbc" in (ROOT / "requirements.txt").read_text(encoding="utf-8")


def test_native_tsql_parser_for_migration_and_runtime():
    import ast
    import subprocess

    assemblies = list(
        (ROOT / ".validation" / "scriptdom" / "lib").glob(
            "netstandard2.0/Microsoft.SqlServer.TransactSql.ScriptDom.dll"
        )
    )
    if not assemblies:
        pytest.skip(
            "Install ScriptDom in lane-local .validation/scriptdom to run syntax-only validation"
        )
    statements = []
    for name in ("shadow_ledger.py", "sync_worker.py", "sqlserver.py"):
        tree = ast.parse((ROOT / name).read_text(encoding="utf-8"))
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                text = node.value.strip()
                if text.startswith(("SELECT ", "INSERT ", "UPDATE ", "SET ")):
                    statements.append(text.replace("?", "@parameter"))
    commands = [[], ["-SqlText", "\nGO\n".join(statements)]]
    for extra in commands:
        result = subprocess.run(
            [
                "pwsh",
                "-NoProfile",
                "-File",
                str(ROOT / "tests" / "validate_tsql.ps1"),
                "-ParserAssembly",
                str(assemblies[0]),
                *extra,
            ],
            capture_output=True,
            text=True,
            timeout=30,
        )
        assert result.returncode == 0, result.stdout + result.stderr


def test_driver_is_added_to_ado_style_connection_string(monkeypatch):
    monkeypatch.delenv("KORENET_SQL_ODBC_DRIVER", raising=False)
    material = "Server=tcp:example.database.windows.net,1433;Database=KoreNetProd"
    assert sqlserver.with_driver(material) == (
        "Driver={ODBC Driver 18 for SQL Server};" + material + ";"
    )


def test_existing_driver_is_preserved(monkeypatch):
    material = (
        "DRIVER={ODBC Driver 17 for SQL Server};Server=tcp:x;Database=KoreNetProd"
    )
    assert sqlserver.with_driver(material) == material + ";"


def test_driver_override_from_environment(monkeypatch):
    monkeypatch.setenv("KORENET_SQL_ODBC_DRIVER", "ODBC Driver 17 for SQL Server")
    assert sqlserver.with_driver("Server=tcp:x").startswith(
        "Driver={ODBC Driver 17 for SQL Server};"
    )


def test_ado_keywords_are_translated_to_odbc(monkeypatch):
    monkeypatch.delenv("KORENET_SQL_ODBC_DRIVER", raising=False)
    material = (
        "Server=tcp:x,1433;Database=KoreNetProd;"
        "Authentication=Active Directory Service Principal;"
        "User Id=app-id;Password=s;Encrypt=True;"
        "TrustServerCertificate=False;Connection Timeout=30;"
    )
    assert sqlserver.with_driver(material) == (
        "Driver={ODBC Driver 18 for SQL Server};Server=tcp:x,1433;"
        "Database=KoreNetProd;Authentication=ActiveDirectoryServicePrincipal;"
        "UID=app-id;PWD=s;Encrypt=yes;TrustServerCertificate=no;"
    )


def test_managed_identity_maps_to_odbc_msi():
    out = sqlserver.with_driver(
        "Driver={ODBC Driver 18 for SQL Server};Server=tcp:x;"
        "Authentication=Active Directory Managed Identity"
    )
    assert "Authentication=ActiveDirectoryMsi;" in out


def test_braced_values_with_semicolons_are_preserved():
    material = (
        "Driver={ODBC Driver 18 for SQL Server};Server=tcp:x;"
        "UID=app;PWD={alpha;;beta}}x};Database=KoreNetProd"
    )
    out = sqlserver.with_driver(material)
    assert "PWD={alpha;;beta}}x};" in out
    assert out == material + ";"


def test_braced_driver_value_is_not_duplicated(monkeypatch):
    monkeypatch.delenv("KORENET_SQL_ODBC_DRIVER", raising=False)
    out = sqlserver.with_driver("Server=tcp:x;Password={a;b}")
    assert out == "Driver={ODBC Driver 18 for SQL Server};Server=tcp:x;PWD={a;b};"
