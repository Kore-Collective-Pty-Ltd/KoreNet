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
    for key in (
        "migration002Sha256",
        "migration004Sha256",
        "migration008Sha256",
        "migration009Sha256",
    ):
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
    required_entries = re.findall(
        r"runbookId: CRM_SQL_SCHEMA_ALIGN_RUNBOOK_ID,[\s\S]*?requiredParams: \[([^\]]+)\]",
        source,
    )
    assert len(required_entries) == 2
    for entry in required_entries:
        assert "'migration008Sha256'" in entry
        assert "'migration009Sha256'" in entry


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


@pytest.mark.parametrize(
    "tamper",
    [
        lambda sql: sql + "\nUPDATE crm.crm_payroll_employees SET id = NEWID();",
        lambda sql: sql + "\nDELETE FROM crm.crm_payroll_employees;",
        lambda sql: sql.replace("DF_crm_payroll_employees_id", "DF_other"),
        lambda sql: sql.replace(
            "DEFAULT (NEWID()) FOR [id]", "DEFAULT (NEWSEQUENTIALID()) FOR [id]"
        ),
    ],
)
def test_payroll_id_default_static_validation_rejects_out_of_scope_changes(
    tmp_path, tamper
) -> None:
    module = load_module()
    target = tmp_path / module.MIGRATION_008_PATH
    target.parent.mkdir(parents=True)
    target.write_text(
        tamper((ROOT / module.MIGRATION_008_PATH).read_text(encoding="utf-8")),
        encoding="utf-8",
    )
    with pytest.raises(module.ValidationError, match="migration 008"):
        module.inspect_payroll_default_migration(tmp_path)


@pytest.mark.parametrize(
    "tamper",
    [
        lambda sql: sql + "\nUPDATE crm.crm_contacts SET id = NEWID();",
        lambda sql: sql + "\nDELETE FROM crm.crm_contacts;",
        lambda sql: sql + "\nALTER TABLE crm.crm_pnr_go_live_state ADD CONSTRAINT [DF_x] DEFAULT (NEWID()) FOR [id];",
        lambda sql: sql.replace("DF_crm_contacts_id", "DF_other"),
        lambda sql: sql.replace(
            "ALTER TABLE crm.[crm_wallets]", "ALTER TABLE crm.[crm_wallets_extra]"
        ),
        lambda sql: sql.replace(
            "DEFAULT (NEWID()) FOR [id]", "DEFAULT (NEWSEQUENTIALID()) FOR [id]"
        ),
    ],
)
def test_id_defaults_static_validation_rejects_out_of_scope_changes(
    tmp_path, tamper
) -> None:
    module = load_module()
    target = tmp_path / module.MIGRATION_009_PATH
    target.parent.mkdir(parents=True)
    target.write_text(
        tamper((ROOT / module.MIGRATION_009_PATH).read_text(encoding="utf-8")),
        encoding="utf-8",
    )
    with pytest.raises(module.ValidationError, match="migration 009"):
        module.inspect_id_defaults_migration(tmp_path)


def test_employee_insert_contract_relies_on_database_id_and_validates_required_fields() -> (
    None
):
    app_source = (ROOT / "services/crm-portal/app.py").read_text(encoding="utf-8")
    assert 'required = ("full_name", "position", "salary_usd")' in app_source
    assert "Missing required fields:" in app_source

    catalog = json.loads(
        (ROOT / "services/crm-portal/main_pool_catalog.json").read_text(
            encoding="utf-8"
        )
    )
    sql = catalog["CRM_6387"]["sql"]
    insert_clause = sql.split("WHEN NOT MATCHED THEN INSERT", 1)[1]
    columns = insert_clause.split("VALUES", 1)[0]
    assert "employee_id" in columns
    assert " id" not in columns.lower().replace("[", "").replace("]", "")
    update_clause = sql.split("WHEN MATCHED THEN UPDATE SET", 1)[1].split(
        "WHEN NOT MATCHED", 1
    )[0]
    assert not re.search(r"(?:^|[,\s])id\s*=", update_clause, re.IGNORECASE)

    consolidated = (ROOT / "db/azure-sql/010_consolidated.sql").read_text(
        encoding="utf-8"
    )
    payroll_block = consolidated.split("CREATE TABLE [crm].[crm_payroll_employees]", 1)[
        1
    ].split(");", 1)[0]
    assert (
        "[id] uniqueidentifier NOT NULL CONSTRAINT [DF_crm_payroll_employees_id] DEFAULT (NEWID())"
        in payroll_block
    )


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
    assert "migration008Sha256" in spec["requiredParameters"]
    assert "migration009Sha256" in spec["requiredParameters"]
    payroll = spec["implementation"]["payrollEmployeeIdDefaultMigration"]
    assert payroll["required"] is True
    assert (
        payroll["path"]
        == "services/crm-portal/migrations/008_crm_payroll_employees_id_default.sql"
    )
    id_defaults = spec["implementation"]["idDefaultsMigration"]
    assert id_defaults["required"] is True
    assert (
        id_defaults["path"]
        == "services/crm-portal/migrations/009_crm_id_newid_defaults.sql"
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
    manifest = (ROOT / "Tools/runbook-executor/runtime-payload-manifest.txt").read_text(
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
        "services/crm-portal/migrations/008_crm_payroll_employees_id_default.sql",
        "services/crm-portal/migrations/009_crm_id_newid_defaults.sql",
    ):
        assert f"COPY {path} ./{path}" in dockerfile
        assert f'"{path}"' in stage
        if path.startswith("services/crm-portal/migrations/"):
            assert f"{path}|{path}" in manifest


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
    """CREATE TABLE crm.crm_payroll_employees (
        id UNIQUEIDENTIFIER NOT NULL PRIMARY KEY,
        employee_id NVARCHAR(200) NOT NULL UNIQUE,
        full_name NVARCHAR(MAX) NOT NULL,
        position NVARCHAR(MAX) NOT NULL,
        department NVARCHAR(MAX) NULL,
        salary_usd DECIMAL(12,2) NOT NULL,
        currency NVARCHAR(MAX) NOT NULL,
        email NVARCHAR(MAX) NULL,
        username NVARCHAR(MAX) NULL,
        status NVARCHAR(MAX) NOT NULL,
        start_date DATE NULL,
        notes NVARCHAR(MAX) NULL,
        created_at DATETIME2(6) NULL,
        updated_at DATETIME2(6) NULL,
        recovery_email NVARCHAR(MAX) NULL,
        physical_address NVARCHAR(MAX) NULL,
        account_number NVARCHAR(MAX) NULL,
        bank_name NVARCHAR(MAX) NULL,
        branch_code NVARCHAR(MAX) NULL,
        swift_bic NVARCHAR(MAX) NULL,
        beneficial_holder NVARCHAR(MAX) NULL,
        kore_id NVARCHAR(MAX) NULL)""",
    "INSERT INTO crm.crm_payroll_employees (id, employee_id, full_name, position, salary_usd, currency, status) "
    "VALUES ('11111111-2222-3333-4444-555555555555', N'EMP-000001', N'Existing Synthetic', N'Payroll Tester', 1000.00, N'USD', N'ACTIVE')",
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
        module = load_module()
        fixture_tables = {
            "crm_card_fund_settlements",
            "crm_enterprise_sovereign_ncd",
            "crm_payroll_employees",
        }
        for table in module.ID_DEFAULT_TABLES:
            if table in fixture_tables:
                continue
            setup.cursor().execute(
                f"CREATE TABLE crm.[{table}] ("
                "id UNIQUEIDENTIFIER NOT NULL PRIMARY KEY, "
                "note NVARCHAR(50) NULL)"
            )
        setup.cursor().execute(
            "INSERT INTO crm.crm_contacts (id, note) "
            "VALUES ('33333333-4444-5555-6666-777777777777', N'fixture contact')"
        )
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
    assert event["payrollEmployeeIdDefaultBefore"]["default"]["present"] is False
    assert event["payrollEmployeeIdDefaultBefore"]["rowCount"] == 1
    id_before = event["idDefaultsBefore"]["tables"]
    assert id_before["crm_contacts"]["default"]["present"] is False
    assert id_before["crm_contacts"]["rowCount"] == 1
    assert id_before["crm_contacts"]["idColumn"]["type"] == "uniqueidentifier"
    assert id_before["crm_card_fund_settlements"]["default"]["isNewId"] is True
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

    payroll_verify = event["verification"]["payrollEmployeeIdDefault"]
    assert payroll_verify["constraintCreated"] is True
    assert payroll_verify["constraintName"] == "DF_crm_payroll_employees_id"
    assert payroll_verify["rowsUnchanged"] is True
    assert payroll_verify["idsUnchanged"] is True
    assert payroll_verify["after"]["rowCount"] == 1

    id_verify = event["verification"]["idDefaults"]
    assert id_verify["rowsUnchanged"] is True
    assert id_verify["idsUnchanged"] is True
    assert "crm_contacts" in id_verify["constraintsCreated"]
    assert "crm_card_fund_settlements" not in id_verify["constraintsCreated"]
    # The reviewed insert shape omits id; the database default must allocate it.
    probe.cursor().execute(
        "INSERT INTO crm.crm_contacts (note) VALUES (N'generated id contact')"
    )
    generated_contact = (
        probe.cursor()
        .execute(
            "SELECT CAST(id AS NVARCHAR(36)) FROM crm.crm_contacts WHERE note = N'generated id contact'"
        )
        .fetchone()[0]
    )
    assert generated_contact.upper() not in {
        "00000000-0000-0000-0000-000000000000",
        "33333333-4444-5555-6666-777777777777",
    }
    existing_id = (
        probe.cursor()
        .execute(
            "SELECT CAST(id AS NVARCHAR(36)) FROM crm.crm_payroll_employees WHERE employee_id = N'EMP-000001'"
        )
        .fetchone()[0]
    )
    assert existing_id.upper() == "11111111-2222-3333-4444-555555555555"

    # The application MERGE insert deliberately omits id; the database default
    # must now allocate a unique non-null primary key for a synthetic employee.
    probe.cursor().execute(
        "INSERT INTO crm.crm_payroll_employees (employee_id, full_name, position, salary_usd, currency, status) "
        "VALUES (N'EMP-SYNTHETIC-002', N'Synthetic Employee', N'Test Role', 1200.00, N'USD', N'ACTIVE')"
    )
    generated = (
        probe.cursor()
        .execute(
            "SELECT CAST(id AS NVARCHAR(36)) FROM crm.crm_payroll_employees WHERE employee_id = N'EMP-SYNTHETIC-002'"
        )
        .fetchone()[0]
    )
    assert generated and generated.upper() != "00000000-0000-0000-0000-000000000000"
    assert generated.upper() != existing_id.upper()
    assert (
        probe.cursor()
        .execute("SELECT COUNT_BIG(*) FROM crm.crm_payroll_employees WHERE id IS NULL")
        .fetchone()[0]
        == 0
    )

    # Exercise the exact reviewed CRM_6387 MERGE shape. A duplicate employee_id
    # updates in place (no duplicate key, no replacement id); a new employee_id
    # inserts while the database allocates id because the INSERT column list
    # deliberately omits it.
    import sys

    sys.path.insert(0, str(ROOT / "services/crm-portal"))
    from main_pool_queries import main_query

    def merge_employee(employee_id: str, full_name: str):
        values = (
            employee_id,
            full_name,
            "Test Role",
            "Quality",
            1200.0,
            "USD",
            f"{employee_id.lower()}@example.test",
            employee_id.lower(),
            "ACTIVE",
            None,
            None,
            None,
            None,
            None,
            None,
            None,
            None,
            full_name,
            None,
        )
        sql, *bound = main_query("CRM_6387", (), values)
        cursor = probe.cursor().execute(sql, bound)
        while cursor.nextset():
            pass

    before_count = (
        probe.cursor()
        .execute("SELECT COUNT_BIG(*) FROM crm.crm_payroll_employees")
        .fetchone()[0]
    )
    merge_employee("EMP-SYNTHETIC-002", "Synthetic Employee Updated")
    assert (
        probe.cursor()
        .execute("SELECT COUNT_BIG(*) FROM crm.crm_payroll_employees")
        .fetchone()[0]
        == before_count
    )
    assert (
        probe.cursor()
        .execute(
            "SELECT CAST(id AS NVARCHAR(36)) FROM crm.crm_payroll_employees WHERE employee_id = N'EMP-SYNTHETIC-002'"
        )
        .fetchone()[0]
        .upper()
        == generated.upper()
    )
    assert (
        probe.cursor()
        .execute(
            "SELECT full_name FROM crm.crm_payroll_employees WHERE employee_id = N'EMP-SYNTHETIC-002'"
        )
        .fetchone()[0]
        == "Synthetic Employee Updated"
    )

    merge_employee("EMP-MERGE-003", "Synthetic Merge Employee")
    merge_generated = (
        probe.cursor()
        .execute(
            "SELECT CAST(id AS NVARCHAR(36)) FROM crm.crm_payroll_employees WHERE employee_id = N'EMP-MERGE-003'"
        )
        .fetchone()[0]
    )
    assert merge_generated and merge_generated.upper() not in {
        generated.upper(),
        existing_id.upper(),
        "00000000-0000-0000-0000-000000000000",
    }

    # Concurrent employee creation through separate database sessions must
    # allocate distinct non-null ids without application-generated uuid input.
    from concurrent.futures import ThreadPoolExecutor

    def insert_concurrent(index: int) -> None:
        connection = localdb["connect"]()
        try:
            connection.cursor().execute(
                "INSERT INTO crm.crm_payroll_employees (employee_id, full_name, position, salary_usd, currency, status) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (
                    f"EMP-CONCURRENT-{index}",
                    f"Concurrent Synthetic {index}",
                    "Test Role",
                    1000.0 + index,
                    "USD",
                    "ACTIVE",
                ),
            )
        finally:
            connection.close()

    with ThreadPoolExecutor(max_workers=3) as workers:
        list(workers.map(insert_concurrent, range(3)))
    counts = (
        probe.cursor()
        .execute(
            "SELECT COUNT_BIG(*), COUNT_BIG(DISTINCT id), COUNT_BIG(DISTINCT employee_id) FROM crm.crm_payroll_employees"
        )
        .fetchone()
    )
    assert tuple(counts) == (6, 6, 6)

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
    assert (
        rerun["verification"]["payrollEmployeeIdDefault"]["constraintCreated"] is False
    )
    assert rerun["verification"]["payrollEmployeeIdDefault"]["rowsUnchanged"] is True
    assert rerun["verification"]["idDefaults"]["constraintsCreated"] == []
    assert rerun["verification"]["idDefaults"]["rowsUnchanged"] is True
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
    assert (
        "dropped default constraint crm.crm_payroll_employees.DF_crm_payroll_employees_id"
        in rollback["actions"]
    )
    assert (
        "dropped default constraint crm.crm_contacts.DF_crm_contacts_id"
        in rollback["actions"]
    )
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
    assert (
        probe.cursor()
        .execute(
            "SELECT COUNT_BIG(*) FROM sys.default_constraints WHERE parent_object_id = OBJECT_ID(N'crm.crm_payroll_employees', N'U')"
        )
        .fetchone()[0]
        == 0
    )
    assert (
        probe.cursor()
        .execute(
            "SELECT CAST(id AS NVARCHAR(36)) FROM crm.crm_payroll_employees WHERE employee_id = N'EMP-000001'"
        )
        .fetchone()[0]
        .upper()
        == "11111111-2222-3333-4444-555555555555"
    )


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
    "ALTER TABLE crm.crm_cards ADD card_number NVARCHAR(255) NULL, card_cvv NVARCHAR(255) NULL",
    "ALTER TABLE crm.crm_card_loads ADD card_number NVARCHAR(255) NULL, card_cvv NVARCHAR(255) NULL",
    "INSERT INTO crm.crm_cards (id, card_number) VALUES "
    "('44444444-5555-6666-7777-888888888888', N'411111******1111'), "
    "('55555555-6666-7777-8888-999999999999', NULL)",
    "INSERT INTO crm.crm_card_loads (id, card_number) VALUES "
    "('66666666-7777-8888-9999-000000000000', N'411111******1111')",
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
        "INSERT INTO crm.crm_card_loads (id, card_number) VALUES "
        "('77777777-8888-9999-0000-111111111111', N'4111111111111111')"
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
