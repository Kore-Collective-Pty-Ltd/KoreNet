"""Azure SQL persistence for the runbook-scripts-b / ops package (epic #7978).

Covers RB-JOURNAL-REPAIR-MASTER-VAULT-001, RB-KORECHAIN-CONTRACT-REGISTRY-001,
RB-KORENET-DATA-PRESERVE-001, RB-KORENET-OMEGAFINAL-MIGRATION-001,
RB-ONBOARDING-BACKFILL-PURGE-001 and Scripts/ops/_verify_deutsche_vault_db.py
after the PostgreSQL retirement.

Everything runs against in-memory fake connections: nothing here opens a
socket, calls kubectl, or touches a live database. The tests pin that

* no file carries a PostgreSQL guard pattern any more;
* every statement is T-SQL, binds exactly as many ``?`` markers as parameters,
  and targets the Azure SQL schemas ([fabric], [crm], [ledger]);
* intent / confirmation / dry-run gates still fail closed before any connection,
  and read-only runbooks never commit;
* the compare-and-swap and purge count guards still roll back;
* a pack row written by the ported omegafinal migration is re-resolvable by the
  journal repair's sha-match, while PostgreSQL-era sha-only rows stay
  unresolved instead of being fabricated.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import re
import sys
import types
from decimal import Decimal
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parents[1]
SCRIPTS = REPO / "Scripts"

PORTED_FILES = (
    SCRIPTS / "rb_journal_repair_master_vault_001.py",
    SCRIPTS / "rb_korechain_contract_registry_001.py",
    SCRIPTS / "rb_korenet_data_preserve_001.py",
    SCRIPTS / "rb_korenet_omegafinal_migration_001.py",
    SCRIPTS / "rb_onboarding_backfill_purge_001.py",
    SCRIPTS / "ops" / "_verify_deutsche_vault_db.py",
    SCRIPTS / "dr_readiness_snapshot.py",
)

_PG_SQL_ISMS = re.compile(
    r"%s|%\(|=\s*ANY\s*\(|::\w|\bbtrim\b|row_to_json|FOR UPDATE|\bILIKE\b"
    r"|\bNOW\(\)|\bLIMIT\b|\bRETURNING\b|ON CONFLICT|\bpublic\.|information_schema"
    r"|pg_catalog|SAVEPOINT|RELEASE SAVEPOINT|text\[\]",
)


def _load(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def registry():
    return _load(SCRIPTS / "rb_korechain_contract_registry_001.py", "p17_registry")


@pytest.fixture(scope="module")
def preserve():
    return _load(SCRIPTS / "rb_korenet_data_preserve_001.py", "p17_preserve")


@pytest.fixture(scope="module")
def omegafinal():
    return _load(SCRIPTS / "rb_korenet_omegafinal_migration_001.py", "p17_omegafinal")


@pytest.fixture(scope="module")
def journal():
    return _load(SCRIPTS / "rb_journal_repair_master_vault_001.py", "p17_journal")


@pytest.fixture(scope="module")
def purge():
    return _load(SCRIPTS / "rb_onboarding_backfill_purge_001.py", "p17_purge")


@pytest.fixture(scope="module")
def verifier():
    return _load(SCRIPTS / "ops" / "_verify_deutsche_vault_db.py", "p17_verifier")


# --------------------------------------------------------------------------
# Fakes
# --------------------------------------------------------------------------


class FakeCursor:
    def __init__(self, router):
        self._router = router
        self.executed: list[tuple[str, tuple]] = []
        self._rows: list = []
        self.description = None
        self.rowcount = -1

    def execute(self, sql, params=None):
        bound = tuple(params) if params is not None else ()
        assert sql.count("?") == len(bound), (sql, bound)
        assert not _PG_SQL_ISMS.search(sql), sql
        self.executed.append((sql, bound))
        rows, columns, rowcount = self._router(sql, bound)
        self._rows = list(rows)
        self.description = [(c,) for c in columns] if columns else None
        self.rowcount = rowcount
        return self

    def fetchone(self):
        return self._rows.pop(0) if self._rows else None

    def fetchall(self):
        rows, self._rows = self._rows, []
        return rows

    def close(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class FakeConn:
    def __init__(self, router):
        self.cur = FakeCursor(router)
        self.commits = 0
        self.rollbacks = 0
        self.closed = False
        self.autocommit = False
        self.readonly = None
        self.converters = []

    def cursor(self, *args, **kwargs):
        return self.cur

    def commit(self):
        self.commits += 1

    def rollback(self):
        self.rollbacks += 1

    def close(self):
        self.closed = True

    def set_session(self, readonly=None, autocommit=None):
        self.readonly = readonly
        if autocommit is not None:
            self.autocommit = autocommit

    def add_output_converter(self, sqltype, func):
        self.converters.append(sqltype)


class FakeDb:
    """Answers the catalogue and full-table reads the ported runbooks issue."""

    def __init__(self, tables: dict):
        # {(schema, table): (columns, rows)}
        self.tables = tables

    def __call__(self, sql, params):
        if "INFORMATION_SCHEMA.SCHEMATA" in sql:
            present = any(schema == params[0] for schema, _ in self.tables)
            return [(1 if present else 0,)], ["n"], -1
        if sql.startswith("SELECT TABLE_SCHEMA FROM INFORMATION_SCHEMA.TABLES"):
            name, excluded = params
            return (
                [(s,) for (s, t) in sorted(self.tables) if t == name and s != excluded],
                ["TABLE_SCHEMA"],
                -1,
            )
        if sql.startswith("SELECT 1 FROM INFORMATION_SCHEMA.TABLES"):
            return ([(1,)] if tuple(params) in self.tables else []), ["x"], -1
        if sql.startswith("SELECT TABLE_NAME FROM INFORMATION_SCHEMA.TABLES"):
            schema, *excluded_sets = params
            excluded = set()
            for item in excluded_sets:
                excluded |= set(json.loads(item))
            return (
                [
                    (t,)
                    for (s, t) in sorted(self.tables)
                    if s == schema and t not in excluded
                ],
                ["TABLE_NAME"],
                -1,
            )
        if sql.startswith("SELECT COLUMN_NAME FROM INFORMATION_SCHEMA.COLUMNS"):
            columns = self.tables.get(tuple(params), ([], []))[0]
            return [(c,) for c in columns], ["COLUMN_NAME"], -1
        if sql.startswith("SAVE TRANSACTION") or sql.startswith("ROLLBACK TRANSACTION"):
            return [], None, -1
        match = re.match(r"SELECT \* FROM \[(\w+)\]\.\[(\w+)\]", sql)
        if match:
            columns, rows = self.tables[(match[1], match[2])]
            by_id = re.search(r"CAST\(t\.\[(\w+)\] AS nvarchar\(64\)\) = \?", sql)
            if by_id:
                idx = columns.index(by_id[1])
                rows = [r for r in rows if str(r[idx]).lower() == params[0].lower()]
            return rows, columns, -1
        raise AssertionError(f"unrouted SQL: {sql}")


# --------------------------------------------------------------------------
# Static: no PostgreSQL guard pattern remains in the package files.
# --------------------------------------------------------------------------


def _guard_patterns():
    guard = _load(SCRIPTS / "guards" / "check_no_postgres.py", "p17_guard")
    return guard.PATTERNS


# The IaC-scope guard pattern for the ARM resource type also matches the DR
# snapshot's read-only ARM inventory of residual PG flexible servers. That is
# not persistence (this package's subject) and is counted as known debt in
# Scripts/guards/pg_baseline.txt; every other guard pattern stays enforced.
_KNOWN_NON_PERSISTENCE_HITS = {
    "dr_readiness_snapshot.py": {"Azure PG ARM resource type"},
}


@pytest.mark.parametrize("path", PORTED_FILES, ids=lambda p: p.name)
def test_no_postgres_guard_pattern(path):
    text = path.read_text(encoding="utf-8")
    hits = [desc for pat, desc in _guard_patterns() if pat.search(text)]
    known = _KNOWN_NON_PERSISTENCE_HITS.get(path.name, set())
    assert [h for h in hits if h not in known] == []


@pytest.mark.parametrize("path", PORTED_FILES[:5], ids=lambda p: p.name)
def test_runbook_never_reads_retired_pg_env(path):
    text = path.read_text(encoding="utf-8")
    assert "KORENET_PG_CONNECTION_STRING" not in text
    assert "KORENET_CRM_PG_CONNECTION_STRING" not in text
    assert "POSTGRES_CONNECTION_STRING" not in text
    assert 'DATABASE = "KoreNetProd"' in text or "korenet_mssql" in text


# --------------------------------------------------------------------------
# RB-KORECHAIN-CONTRACT-REGISTRY-001
# --------------------------------------------------------------------------

_INTENT_REGISTRY = {
    "runbookId": "RB-KORECHAIN-CONTRACT-REGISTRY-001",
    "requestedAction": "REPOINT_CONTRACT_REGISTRY",
    "verificationOnly": False,
}


def _registry_router(update_rowcount=1, columns=None):
    columns = columns or [
        ("smart_contract_address", "nvarchar"),
        ("chain_id", "int"),
        ("status", "nvarchar"),
    ]

    def route(sql, params):
        if "INFORMATION_SCHEMA.COLUMNS" in sql:
            assert params == ("fabric", "instrument_registry")
            return columns, ["COLUMN_NAME", "DATA_TYPE"], -1
        if sql.startswith("SELECT * FROM [fabric].[instrument_registry]"):
            return [("0xold", 7777, "ACTIVE")], [c for c, _ in columns], -1
        if sql.startswith("UPDATE [fabric].[instrument_registry]"):
            return [], None, update_rowcount
        raise AssertionError(sql)

    return route


def _run_registry(registry, monkeypatch, tmp_path, *, execute, router, schema=None):
    reg = {
        "table": "instrument_registry",
        "match": {"smart_contract_address": "0xold", "chain_id": 7777},
        "set": {"smart_contract_address": "0xnew"},
        "expectedRows": 1,
    }
    if schema is not None:
        reg["schema"] = schema
    params = {
        "executionIntentObject": _INTENT_REGISTRY,
        "registrations": [reg],
        "execute": execute,
        "evidenceDir": str(tmp_path),
    }
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(params))
    monkeypatch.delenv("RUNBOOK_DISABLE_KORECHAIN_CONTRACT_REGISTRY", raising=False)
    conn = FakeConn(router)
    monkeypatch.setattr(
        registry, "_connection_string", lambda: "Server=tcp:x;Database=KoreNetProd"
    )
    monkeypatch.setattr(registry, "connect_sql", lambda raw: conn)
    return conn


def test_registry_dry_run_locks_with_binary_collation_and_rolls_back(
    registry, monkeypatch, tmp_path, capsys
):
    conn = _run_registry(
        registry, monkeypatch, tmp_path, execute=False, router=_registry_router()
    )
    registry.main()
    sqls = [s for s, _ in conn.cur.executed]
    select = next(s for s in sqls if s.startswith("SELECT * FROM"))
    assert "WITH (UPDLOCK, HOLDLOCK)" in select
    assert "[smart_contract_address] COLLATE Latin1_General_100_BIN2 = ?" in select
    assert "[chain_id] = ?" in select and "[chain_id] COLLATE" not in select
    assert not any(s.startswith("UPDATE") for s in sqls)
    assert conn.commits == 0 and conn.rollbacks == 1 and conn.closed
    assert json.loads(capsys.readouterr().out)["mode"] == "DRY_RUN"


def test_registry_legacy_public_schema_resolves_to_fabric(
    registry, monkeypatch, tmp_path
):
    conn = _run_registry(
        registry,
        monkeypatch,
        tmp_path,
        execute=False,
        router=_registry_router(),
        schema="public",
    )
    registry.main()
    assert conn.cur.executed[0][1] == ("fabric", "instrument_registry")


def test_registry_execute_commits_exact_update(registry, monkeypatch, tmp_path, capsys):
    conn = _run_registry(
        registry, monkeypatch, tmp_path, execute=True, router=_registry_router()
    )
    registry.main()
    update = next((s, p) for s, p in conn.cur.executed if s.startswith("UPDATE"))
    assert update[0].startswith(
        "UPDATE [fabric].[instrument_registry] SET [smart_contract_address] = ?"
    )
    assert update[1] == ("0xnew", "0xold", 7777)
    assert conn.commits == 1 and conn.rollbacks == 0
    summary = json.loads(capsys.readouterr().out)
    assert summary["mode"] == "EXECUTED"
    assert Path(summary["evidenceFile"]).is_file()


def test_registry_rowcount_mismatch_rolls_back(registry, monkeypatch, tmp_path):
    conn = _run_registry(
        registry,
        monkeypatch,
        tmp_path,
        execute=True,
        router=_registry_router(update_rowcount=2),
    )
    with pytest.raises(SystemExit):
        registry.main()
    assert conn.commits == 0 and conn.rollbacks == 1


def test_registry_refuses_column_absent_on_azure_sql(registry, monkeypatch, tmp_path):
    conn = _run_registry(
        registry,
        monkeypatch,
        tmp_path,
        execute=True,
        router=_registry_router(columns=[("smart_contract_address", "nvarchar")]),
    )
    with pytest.raises(SystemExit):
        registry.main()
    assert not any(s.startswith(("SELECT *", "UPDATE")) for s, _ in conn.cur.executed)
    assert conn.commits == 0 and conn.rollbacks == 1


def test_registry_intent_mismatch_fails_before_connecting(registry, monkeypatch):
    monkeypatch.setenv(
        "KORENET_RUNBOOK_PARAMETERS",
        json.dumps(
            {"executionIntentObject": {**_INTENT_REGISTRY, "verificationOnly": True}}
        ),
    )

    def boom(*_):
        raise AssertionError("must not connect")

    monkeypatch.setattr(registry, "connect_sql", boom)
    monkeypatch.setattr(registry, "_connection_string", boom)
    with pytest.raises(SystemExit):
        registry.main()


def test_registry_rejects_postgres_url(registry, monkeypatch):
    monkeypatch.setenv("KORENET_SQL_CONNECTION_STRING", "postgresql://u@h/db")
    with pytest.raises(SystemExit):
        registry._connection_string()


# --------------------------------------------------------------------------
# RB-KORENET-DATA-PRESERVE-001 + RB-KORENET-OMEGAFINAL-MIGRATION-001
# --------------------------------------------------------------------------

PAYMENT_ID = "9B2F1C1E-1111-4222-8333-444455556666"


def _estate(with_crm=True):
    tables = {
        ("fabric", "instrument_registry"): (
            ["id", "smart_contract_address", "status"],
            [
                (1, "0xABCDEF012345", "ACTIVE"),
                (2, None, "ACTIVE"),
                (3, "plain-text", "ACTIVE"),
            ],
        ),
        ("fabric", "Vaults"): (["Id", "Balance"], [("V1", Decimal("12.50"))]),
        ("fabric", "ShadowLedgerEntries"): (
            ["EntryId", "Amount", "Currency"],
            [("E1", Decimal("5.00"), "ZAR")],
        ),
    }
    if with_crm:
        tables[("crm", "crm_payments")] = (
            ["id", "amount", "currency", "status"],
            [(PAYMENT_ID, Decimal("1234.56"), "ZAR", "SETTLED")],
        )
        tables[("crm", "crm_payroll_employees")] = (
            ["id", "full_name", "email"],
            [("EMP1", "A Person", "a@example.test")],
        )
        tables[("crm", "crm_schema_migrations")] = (["id"], [("m1",)])
        tables[("crm", "crm_misc")] = (["id"], [("x1",)])
    return tables


def _preserve_intent():
    return {
        "runbookId": "RB-KORENET-DATA-PRESERVE-001",
        "requestedAction": "PRESERVE_KORENET_DATA_SOURCES",
        "verificationOnly": False,
    }


def test_preserve_exports_from_azure_sql_read_only(
    preserve, monkeypatch, tmp_path, capsys
):
    conn = FakeConn(FakeDb(_estate()))
    monkeypatch.setenv(
        "KORENET_RUNBOOK_PARAMETERS",
        json.dumps(
            {
                "executionIntentObject": _preserve_intent(),
                "execute": True,
                "evidenceDir": str(tmp_path),
            }
        ),
    )
    monkeypatch.setattr(preserve, "_connection_string", lambda: "Server=tcp:x")
    monkeypatch.setattr(preserve, "connect_sql", lambda raw: conn)
    preserve.main()
    summary = json.loads(capsys.readouterr().out)
    assert conn.commits == 0 and conn.rollbacks == 1 and conn.closed
    assert conn.readonly is True
    document = json.loads(Path(summary["evidenceFile"]).read_text(encoding="utf-8"))
    scanned = document["chainCoupledExports"]['"fabric"."instrument_registry"']
    # Only the row whose marker column carries a chain signal is exported.
    assert scanned["rowCount"] == 1
    assert scanned["rows"][0]["smart_contract_address"] == "0xABCDEF012345"
    assert document["integrityDigests"]['"fabric"."Vaults"']["rowCount"] == 1
    assert document["integrityDigests"]["ledger_accounts"] == {"status": "ABSENT"}
    assert set(document["crmExports"]) == {
        '"crm"."crm_misc"',
        '"crm"."crm_payments"',
        '"crm"."crm_payroll_employees"',
    }
    assert document["crmEmployeeSnapshot"]["columnCount"] == 3
    # The migration gate recomputes this digest over the file it reads back.
    canonical = json.dumps(
        document, sort_keys=True, default=str, allow_nan=False
    ).encode()
    assert hashlib.sha256(canonical).hexdigest() == summary["documentSha256"]


def test_preserve_fails_closed_without_crm_schema(preserve, monkeypatch):
    conn = FakeConn(FakeDb(_estate(with_crm=False)))
    monkeypatch.setenv(
        "KORENET_RUNBOOK_PARAMETERS",
        json.dumps({"executionIntentObject": _preserve_intent()}),
    )
    monkeypatch.setattr(preserve, "_connection_string", lambda: "Server=tcp:x")
    monkeypatch.setattr(preserve, "connect_sql", lambda raw: conn)
    with pytest.raises(SystemExit):
        preserve.main()
    assert conn.commits == 0 and conn.rollbacks == 1 and conn.closed


def test_preserve_scan_matches_postgres_case_insensitive_signal(preserve):
    assert preserve._SCAN_SIGNAL.search("0XabCDef12")
    assert preserve._SCAN_SIGNAL.search("KoreChain-7")
    assert preserve._SCAN_SIGNAL.search(preserve._as_text(Decimal("7777.00")))
    assert preserve._as_text(b"\x01\x02") == "\\x0102"
    assert not preserve._SCAN_SIGNAL.search("0x12345")


def _run_omegafinal(omegafinal, monkeypatch, tmp_path, tables):
    preserved = {"any": "snapshot"}
    preserve_file = tmp_path / "preserve.json"
    preserve_file.write_text(json.dumps(preserved), encoding="utf-8")
    preserve_sha = hashlib.sha256(
        json.dumps(preserved, sort_keys=True, default=str, allow_nan=False).encode()
    ).hexdigest()
    monkeypatch.chdir(REPO)
    monkeypatch.setenv(
        "KORENET_RUNBOOK_PARAMETERS",
        json.dumps(
            {
                "executionIntentObject": {
                    "runbookId": "RB-KORENET-OMEGAFINAL-MIGRATION-001",
                    "requestedAction": "MIGRATE_TO_OMEGAFINAL_STRUCTURES",
                    "verificationOnly": False,
                    "movesMoney": False,
                },
                "preserveEvidenceFile": str(preserve_file),
                "preserveEvidenceSha256": preserve_sha,
                "execute": True,
                "evidenceDir": str(tmp_path / "out"),
            }
        ),
    )
    conn = FakeConn(FakeDb(tables))
    monkeypatch.setattr(omegafinal, "_connection_string", lambda: "Server=tcp:x")
    monkeypatch.setattr(omegafinal, "connect_sql", lambda raw: conn)
    return conn


@pytest.mark.skipif(
    not (REPO / "config" / "blockchain" / "omegafinal-ledger-target.v1.json").is_file(),
    reason="target spec not in this checkout",
)
def test_omegafinal_pack_round_trips_into_journal_sha_match(
    omegafinal, journal, monkeypatch, tmp_path, capsys
):
    tables = _estate()
    conn = _run_omegafinal(omegafinal, monkeypatch, tmp_path, tables)
    omegafinal.main()
    summary = json.loads(capsys.readouterr().out)
    assert conn.commits == 0 and conn.rollbacks == 1
    pack = json.loads(Path(summary["evidenceFile"]).read_text(encoding="utf-8"))
    assert pack["sourceDataAuthority"] == "mssql-azure-sql"
    assert "postgresPostState" not in pack
    journal_rows = pack["structures"]["double_entry_journal"]
    crm_row = next(
        e for e in journal_rows if e["sourceTable"] == '"crm"."crm_payments"'
    )
    assert crm_row["status"] == "MIGRATED_UNPAIRED"
    assert [r["sourceTable"] for r in pack["structures"]["operational_record"]] == [
        '"crm"."crm_misc"'
    ]

    # The journal repair re-reads the same Azure SQL row and must reproduce the
    # pack's sourceRowSha256 exactly.
    entry = dict(crm_row, journalId=None, amount=None, currency=None)
    resolved, missing = journal.resolve_unrepairable(
        [entry], {"fabric": FakeConn(FakeDb(tables))}
    )
    assert missing == []
    amount, ccy, rid = resolved[crm_row["sourceRowSha256"]]
    # exact Decimal (was float) — journal repair never converts money via float
    assert isinstance(amount, Decimal)
    assert (amount, ccy, rid) == (Decimal("1234.56"), "ZAR", PAYMENT_ID)


# --------------------------------------------------------------------------
# RB-JOURNAL-REPAIR-MASTER-VAULT-001
# --------------------------------------------------------------------------


def test_journal_legacy_sha_only_row_stays_unrepairable(journal):
    entry = {
        "journalId": None,
        "sourceTable": 'korenet_crm.public."crm_payments"',
        "sourceRowSha256": "f" * 64,
    }
    conn = FakeConn(FakeDb(_estate()))
    resolved, missing = journal.resolve_unrepairable([entry], {"fabric": conn})
    assert resolved == {}
    assert missing[0]["reason"] == journal._LEGACY_SHA_REASON
    assert conn.cur.executed == []  # no table scan for an unreproducible hash


def test_journal_legacy_label_resolves_by_journal_id_on_crm_schema(journal):
    entry = {
        "journalId": PAYMENT_ID.lower(),
        "sourceTable": 'korenet_crm.public."crm_payments"',
        "sourceRowSha256": "a" * 64,
    }
    conn = FakeConn(FakeDb(_estate()))
    resolved, missing = journal.resolve_unrepairable([entry], {"fabric": conn})
    assert missing == []
    assert resolved["a" * 64] == (Decimal("1234.56"), "ZAR", PAYMENT_ID.lower())
    lookup = next(s for s, _ in conn.cur.executed if s.startswith("SELECT *"))
    assert lookup.startswith("SELECT * FROM [crm].[crm_payments] t")


def test_journal_dry_run_never_writes(journal, monkeypatch, tmp_path, capsys):
    pack = {
        "structures": {
            "double_entry_journal": [
                {
                    "journalId": "J1",
                    "amount": "10.00",
                    "currency": "ZAR",
                    "status": "MIGRATED_UNPAIRED",
                    "sourceTable": '"fabric"."ShadowLedgerEntries"',
                    "sourceRowSha256": "b" * 64,
                }
            ]
        }
    }
    (tmp_path / "omegafinal-migration-0001.json").write_text(
        json.dumps(pack), encoding="utf-8"
    )
    monkeypatch.setattr(
        journal, "MIGRATION_PACK_GLOB", str(tmp_path / "omegafinal-migration-*.json")
    )
    monkeypatch.setenv(
        "KORENET_RUNBOOK_PARAMETERS",
        json.dumps(
            {
                "executionIntentObject": {
                    "runbookId": "RB-JOURNAL-REPAIR-MASTER-VAULT-001",
                    "requestedAction": "REPAIR_UNPAIRED_JOURNAL_ENTRIES_FROM_MASTER_VAULT",
                    "verificationOnly": False,
                }
            }
        ),
    )
    monkeypatch.delenv("RUNBOOK_DISABLE_JOURNAL_REPAIR_MASTER_VAULT", raising=False)

    def route(sql, params):
        if "INFORMATION_SCHEMA.TABLES" in sql:
            return [(0,)], ["n"], -1
        if "INFORMATION_SCHEMA.COLUMNS" in sql:
            return [(64,)], ["n"], -1
        if "FROM [fabric].[VaultBalances]" in sql:
            return (
                [("V1", "ZAR", Decimal("1.00"))],
                ["VaultId", "Currency", "AvailableBalance"],
                -1,
            )
        raise AssertionError(sql)

    conn = FakeConn(route)
    monkeypatch.setitem(
        sys.modules, "korenet_mssql", types.SimpleNamespace(connect=lambda: conn)
    )
    assert journal.main() == 0
    result = json.loads(capsys.readouterr().out)
    assert result["status"] == "DRY_RUN"
    assert result["vaultGapsDetected"] == 1 and result["vaultGapPairsPosted"] == 0
    assert not any(
        s.lstrip().startswith(("INSERT", "ALTER", "UPDATE"))
        for s, _ in conn.cur.executed
    )
    assert conn.commits == 0 and conn.rollbacks == 1
    assert conn.converters == [-155]


def test_journal_intent_mismatch_fails_before_connecting(journal, monkeypatch):
    monkeypatch.setenv(
        "KORENET_RUNBOOK_PARAMETERS", json.dumps({"executionIntentObject": {}})
    )
    monkeypatch.setitem(sys.modules, "korenet_mssql", None)  # import would fail
    with pytest.raises(SystemExit):
        journal.main()


# --------------------------------------------------------------------------
# RB-ONBOARDING-BACKFILL-PURGE-001
# --------------------------------------------------------------------------


class PurgeDb:
    def __init__(self, *, external=0, child_rows=2):
        self.deleted = False
        self.external = external
        self.child_rows = child_rows

    def __call__(self, sql, params):
        if sql.startswith("SELECT COUNT(*) FROM [fabric]."):
            if "WHERE" not in sql:
                return [(10,)], ["n"], -1
            if len(params) == 9:  # external-domain guard
                return [(self.external,)], ["n"], -1
            return [(0 if self.deleted else 2,)], ["n"], -1
        if sql.startswith("SELECT [ApplicationId] FROM [fabric]."):
            return [("A1",), ("A2",)], ["ApplicationId"], -1
        if "sys.foreign_key_columns" in sql:
            if params == ("fabric.bank_applications",):
                return (
                    [("fabric", "bank_application_documents", "ApplicationId")],
                    ["s", "t", "c"],
                    -1,
                )
            return [], ["s", "t", "c"], -1
        if "INFORMATION_SCHEMA.COLUMNS" in sql:
            assert params == ("fabric",)
            return (
                [
                    ("bank_applications", "ApplicationId"),
                    ("kyc_sweeps", "ApplicationId"),
                ],
                ["t", "c"],
                -1,
            )
        if sql.startswith("DELETE FROM"):
            ids = json.loads(params[0])
            if "[bank_applications]" in sql or "[entity_applications]" in sql:
                if "[entity_applications]" in sql:
                    self.deleted = True
                return [], None, len(ids)
            return [], None, self.child_rows
        raise AssertionError(sql)


def _purge_env(monkeypatch, execute):
    monkeypatch.setenv("KORENET_RUNBOOK_ID", "RB-ONBOARDING-BACKFILL-PURGE-001")
    monkeypatch.setenv(
        "KORENET_CONFIRMATION_PHRASE",
        "CONFIRM RUNBOOK EXECUTION: RB-ONBOARDING-BACKFILL-PURGE-001",
    )
    monkeypatch.setenv(
        "KORENET_RUNBOOK_PARAMETERS",
        json.dumps({"execute": execute, "expectedBank": 2, "expectedEntity": 2}),
    )


def test_purge_execute_deletes_in_fabric_with_json_id_sets(purge, monkeypatch, capsys):
    _purge_env(monkeypatch, execute=True)
    db = PurgeDb()
    conns = []

    def connect(readonly):
        conn = FakeConn(db)
        conns.append((readonly, conn))
        return conn

    monkeypatch.setattr(purge, "_connect", connect)
    assert purge.main() == 0
    out = json.loads(capsys.readouterr().out)
    assert out["delete"]["committed"] is True
    write = conns[-1][1]
    assert conns[-1][0] is False and write.commits == 1
    deletes = [(s, p) for s, p in write.cur.executed if s.startswith("DELETE")]
    assert deletes[0][0].startswith(
        "DELETE FROM [fabric].[bank_application_documents] WHERE [ApplicationId] IN "
        "(SELECT [value] FROM OPENJSON(?))"
    )
    assert json.loads(deletes[0][1][0]) == ["A1", "A2"]
    assert any(s.startswith("DELETE FROM [fabric].[kyc_sweeps]") for s, _ in deletes)
    predicate = next(
        s for s, p in write.cur.executed if s.startswith("SELECT [ApplicationId]")
    )
    assert (
        "DATALENGTH([SubmittedByEmail]) = DATALENGTH(RTRIM([SubmittedByEmail]))"
        in predicate
    )


def test_purge_external_domain_aborts_before_any_delete(purge, monkeypatch, capsys):
    _purge_env(monkeypatch, execute=True)
    conns = []

    def connect(readonly):
        conn = FakeConn(PurgeDb(external=1))
        conns.append(conn)
        return conn

    monkeypatch.setattr(purge, "_connect", connect)
    assert purge.main() == 5
    assert json.loads(capsys.readouterr().out)["status"] == "ABORTED"
    assert len(conns) == 1  # dry-run only; the write connection never opened
    assert not any(s.startswith("DELETE") for s, _ in conns[0].cur.executed)


def test_purge_parent_count_mismatch_rolls_back(purge, monkeypatch, capsys):
    _purge_env(monkeypatch, execute=True)
    db = PurgeDb()
    original = db.__call__

    def short_parent(sql, params):
        rows, cols, count = original(sql, params)
        if sql.startswith("DELETE FROM [fabric].[bank_applications]"):
            return rows, cols, count - 1
        return rows, cols, count

    conns = []

    def connect(readonly):
        conn = FakeConn(short_parent)
        conns.append(conn)
        return conn

    monkeypatch.setattr(purge, "_connect", connect)
    assert purge.main() == 6
    write = conns[-1]
    assert write.commits == 0 and write.rollbacks == 1


def test_purge_phrase_mismatch_never_connects(purge, monkeypatch, capsys):
    _purge_env(monkeypatch, execute=True)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", "confirm")

    def boom(readonly):
        raise AssertionError("must not connect")

    monkeypatch.setattr(purge, "_connect", boom)
    assert purge.main() == 3


def test_purge_rejects_postgres_url(purge, monkeypatch):
    monkeypatch.setenv("KORENET_SQL_CONNECTION_STRING", "postgres://u@h/db")
    with pytest.raises(RuntimeError, match="PostgreSQL is retired"):
        purge._connect(readonly=True)


# --------------------------------------------------------------------------
# Scripts/ops/_verify_deutsche_vault_db.py
# --------------------------------------------------------------------------


def test_verifier_reads_fabric_tables_as_decimals(verifier, monkeypatch, capsys):
    def route(sql, params):
        assert params == ("KORE-USDT-VAULT-20B-DEUTSCHE",)
        if "[fabric].[Vaults]" in sql:
            return (
                [("KORE-USDT-VAULT-20B-DEUTSCHE", "USDT", Decimal("20000000000.00"))],
                ["a", "b", "c"],
                -1,
            )
        if "[fabric].[VaultBalances]" in sql:
            return (
                [("KORE-USDT-VAULT-20B-DEUTSCHE", "USDT", Decimal("9999.99"))],
                ["a", "b", "c"],
                -1,
            )
        raise AssertionError(sql)

    conn = FakeConn(route)
    fake_env = types.SimpleNamespace(
        connect=lambda *a, **k: conn,
        try_sql_connection_string=lambda env=None: "Server=tcp:x;Database=KoreNetProd",
    )
    monkeypatch.setitem(sys.modules, "_sql_env", fake_env)
    assert verifier.main() == 1  # 9999.99 < 10000 exactly
    out = json.loads(capsys.readouterr().out)
    assert out["vaultBalancesRow"]["available"] == "9999.99"
    assert conn.commits == 0 and conn.rollbacks == 1


def test_verifier_refuses_npgsql_style_connection(verifier, monkeypatch):
    fake_env = types.SimpleNamespace(
        try_sql_connection_string=lambda env=None: "Host=db;Database=korenet_fabric;Username=u",
    )
    monkeypatch.setitem(sys.modules, "_sql_env", fake_env)
    with pytest.raises(SystemExit):
        verifier._load_conn()
