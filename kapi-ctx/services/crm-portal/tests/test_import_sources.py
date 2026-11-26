import ast
import asyncio
from contextlib import asynccontextmanager
from decimal import Decimal
import importlib.util
from pathlib import Path
import sys

import pytest
import sqlglot
from sqlglot import exp

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import import_sources
from import_source_queries import SOURCE_CATALOG
from import_preflight import schema_gaps


class FakeConnection:
    def __init__(self, optional_column=True, failure=None):
        self.optional_column = optional_column
        self.failure = failure
        self.queries = []
        self.transactions = 0

    @asynccontextmanager
    async def transaction(self):
        self.transactions += 1
        yield

    async def fetch(self, query):
        self.queries.append(query)
        if self.failure:
            raise self.failure
        return [
            {"balance": Decimal("123456789012345678.123456"), "owner_id": "tenant-a"}
        ]

    async def fetchval(self, query):
        self.queries.append(query)
        return self.optional_column


class FakePool:
    def __init__(self, connection):
        self.connection = connection
        self.closed = False

    @asynccontextmanager
    async def acquire(self):
        yield self.connection

    async def close(self):
        self.closed = True


def install_pools(monkeypatch, *, optional_column=True, failed_source=None):
    pools = []
    for name, source in SOURCE_CATALOG.items():
        monkeypatch.setenv(source["environment"], "configured-" + name)

    def factory(dsn, max_size):
        failure = (
            RuntimeError("private connection data")
            if dsn == "configured-" + str(failed_source)
            else None
        )
        pool = FakePool(FakeConnection(optional_column, failure))
        pools.append(pool)
        return pool

    monkeypatch.setattr(import_sources, "Pool", factory)
    return pools


def test_complete_catalog_is_static_select_only():
    assert set(SOURCE_CATALOG) == {
        "vaults",
        "payments",
        "fabric",
        "blockscout",
        "registry",
    }
    assert sum(len(source["queries"]) for source in SOURCE_CATALOG.values()) == 55
    for source in SOURCE_CATALOG.values():
        for query in source["queries"].values():
            variants = query.values() if isinstance(query, dict) else [query]
            for sql in variants:
                trees = sqlglot.parse(sql, read="tsql")
                assert len(trees) == 1
                assert isinstance(trees[0], exp.Select)
                assert not trees[0].find(exp.Parameter)
                assert "$1" not in sql and " LIMIT " not in sql


@pytest.mark.parametrize("optional_column", [True, False])
def test_all_sources_and_optional_column(monkeypatch, optional_column):
    pools = install_pools(monkeypatch, optional_column=optional_column)
    records, errors = asyncio.run(import_sources.read_import_sources("corr-1"))
    assert errors == []
    assert len(records) == 55
    assert len(pools) == 5
    assert all(pool.closed and pool.connection.transactions == 1 for pool in pools)
    assert records["korenet_vaults"][0]["balance"] == Decimal(
        "123456789012345678.123456"
    )
    assert records["korenet_vaults"][0]["owner_id"] == "tenant-a"
    forced = SOURCE_CATALOG["fabric"]["queries"]["fabric_forced"]
    assert (
        forced["present" if optional_column else "absent"]
        in pools[2].connection.queries
    )
    assert (
        forced["absent" if optional_column else "present"]
        not in pools[2].connection.queries
    )
    assert "TABLE_SCHEMA='public'" in forced["probe"]


def test_failed_source_closed_reported_and_no_credentials(monkeypatch):
    pools = install_pools(monkeypatch, failed_source="fabric")
    events = []
    records, errors = asyncio.run(
        import_sources.read_import_sources(
            "corr-2", tenant_id="tenant-a", report_error=events.append
        )
    )
    assert len(errors) == 1 and "korenet_fabric" in errors[0]
    assert "private connection data" not in str(errors) + str(events)
    assert records["fabric_txns"] == []
    assert records["genesis_accounts"]
    assert all(pool.closed for pool in pools)
    assert events[0]["correlationId"] == "corr-2"
    assert events[0]["tenantId"] == "tenant-a"
    assert events[0]["timestampUtc"]


def test_configuration_is_explicit_and_never_derived(monkeypatch):
    for source in SOURCE_CATALOG.values():
        monkeypatch.delenv(source["environment"], raising=False)
    monkeypatch.setenv("KORENET_PG_CONNECTION_STRING", "postgresql://not-used")
    assert len(import_sources.missing_source_configuration()) == 5


def test_offline_compiler_rejects_writes():
    spec = importlib.util.spec_from_file_location(
        "import_converter", ROOT / "tools" / "convert_import_sources.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    with pytest.raises(ValueError, match="SELECT"):
        module.compile_select("INSERT INTO records VALUES (1)")
    assert (
        module.compile_select('SELECT "Id" FROM public."Vaults" LIMIT 100')
        == "SELECT TOP 100 [Id] FROM public.[Vaults]"
    )


def test_route_is_wired_and_fails_before_destination_access():
    tree = ast.parse((ROOT / "app.py").read_text(encoding="utf-8"))
    owner = next(
        node
        for node in tree.body
        if isinstance(node, ast.FunctionDef) and node.name == "import_korenet_data"
    )
    importer = next(
        node
        for node in owner.body
        if isinstance(node, ast.AsyncFunctionDef) and node.name == "_do_import"
    )
    assert not any(
        isinstance(node, ast.Attribute) and node.attr == "create_pool"
        for node in ast.walk(importer)
    )
    assert not any(
        isinstance(node, ast.Name) and node.id == "KORENET_DSN"
        for node in ast.walk(owner)
    )

    async def failed_read(*args, **kwargs):
        return {}, ["source unavailable"]

    scope = {
        "read_import_sources": failed_read,
        "correlation_id": "corr",
        "tenant_id": "tenant",
        "report_source_error": lambda event: None,
        "_now_iso": lambda: "now",
    }
    exec(
        compile(
            ast.Module(body=[importer], type_ignores=[]), "isolated-importer", "exec"
        ),
        scope,
    )
    result = asyncio.run(scope["_do_import"]())
    assert result["status"] == "source_unavailable"
    assert result["correlationId"] == "corr"


def test_schema_preflight_requires_exact_case_and_exact_numeric_types():
    requirements = __import__("json").loads(
        (ROOT / "import_source_schema.json").read_text()
    )
    metadata = []
    for requirement in requirements:
        if requirement["source"] == "fabric":
            metadata.extend(
                {
                    "schema_name": requirement["schema"],
                    "table_name": requirement["table"],
                    "column_name": column,
                    "type_name": "decimal",
                }
                for column in requirement["columns"]
            )
    assert schema_gaps("fabric", metadata) == []
    metadata = [
        row
        for row in metadata
        if not (
            row["table_name"] == "vault_forced_credits"
            and row["column_name"] == "created_at"
        )
    ]
    assert schema_gaps("fabric", metadata) == []
    for row in metadata:
        if row["table_name"] == "Vaults":
            row["table_name"] = "vaults"
        if row["column_name"] == "amount":
            row["type_name"] = "float"
    gaps = schema_gaps("fabric", metadata)
    assert any(
        gap["table"] == "Vaults" and gap["reason"] == "missing_column_or_table"
        for gap in gaps
    )
    assert any(
        gap["column"] == "amount" and gap["reason"] == "exact_numeric_type_required"
        for gap in gaps
    )
