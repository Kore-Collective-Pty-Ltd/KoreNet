from __future__ import annotations

import importlib.util
import json
import re
import uuid
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "Scripts" / "rb_crm_sql_schema_align_001.py"
MIGRATION_002 = ROOT / "services/crm-portal/migrations/002_crm_prod_alignment.sql"
MIGRATION_004 = ROOT / "services/crm-portal/migrations/004_crm_pnr_go_live_anchor.sql"
LOCALDB = (
    "DRIVER={ODBC Driver 17 for SQL Server};"
    "SERVER=(localdb)\\MSSQLLocalDB;Trusted_Connection=yes;"
)
LEGACY_ID = "6F9619FF-8B86-D011-B42D-00C04FC964FF"


def load_module():
    spec = importlib.util.spec_from_file_location("crm_schema_align_runbook", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def base_parameters(module, **overrides) -> dict:
    parameters = {
        **module.migration_hashes(ROOT),
        "executionIntentObject": {"runbookId": module.RUNBOOK_ID, "movesMoney": False},
    }
    parameters.update(overrides)
    return parameters


def test_migrations_parse_to_67_reviewed_columns_and_exclude_legacy() -> None:
    module = load_module()
    inspected = module.inspect_migrations(ROOT)
    columns = inspected["columns"]
    assert len(columns) == 67
    per_table = {table: 0 for table in module.TARGET_TABLES}
    for spec in columns:
        per_table[spec["table"]] += 1
    assert per_table == {
        "crm_card_fund_settlements": 5,
        "crm_enterprise_sovereign_ncd": 62,
    }
    assert {spec["type"] for spec in columns} <= {
        "datetimeoffset(6)",
        "nvarchar(max)",
        "bit",
        "uniqueidentifier",
    }


def test_rejects_hash_drift_for_each_migration() -> None:
    module = load_module()
    for key in ("migration002Sha256", "migration004Sha256"):
        with pytest.raises(module.ValidationError, match=key):
            module.validate_parameters(base_parameters(module, **{key: "0" * 64}), ROOT)


def test_oauth_schema_is_explicitly_opt_in_and_hash_bound_before_connecting() -> None:
    module = load_module()
    assert (
        module.validate_parameters(base_parameters(module), ROOT)[
            "includeOauthEphemera"
        ]
        is False
    )
    oauth_hash = module._sha256(ROOT / module.MIGRATION_005_PATH)
    with pytest.raises(module.ValidationError, match="requires includeOauthEphemera"):
        module.validate_parameters(
            base_parameters(module, migration005Sha256=oauth_hash), ROOT
        )
    intent = {
        "runbookId": module.RUNBOOK_ID,
        "movesMoney": False,
        "includeOauthEphemera": True,
    }
    with pytest.raises(module.ValidationError, match="migration005Sha256"):
        module.validate_parameters(
            base_parameters(module, executionIntentObject=intent), ROOT
        )
    params = base_parameters(
        module, executionIntentObject=intent, migration005Sha256=oauth_hash
    )
    config = module.validate_parameters(params, ROOT)
    assert config["includeOauthEphemera"] is True
    assert config["hashes"]["migration005Sha256"] == oauth_hash
    params["migration005Sha256"] = "0" * 64

    def unavailable(server, database):
        raise AssertionError("must not connect for a bad migration hash")

    code, event = module.run(params, ROOT, "fixture-oauth-hash", connect=unavailable)
    assert code == 4
    assert event["result"] == "REJECTED"


def test_both_executor_catalogs_advertise_optional_oauth_migration_hash() -> None:
    source = (ROOT / "Tools/runbook-executor/src/index.ts").read_text(encoding="utf-8")
    entries = re.findall(
        r"runbookId: CRM_SQL_SCHEMA_ALIGN_RUNBOOK_ID,[\s\S]*?optionalParams: \[([^\]]+)\]",
        source,
    )
    assert len(entries) == 2
    assert all("'migration005Sha256'" in entry for entry in entries)
    assert all("'migration007Sha256'" in entry for entry in entries)


def _card_pci_intent(module) -> dict:
    return {
        "runbookId": module.RUNBOOK_ID,
        "movesMoney": False,
        "includeCardPciConstraints": True,
    }


def test_card_pci_migration_is_explicitly_opt_in_and_hash_bound() -> None:
    module = load_module()
    assert (
        module.validate_parameters(base_parameters(module), ROOT)[
            "includeCardPciConstraints"
        ]
        is False
    )
    pci_hash = module._sha256(ROOT / module.MIGRATION_007_PATH)
    with pytest.raises(
        module.ValidationError, match="requires includeCardPciConstraints"
    ):
        module.validate_parameters(
            base_parameters(module, migration007Sha256=pci_hash), ROOT
        )
    with pytest.raises(module.ValidationError, match="migration007Sha256"):
        module.validate_parameters(
            base_parameters(module, executionIntentObject=_card_pci_intent(module)),
            ROOT,
        )
    params = base_parameters(
        module,
        executionIntentObject=_card_pci_intent(module),
        migration007Sha256=pci_hash,
    )
    assert (
        module.validate_parameters(params, ROOT)["hashes"]["migration007Sha256"]
        == pci_hash
    )
    params["migration007Sha256"] = "0" * 64

    def unavailable(server, database):
        raise AssertionError("must not connect for a bad migration hash")

    code, event = module.run(params, ROOT, "fixture-pci-hash", connect=unavailable)
    assert (code, event["result"]) == (4, "REJECTED")


@pytest.mark.parametrize(
    "tamper",
    [
        lambda sql: sql + "\nUPDATE crm.crm_cards SET status = N'CLOSED';",
        lambda sql: sql + "\nUPDATE crm.crm_beneficiaries SET card_cvv = NULL;",
        lambda sql: sql + "\nDELETE FROM crm.crm_cards;",
        lambda sql: sql.replace("CK_crm_cards_no_cvv_full_pan", "CK_other"),
    ],
)
def test_card_pci_static_validation_rejects_out_of_scope_changes(
    tmp_path, tamper
) -> None:
    module = load_module()
    assert "CK_crm_cards_no_cvv_full_pan" in module.inspect_card_pci_migration(ROOT)
    target = tmp_path / module.MIGRATION_007_PATH
    target.parent.mkdir(parents=True)
    target.write_text(
        tamper((ROOT / module.MIGRATION_007_PATH).read_text(encoding="utf-8")),
        encoding="utf-8",
    )
    with pytest.raises(module.ValidationError, match="migration 007"):
        module.inspect_card_pci_migration(tmp_path)


def test_rejects_unknown_parameters_and_wrong_intent() -> None:
    module = load_module()
    with pytest.raises(module.ValidationError, match="unsupported"):
        module.validate_parameters(base_parameters(module, dropLegacy=True), ROOT)
    with pytest.raises(module.ValidationError, match="executionIntentObject"):
        module.validate_parameters(
            base_parameters(
                module,
                executionIntentObject={
                    "runbookId": module.RUNBOOK_ID,
                    "movesMoney": True,
                },
            ),
            ROOT,
        )


def test_hash_mismatch_refused_before_any_connection() -> None:
    module = load_module()

    def factory(server, database):  # pragma: no cover - must not be called
        raise AssertionError("connection attempted despite hash mismatch")

    code, event = module.run(
        base_parameters(module, migration002Sha256="f" * 64, execute=True),
        ROOT,
        "corr-hash",
        connect=factory,
    )
    assert code == 4
    assert event["status"] == "FAIL" and event["result"] == "REJECTED"


@pytest.mark.parametrize(
    "credential_fragment",
    [
        "UID=sa;PWD=secret",
        "Password=secret",
        "Authentication=ActiveDirectoryPassword",
        "User ID=sa",
    ],
)
def test_password_dsn_refused(monkeypatch, credential_fragment: str) -> None:
    module = load_module()
    dsn = (
        "Server=tcp:korenet-sql-san-prod.database.windows.net,1433;"
        f"Database=KoreNetProd;{credential_fragment};"
    )
    with pytest.raises(module.ValidationError, match="Entra token"):
        module.validate_connection_string(
            dsn, module.DEFAULT_EXPECTED_SERVER, module.DEFAULT_EXPECTED_DATABASE
        )
    monkeypatch.setenv(module.CONNECTION_BINDING, dsn)
    code, event = module.run(base_parameters(module), ROOT, "corr-pwd")
    assert code == 4
    assert event["result"] == "REJECTED"
    assert "secret" not in json.dumps(event)


def test_connection_binding_must_match_parameter_target() -> None:
    module = load_module()
    ok = module.validate_connection_string(
        "Server=tcp:korenet-sql-san-prod.database.windows.net,1433;Database=KoreNetProd;",
        module.DEFAULT_EXPECTED_SERVER,
        module.DEFAULT_EXPECTED_DATABASE,
    )
    assert ok == ("korenet-sql-san-prod.database.windows.net", "KoreNetProd")
    with pytest.raises(module.ValidationError, match="differs from sqlServer"):
        module.validate_connection_string(
            "Server=tcp:other.database.windows.net;Database=KoreNetProd;",
            module.DEFAULT_EXPECTED_SERVER,
            module.DEFAULT_EXPECTED_DATABASE,
        )
    with pytest.raises(module.ValidationError, match="differs from database"):
        module.validate_connection_string(
            "Server=tcp:korenet-sql-san-prod.database.windows.net;Database=korenet_fabric;",
            module.DEFAULT_EXPECTED_SERVER,
            module.DEFAULT_EXPECTED_DATABASE,
        )


def test_binding_mismatch_with_parameters_refused_before_connecting(
    monkeypatch,
) -> None:
    module = load_module()
    monkeypatch.setenv(
        module.CONNECTION_BINDING,
        "Server=tcp:korenet-sql-san-prod.database.windows.net,1433;Database=KoreNetProd;",
    )
    code, event = module.run(
        base_parameters(module, database="KoreNetStaging"), ROOT, "corr-mismatch"
    )
    assert code == 4
    assert event["result"] == "REJECTED"
    assert "differs from database" in event["reason"]


def test_parameter_validation_for_target() -> None:
    module = load_module()
    config = module.validate_parameters(base_parameters(module), ROOT)
    assert config["sqlServer"] == "korenet-sql-san-prod.database.windows.net"
    assert config["database"] == "KoreNetProd"
    for bad in (
        "Korenet-sql-san-prod.database.windows.net",
        "korenet-sql-san-prod.database.windows.net;Database=x",
        "evil.example.com",
        "korenet.sub.database.windows.net",
    ):
        with pytest.raises(module.ValidationError, match="sqlServer"):
            module.validate_parameters(base_parameters(module, sqlServer=bad), ROOT)
    with pytest.raises(module.ValidationError, match="database"):
        module.validate_parameters(base_parameters(module, database="Prod;DROP"), ROOT)


def test_odbc_driver_prefers_18_then_17() -> None:
    module = load_module()
    both = ["ODBC Driver 17 for SQL Server", "ODBC Driver 18 for SQL Server"]
    assert module.select_odbc_driver(both) == "ODBC Driver 18 for SQL Server"
    assert module.select_odbc_driver(["ODBC Driver 17 for SQL Server"]) == (
        "ODBC Driver 17 for SQL Server"
    )
    with pytest.raises(module.ValidationError, match="ODBC driver"):
        module.select_odbc_driver(["SQL Server"])


def test_no_env_builds_secret_free_dsn_and_uses_entra_token(monkeypatch) -> None:
    import sys
    import types

    module = load_module()
    monkeypatch.delenv(module.CONNECTION_BINDING, raising=False)
    calls: dict = {}

    fake_pyodbc = types.ModuleType("pyodbc")
    fake_pyodbc.drivers = lambda: ["SQL Server", "ODBC Driver 17 for SQL Server"]

    def fake_connect(conn_str, attrs_before=None, autocommit=False):
        calls.update(conn_str=conn_str, attrs=attrs_before, autocommit=autocommit)
        return "connection"

    fake_pyodbc.connect = fake_connect

    class FakeCredential:
        def __init__(self, **kwargs):
            calls["credential_kwargs"] = kwargs

        def get_token(self, scope):
            calls["scope"] = scope
            return types.SimpleNamespace(token="entra-token")

        def close(self):
            calls["closed"] = True

    fake_azure = types.ModuleType("azure")
    fake_identity = types.ModuleType("azure.identity")
    fake_identity.DefaultAzureCredential = FakeCredential
    fake_azure.identity = fake_identity
    monkeypatch.setitem(sys.modules, "pyodbc", fake_pyodbc)
    monkeypatch.setitem(sys.modules, "azure", fake_azure)
    monkeypatch.setitem(sys.modules, "azure.identity", fake_identity)

    connection, credential = module._connect(
        module.DEFAULT_EXPECTED_SERVER, module.DEFAULT_EXPECTED_DATABASE
    )
    assert connection == "connection" and isinstance(credential, FakeCredential)
    assert calls["conn_str"] == (
        "Driver={ODBC Driver 17 for SQL Server};"
        "Server=tcp:korenet-sql-san-prod.database.windows.net,1433;Database=KoreNetProd;"
        "Encrypt=yes;TrustServerCertificate=no;Connection Timeout=30;"
    )
    lowered = calls["conn_str"].lower()
    assert not any(
        key in lowered for key in ("pwd=", "password", "uid=", "authentication")
    )
    assert calls["autocommit"] is True
    assert calls["scope"] == module.TOKEN_SCOPE
    token_raw = "entra-token".encode("utf-16-le")
    assert calls["attrs"] == {1256: len(token_raw).to_bytes(4, "little") + token_raw}
    assert (
        module.resolve_target(
            module.DEFAULT_EXPECTED_SERVER, module.DEFAULT_EXPECTED_DATABASE
        )["source"]
        == "parameters"
    )


class _FakeCursor:
    def __init__(self, row):
        self.row = row
        self.sql = None

    def execute(self, sql, params=()):
        self.sql = sql
        return self

    def fetchone(self):
        return self.row


class _FakeConnection:
    def __init__(self, row):
        self.cursor_obj = _FakeCursor(row)

    def cursor(self):
        return self.cursor_obj


def test_verify_target_compares_short_azure_server_name() -> None:
    module = load_module()
    connection = _FakeConnection(("KORENET-SQL-SAN-PROD", "KoreNetProd"))
    assert module.verify_target(
        connection, module.DEFAULT_EXPECTED_SERVER, "KoreNetProd"
    ) == {"server": "KORENET-SQL-SAN-PROD", "database": "KoreNetProd"}
    with pytest.raises(module.ValidationError, match="connected server"):
        module.verify_target(
            _FakeConnection(("korenet-sql-san-dev", "KoreNetProd")),
            module.DEFAULT_EXPECTED_SERVER,
            "KoreNetProd",
        )
    with pytest.raises(module.ValidationError, match="connected database"):
        module.verify_target(
            _FakeConnection(("korenet-sql-san-prod", "master")),
            module.DEFAULT_EXPECTED_SERVER,
            "KoreNetProd",
        )


def test_permission_check_reports_principal_and_fails_closed() -> None:
    module = load_module()
    granted = _FakeConnection(("mi-runbook-executor", 1, 1, 1, 1))
    evidence = module.check_permissions(granted)
    assert evidence["principal"] == "mi-runbook-executor"
    assert evidence["permissions"] == {
        "crmSchemaAlter": 1,
        "databaseCreateTable": 1,
        "crmSchemaSelect": 1,
    }
    assert "HAS_PERMS_BY_NAME(N'crm', N'SCHEMA', N'ALTER')" in granted.cursor_obj.sql
    assert (
        "HAS_PERMS_BY_NAME(NULL, N'DATABASE', N'CREATE TABLE')"
        in granted.cursor_obj.sql
    )
    assert "SUSER_SNAME()" in granted.cursor_obj.sql
    for row, missing in (
        (("mi-runbook-executor", 1, 0, 1, 1), "crmSchemaAlter"),
        (("mi-runbook-executor", 1, 1, 0, 1), "databaseCreateTable"),
        (("mi-runbook-executor", 1, 1, 1, 0), "crmSchemaSelect"),
        (("mi-runbook-executor", 0, None, 1, None), "crmSchemaAlter"),
    ):
        with pytest.raises(
            module.MissingPermissionError, match="MISSING_PERMISSION"
        ) as info:
            module.check_permissions(_FakeConnection(row))
        assert missing in str(info.value)
        assert info.value.error_code == "MISSING_PERMISSION"
        assert info.value.evidence["principal"] == "mi-runbook-executor"


def test_main_rejects_wrong_confirmation_phrase(monkeypatch) -> None:
    module = load_module()
    monkeypatch.setenv("KORENET_RUNBOOK_ID", module.RUNBOOK_ID)
    monkeypatch.setenv(
        "KORENET_CONFIRMATION_PHRASE", "CONFIRM RUNBOOK EXECUTION: OTHER"
    )
    monkeypatch.setenv(
        "KORENET_RUNBOOK_PARAMETERS", json.dumps(base_parameters(module))
    )
    assert module.main() == 3


def test_spec_contract() -> None:
    yaml = pytest.importorskip("yaml")
    spec = yaml.safe_load(
        (ROOT / "config/runbooks/RB-CRM-SQL-SCHEMA-ALIGN-001.yaml").read_text(
            encoding="utf-8"
        )
    )
    assert spec["runbookId"] == "RB-CRM-SQL-SCHEMA-ALIGN-001"
    assert spec["risk"] == "HIGH"
    assert (
        spec["confirmationPhrase"]
        == "CONFIRM RUNBOOK EXECUTION: RB-CRM-SQL-SCHEMA-ALIGN-001"
    )
    contract = spec["contract"]
    assert contract["movesMoney"] is False
    assert contract["submitsBankInstructions"] is False
    for key in (
        "idempotent",
        "pnrPreflightRequired",
        "approvalEnvelopeRequired",
        "executionIntentRequired",
        "confirmationPhraseRequired",
        "dryRunByDefault",
    ):
        assert contract[key] is True, key
    assert contract["passwordAuthenticationAllowed"] is False
    assert (
        spec["implementation"]["connectionBinding"]
        == "KORENET_CRM_SQL_CONNECTION_STRING"
    )


def test_executor_registers_discovers_dispatches_and_packages_runbook() -> None:
    executor = (ROOT / "Tools/runbook-executor/src/index.ts").read_text(
        encoding="utf-8"
    )
    registry = (ROOT / "Tools/runbook-executor/src/scriptRunbookRegistry.ts").read_text(
        encoding="utf-8"
    )
    dockerfile = (ROOT / "Tools/runbook-executor/Dockerfile").read_text(
        encoding="utf-8"
    )
    stage = (ROOT / "Scripts/deploy/stage-runbook-executor-context.ps1").read_text(
        encoding="utf-8"
    )

    assert (
        "const CRM_SQL_SCHEMA_ALIGN_RUNBOOK_ID = 'RB-CRM-SQL-SCHEMA-ALIGN-001'"
        in executor
    )
    assert executor.count("runbookId: CRM_SQL_SCHEMA_ALIGN_RUNBOOK_ID") == 2
    assert "runbookId === CRM_SQL_SCHEMA_ALIGN_RUNBOOK_ID" in executor
    assert "RUNBOOK_DISABLE_CRM_SQL_SCHEMA_ALIGN" in executor
    assert "Scripts', 'rb_crm_sql_schema_align_001.py" in executor
    assert "CONFIRM RUNBOOK EXECUTION: RB-CRM-SQL-SCHEMA-ALIGN-001" in executor
    assert (
        "'RB-CRM-SQL-SCHEMA-ALIGN-001': 'Scripts/rb_crm_sql_schema_align_001.py'"
        in registry
    )
    for path in (
        "Scripts/rb_crm_sql_schema_align_001.py",
        "config/runbooks/RB-CRM-SQL-SCHEMA-ALIGN-001.yaml",
        "services/crm-portal/migrations/002_crm_prod_alignment.sql",
        "services/crm-portal/migrations/004_crm_pnr_go_live_anchor.sql",
        "services/crm-portal/migrations/007_crm_card_no_cvv_full_pan.sql",
    ):
        assert f"COPY {path} ./{path}" in dockerfile
        assert f'"{path}"' in stage


# --------------------------------------------------------------------------
# Real SQL Server (LocalDB) execution against a production-shaped crm schema.
# --------------------------------------------------------------------------

FIXTURE_DDL = [
    "CREATE SCHEMA crm",
    """CREATE TABLE crm.crm_card_fund_settlements (
        id UNIQUEIDENTIFIER NOT NULL PRIMARY KEY DEFAULT NEWID(),
        amount_cents BIGINT NOT NULL,
        currency NVARCHAR(3) NOT NULL,
        created_at DATETIME2(6) NOT NULL DEFAULT SYSUTCDATETIME())""",
    """CREATE TABLE crm.crm_enterprise_sovereign_ncd (
        id UNIQUEIDENTIFIER NOT NULL PRIMARY KEY DEFAULT NEWID(),
        isin NVARCHAR(32) NULL,
        cusip NVARCHAR(MAX) NULL,
        notes NVARCHAR(MAX) NULL)""",
    """CREATE TABLE crm.crm_pnr_go_live_state (
        id UNIQUEIDENTIFIER NOT NULL PRIMARY KEY,
        state NVARCHAR(64) NOT NULL,
        kill_switch_armed BIT NOT NULL,
        updated_at DATETIME2(6) NULL)""",
    "INSERT INTO crm.crm_card_fund_settlements (amount_cents, currency) VALUES (125000, N'USD')",
    "INSERT INTO crm.crm_enterprise_sovereign_ncd (isin, cusip, notes) "
    "VALUES (N'ZAE000000001', N'CUSIP0001', N'existing'), (N'ZAE000000002', NULL, NULL)",
    f"INSERT INTO crm.crm_pnr_go_live_state (id, state, kill_switch_armed, updated_at) "
    f"VALUES ('{LEGACY_ID}', N'Armed', 0, '2026-10-12T08:00:00')",
]


@pytest.fixture()
def localdb():
    pyodbc = pytest.importorskip("pyodbc")
    try:
        master = pyodbc.connect(
            LOCALDB + "DATABASE=master;", autocommit=True, timeout=30
        )
    except pyodbc.Error as exc:
        pytest.skip(f"SQL Server LocalDB unavailable: {exc}")
    name = f"crm_align_rb_{uuid.uuid4().hex[:12]}"
    master.cursor().execute(f"CREATE DATABASE [{name}]")
    opened = []

    def connect():
        connection = pyodbc.connect(LOCALDB + f"DATABASE={name};", autocommit=True)
        opened.append(connection)
        return connection

    try:
        setup = connect()
        for statement in FIXTURE_DDL:
            setup.cursor().execute(statement)
        server_name = setup.cursor().execute("SELECT @@SERVERNAME").fetchone()[0]
        yield {"name": name, "server": server_name, "connect": connect}
    finally:
        for connection in opened:
            try:
                connection.close()
            except Exception:
                pass
        master.cursor().execute(
            f"IF DB_ID(N'{name}') IS NOT NULL BEGIN "
            f"ALTER DATABASE [{name}] SET SINGLE_USER WITH ROLLBACK IMMEDIATE; "
            f"DROP DATABASE [{name}]; END"
        )
        master.close()


def _factory(db):
    def factory(server, database):
        return db["connect"](), None

    return factory


def _params(module, db, execute: bool) -> dict:
    # LocalDB's @@SERVERNAME is "HOST\\LOCALDB#..."; map it to the short label an
    # Azure SQL server reports so the real verify_target comparison is exercised.
    original = module.__dict__.setdefault(
        "_original_server_identity", module._server_identity
    )

    def server_identity(connection):
        server_name, database = original(connection)
        assert server_name == db["server"]
        return "localdb", database

    module._server_identity = server_identity
    return base_parameters(
        module,
        execute=execute,
        database=db["name"],
        sqlServer="localdb.database.windows.net",
    )


def _columns(connection, table: str) -> set[str]:
    rows = (
        connection.cursor()
        .execute(
            "SELECT name FROM sys.columns WHERE object_id = OBJECT_ID(?, N'U')",
            (f"crm.{table}",),
        )
        .fetchall()
    )
    return {row[0] for row in rows}


def _legacy(connection):
    return tuple(
        connection.cursor()
        .execute(
            "SELECT CAST(id AS NVARCHAR(36)), state, kill_switch_armed FROM crm.crm_pnr_go_live_state"
        )
        .fetchall()[0]
    )


def test_localdb_dry_run_makes_no_changes(localdb) -> None:
    module = load_module()
    probe = localdb["connect"]()
    before_ncd = _columns(probe, "crm_enterprise_sovereign_ncd")
    code, event = module.run(
        _params(module, localdb, False), ROOT, "corr-dry", _factory(localdb)
    )
    assert code == 0, event
    assert event["status"] == "PASS" and event["mode"] == "DRY_RUN"
    assert len(event["before"]["alignmentColumnsMissing"]) == 65
    assert event["before"]["alignmentColumnsPresentCount"] == 2
    assert event["before"]["legacy"]["rowCount"] == 1
    assert _columns(probe, "crm_enterprise_sovereign_ncd") == before_ncd
    assert tuple(
        probe.cursor()
        .execute(
            "SELECT OBJECT_ID(N'crm.crm_pnr_go_live_anchor', N'U'), "
            "OBJECT_ID(N'crm.crm_sql_schema_versions', N'U')"
        )
        .fetchone()
    ) == (None, None)


def test_localdb_oauth_migration_and_atomic_shared_store(localdb) -> None:
    import sys
    from concurrent.futures import ThreadPoolExecutor

    sys.path.insert(0, str(ROOT / "services/crm-portal"))
    from oauth_sql_store import SqlOAuthStore

    module = load_module()
    params = _params(module, localdb, False)
    params["migration005Sha256"] = module._sha256(ROOT / module.MIGRATION_005_PATH)
    params["executionIntentObject"]["includeOauthEphemera"] = True
    code, event = module.run(params, ROOT, "fixture-oauth-dry", _factory(localdb))
    assert code == 0, event
    assert event["oauthEphemeraBefore"] == {"exists": False}
    params["execute"] = True
    code, event = module.run(params, ROOT, "fixture-oauth-apply", _factory(localdb))
    assert code == 0, event
    assert event["verification"]["oauthEphemera"]["scopeBoundPrimaryKey"] is True

    def connect():
        connection = localdb["connect"]()
        connection.autocommit = False
        return connection

    store = SqlOAuthStore("fixture-tenant", "fixture-client", connect)
    store.assert_ready()
    key = "fixture-concurrent-state"
    store.put("oauth-flow", key, {"state": key}, 900)
    with ThreadPoolExecutor(max_workers=2) as workers:
        consumed = list(
            workers.map(
                lambda _: SqlOAuthStore(
                    "fixture-tenant", "fixture-client", connect
                ).take("oauth-flow", key),
                range(2),
            )
        )
    assert consumed.count({"state": key}) == 1
    assert consumed.count(None) == 1
    expired = "fixture-expired-login-ticket"
    store.put("login-ticket", expired, {"sub": "fixture"}, 120)
    connection = connect()
    try:
        connection.cursor().execute(
            "UPDATE crm.auth_ephemera SET expires_at=DATEADD(second,-1,SYSUTCDATETIME()) WHERE scope_sha256=?",
            (store.scope,),
        )
        connection.commit()
    finally:
        connection.close()
    assert store.take("login-ticket", expired) is None


def test_localdb_rejects_unexpected_database(localdb) -> None:
    module = load_module()
    params = _params(module, localdb, True)
    params["database"] = "KoreNetProd"
    code, event = module.run(params, ROOT, "corr-db", _factory(localdb))
    assert code == 4 and event["result"] == "REJECTED"
    probe = localdb["connect"]()
    assert "apo_visible_at" not in _columns(probe, "crm_card_fund_settlements")


def test_localdb_execute_applies_002_and_004_idempotently(localdb) -> None:
    module = load_module()
    probe = localdb["connect"]()
    legacy_before = _legacy(probe)

    code, event = module.run(
        _params(module, localdb, True), ROOT, "corr-exec", _factory(localdb)
    )
    assert code == 0, event
    assert event["status"] == "PASS" and event["mode"] == "EXECUTE"
    assert event["correlationId"] == "corr-exec"
    changes = event["verification"]["changes"]
    assert len(changes["addedColumns"]) == 65
    assert changes["anchorTableCreated"] is True
    assert changes["versionsTableCreated"] is True
    assert changes["versionStamped"] is True
    assert event["verification"]["after"]["alignmentColumnsMissing"] == []

    columns = module.inspect_migrations(ROOT)["columns"]
    for table in module.TARGET_TABLES:
        expected = {spec["column"] for spec in columns if spec["table"] == table}
        assert expected <= _columns(probe, table)
    assert _columns(probe, "crm_pnr_go_live_anchor") == {
        "id",
        "go_live_status",
        "correlation_id",
        "source",
        "metadata",
        "updated_at",
    }
    assert (
        probe.cursor()
        .execute(
            "SELECT COUNT(*) FROM crm.crm_sql_schema_versions WHERE version = N'crm-main-sqlserver-v1'"
        )
        .fetchone()[0]
        == 1
    )
    assert _legacy(probe) == legacy_before
    assert tuple(
        probe.cursor()
        .execute(
            "SELECT cusip, notes FROM crm.crm_enterprise_sovereign_ncd WHERE isin = N'ZAE000000001'"
        )
        .fetchone()
    ) == ("CUSIP0001", "existing")

    code, rerun = module.run(
        _params(module, localdb, True), ROOT, "corr-rerun", _factory(localdb)
    )
    assert code == 0, rerun
    assert rerun["status"] == "PASS"
    assert rerun["verification"]["changes"] == {
        "addedColumns": [],
        "anchorTableCreated": False,
        "versionsTableCreated": False,
        "versionStamped": False,
    }
    assert _legacy(probe) == legacy_before


def test_localdb_failed_verification_rolls_back_only_created_objects(localdb) -> None:
    module = load_module()
    probe = localdb["connect"]()
    # A pre-existing anchor with an unreviewed shape: 004 skips creation, so
    # verification fails. The pre-existing table must survive the rollback.
    probe.cursor().execute(
        "CREATE TABLE crm.crm_pnr_go_live_anchor (id INT PRIMARY KEY, go_live_status NVARCHAR(50) NULL)"
    )
    legacy_before = _legacy(probe)
    ncd_before = _columns(probe, "crm_enterprise_sovereign_ncd")

    code, event = module.run(
        _params(module, localdb, True), ROOT, "corr-rb", _factory(localdb)
    )
    assert code == 5, event
    assert event["status"] == "FAIL"
    rollback = event["rollback"]
    assert rollback["committed"] is True
    assert "dropped crm.crm_sql_schema_versions" in rollback["actions"]
    assert not any("crm_pnr_go_live_anchor" in action for action in rollback["actions"])
    assert _columns(probe, "crm_enterprise_sovereign_ncd") == ncd_before
    assert "apo_visible_at" not in _columns(probe, "crm_card_fund_settlements")
    assert (
        probe.cursor()
        .execute(
            "SELECT OBJECT_ID(N'crm.crm_pnr_go_live_anchor', N'U'), "
            "OBJECT_ID(N'crm.crm_sql_schema_versions', N'U')"
        )
        .fetchone()[0]
        is not None
    )
    assert (
        probe.cursor()
        .execute("SELECT OBJECT_ID(N'crm.crm_sql_schema_versions', N'U')")
        .fetchone()[0]
        is None
    )
    assert _legacy(probe) == legacy_before


def test_localdb_limited_principal_fails_closed_before_ddl(localdb) -> None:
    module = load_module()
    setup = localdb["connect"]()
    setup.cursor().execute("CREATE USER crm_reader WITHOUT LOGIN")
    setup.cursor().execute("GRANT SELECT ON SCHEMA::crm TO crm_reader")
    setup.cursor().execute("GRANT VIEW DEFINITION ON SCHEMA::crm TO crm_reader")

    class Impersonated:
        def __init__(self, connection):
            self.connection = connection
            connection.cursor().execute("EXECUTE AS USER = N'crm_reader'")

        def cursor(self):
            return self.connection.cursor()

        def close(self):
            # Revert before the pooled session is reset/closed.
            self.connection.cursor().execute("REVERT")
            self.connection.close()

    def limited_factory(server, database):
        return Impersonated(localdb["connect"]()), None

    for execute in (False, True):
        code, event = module.run(
            _params(module, localdb, execute), ROOT, "corr-perm", limited_factory
        )
        assert code == 4, event
        assert event["status"] == "FAIL"
        assert event["errorCode"] == "MISSING_PERMISSION"
        assert event["access"]["permissions"] == {
            "crmSchemaAlter": 0,
            "databaseCreateTable": 0,
            "crmSchemaSelect": 1,
        }
        assert event["access"]["principal"]
    probe = localdb["connect"]()
    assert "apo_visible_at" not in _columns(probe, "crm_card_fund_settlements")
    assert (
        probe.cursor()
        .execute("SELECT OBJECT_ID(N'crm.crm_sql_schema_versions', N'U')")
        .fetchone()[0]
        is None
    )


CARD_TABLES_DDL = [
    """CREATE TABLE crm.crm_cards (
        id UNIQUEIDENTIFIER NOT NULL PRIMARY KEY DEFAULT NEWID(),
        card_number NVARCHAR(255) NULL,
        card_cvv NVARCHAR(255) NULL)""",
    """CREATE TABLE crm.crm_card_loads (
        id UNIQUEIDENTIFIER NOT NULL PRIMARY KEY DEFAULT NEWID(),
        card_number NVARCHAR(255) NULL,
        card_cvv NVARCHAR(255) NULL)""",
    "INSERT INTO crm.crm_cards (card_number) VALUES (N'411111******1111'), (NULL)",
    "INSERT INTO crm.crm_card_loads (card_number) VALUES (N'411111******1111')",
]


def _card_pci_params(module, db, execute: bool) -> dict:
    params = _params(module, db, execute)
    params["executionIntentObject"]["includeCardPciConstraints"] = True
    params["migration007Sha256"] = module._sha256(ROOT / module.MIGRATION_007_PATH)
    return params


def _card_constraints(connection) -> dict:
    rows = (
        connection.cursor()
        .execute(
            "SELECT name, is_disabled, is_not_trusted FROM sys.check_constraints "
            "WHERE name LIKE N'CK_crm_card%no_cvv_full_pan'"
        )
        .fetchall()
    )
    return {row[0]: (bool(row[1]), bool(row[2])) for row in rows}


def test_localdb_card_pci_constraints_applied_on_clean_data(localdb) -> None:
    module = load_module()
    probe = localdb["connect"]()
    for statement in CARD_TABLES_DDL:
        probe.cursor().execute(statement)

    code, event = module.run(
        _card_pci_params(module, localdb, False), ROOT, "pci-dry", _factory(localdb)
    )
    assert code == 0, event
    assert event["cardPciBefore"]["residualSensitiveRows"] == 0
    assert _card_constraints(probe) == {}

    code, event = module.run(
        _card_pci_params(module, localdb, True), ROOT, "pci-apply", _factory(localdb)
    )
    assert code == 0, event
    assert "007" in event["reason"]
    assert event["verification"]["cardPci"]["constraintsCreated"] == [
        "CK_crm_card_loads_no_cvv_full_pan",
        "CK_crm_cards_no_cvv_full_pan",
    ]
    assert _card_constraints(probe) == {
        "CK_crm_cards_no_cvv_full_pan": (False, False),
        "CK_crm_card_loads_no_cvv_full_pan": (False, False),
    }
    pyodbc = pytest.importorskip("pyodbc")
    for statement in (
        "INSERT INTO crm.crm_cards (card_number) VALUES (N'4111 1111 1111 1111')",
        "INSERT INTO crm.crm_card_loads (card_cvv) VALUES (N'123')",
    ):
        with pytest.raises(pyodbc.IntegrityError):
            probe.cursor().execute(statement)
    probe.cursor().execute(
        "INSERT INTO crm.crm_cards (card_number) VALUES (N'522222******2222')"
    )

    code, event = module.run(
        _card_pci_params(module, localdb, True), ROOT, "pci-rerun", _factory(localdb)
    )
    assert code == 0, event
    assert event["verification"]["cardPci"]["constraintsCreated"] == []


def test_localdb_card_pci_execution_refused_while_full_pan_remains(localdb) -> None:
    module = load_module()
    probe = localdb["connect"]()
    for statement in CARD_TABLES_DDL:
        probe.cursor().execute(statement)
    probe.cursor().execute(
        "INSERT INTO crm.crm_card_loads (card_number) VALUES (N'4111111111111111')"
    )

    code, event = module.run(
        _card_pci_params(module, localdb, False), ROOT, "pci-dry", _factory(localdb)
    )
    assert code == 0, event
    assert event["cardPciBefore"]["tables"]["crm_card_loads"]["fullPanRows"] == 1

    code, event = module.run(
        _card_pci_params(module, localdb, True), ROOT, "pci-refused", _factory(localdb)
    )
    assert code == 4
    assert event["errorCode"] == "PCI_RESIDUAL_DATA_PRESENT"
    assert _card_constraints(probe) == {}
    assert (
        probe.cursor()
        .execute(
            "SELECT COUNT(*) FROM crm.crm_card_loads WHERE card_number = N'4111111111111111'"
        )
        .fetchone()[0]
        == 1
    )
    assert (
        probe.cursor()
        .execute("SELECT OBJECT_ID(N'crm.crm_pnr_go_live_anchor', N'U')")
        .fetchone()[0]
        is None
    )
