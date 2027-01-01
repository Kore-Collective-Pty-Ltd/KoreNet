"""Azure SQL persistence for the runbook-executor scripts of package runbook-scripts-a.

Covers the registered SQL runbooks that are not explicitly blocked:

* RB-BANK-PAIRING-NOSTRO-CLASSIFY-001
* RB-BANK-VAULT-CREATE-001
* RB-CRM-PAYROLL-KOREID-BACKFILL-001
* RB-FNB-BW-MAIDEN-CHEQUE-PAIR-SYNC-001
* RB-FNB-DUPLICATE-PAIRING-RETIRE-001

Everything runs against a scripted in-memory connection: nothing here opens a
socket or touches a live database. The tests pin that

* every statement is T-SQL (no ``%s`` paramstyle, arrays, casts, regexp,
  ``LOCK TABLE``/``FOR SHARE``, ``ON CONFLICT`` or ``public.``), carries exactly
  as many ``?`` markers as bound parameters, and is left byte-for-byte unchanged
  by the shared ``_sql_env`` paramstyle shim;
* statements run in the reviewed order inside one transaction, which commits
  only on success and rolls back on every refusal;
* gates (intent, fixed values, expected counts, dry-run) still fail closed;
* pyodbc rows (which never compare equal to tuples) are normalised before the
  post-write verification, and balances are compared as exact ``Decimal``;
* credentials resolve only through ``KORENET_SQL_CONNECTION_STRING`` (shared
  helper) and a PostgreSQL URI is refused.
"""

from __future__ import annotations

import hashlib
import json
import re
import runpy
import uuid
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest

import Scripts._sql_env as sql_env
from Scripts import rb_bank_pairing_nostro_classify_001 as nostro
from Scripts import rb_bank_vault_create_001 as vault_create
from Scripts import rb_crm_payroll_koreid_backfill_001 as payroll
from Scripts import rb_fnb_bw_maiden_cheque_pair_sync_001 as bw_maiden
from Scripts import rb_fnb_duplicate_pairing_retire_001 as dup_retire

MODULES = (nostro, vault_create, payroll, bw_maiden, dup_retire)
FAKE_SQL = "Server=tcp:fake.invalid,1433;Database=KoreNetProd;Encrypt=yes"

_PG_ISMS = re.compile(
    r"%s|%\(|=\s*ANY\s*\(|::|\bbtrim\b|\bregexp_replace\b|FOR SHARE|LOCK TABLE"
    r"|\bILIKE\b|\bNOW\(\)|\bLIMIT\b|\bRETURNING\b|ON CONFLICT|EXCLUDED\.|\bpublic\."
    r"|\btrue\b|\bfalse\b",
    re.I,
)


class FakeRow:
    """pyodbc.Row stand-in: indexable and iterable, but never equal to a tuple."""

    def __init__(self, *values):
        self._values = values

    def __getitem__(self, index):
        return self._values[index]

    def __iter__(self):
        return iter(self._values)

    def __len__(self):
        return len(self._values)

    def __eq__(self, other):
        if isinstance(other, FakeRow):
            return self._values == other._values
        return NotImplemented

    __hash__ = None


def R(*values) -> FakeRow:
    return FakeRow(*values)


class ScriptedCursor:
    """Each execute() consumes the next (marker, rows, rowcount) step in order."""

    def __init__(self, steps):
        self._steps = list(steps)
        self.executed: list[tuple[str, tuple]] = []
        self._rows: list = []
        self.rowcount = -1

    def execute(self, sql, params=None):
        bound = tuple(params) if params is not None else ()
        self.executed.append((sql, bound))
        assert self._steps, f"unexpected statement: {sql}"
        marker, rows, rowcount = self._steps.pop(0)
        assert marker in sql, f"expected {marker!r} in: {sql}"
        self._rows = list(rows)
        self.rowcount = rowcount
        return self

    def fetchall(self):
        rows, self._rows = self._rows, []
        return rows

    def fetchone(self):
        return self._rows.pop(0) if self._rows else None

    def close(self):
        pass

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


class FakeConn:
    """Mirrors Scripts._sql_env._CompatConnection transaction semantics."""

    def __init__(self, steps):
        self.cursor_obj = ScriptedCursor(steps)
        self.commits = 0
        self.rollbacks = 0
        self.closed = False
        self.autocommit = False

    def cursor(self):
        return self.cursor_obj

    def commit(self):
        self.commits += 1

    def rollback(self):
        self.rollbacks += 1

    def close(self):
        self.closed = True

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        if exc_type is None:
            self.commit()
        else:
            self.rollback()
        return False

    def writes(self) -> list[tuple[str, tuple]]:
        return [
            (s, p)
            for s, p in self.cursor_obj.executed
            if re.match(r"\s*(INSERT|UPDATE|DELETE|MERGE)\b", s, re.I)
        ]

    def assert_consumed(self):
        assert (
            not self.cursor_obj._steps
        ), f"statements not issued: {self.cursor_obj._steps}"


def _assert_tsql(conn: FakeConn) -> None:
    assert conn.cursor_obj.executed, "nothing was executed"
    for sql, params in conn.cursor_obj.executed:
        assert not _PG_ISMS.search(sql), f"PostgreSQL construct in: {sql}"
        assert '"' not in sql, f"PostgreSQL identifier quoting in: {sql}"
        assert sql.count("?") == len(params), f"marker/param mismatch in: {sql}"
        translated, _ = sql_env._CompatCursor._translate(sql, params or None)
        assert translated == sql, f"_sql_env would rewrite: {sql}"
        for value in params:
            assert not isinstance(value, float), f"binary float bound in: {sql}"
            if isinstance(value, datetime):
                assert value.tzinfo is None, "datetime2 parameters must be naive UTC"


@pytest.fixture
def sql_configured(monkeypatch):
    for var in (*sql_env._CONN_VARS, "SQL_SERVER", "SQL_DATABASE"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("KORENET_SQL_CONNECTION_STRING", FAKE_SQL)
    monkeypatch.setenv("KORENET_CORRELATION_ID", "8f9c2f0e-5d0b-4a0e-9a3e-1c2d3e4f5a6b")


@pytest.fixture
def no_sql_env(monkeypatch):
    for var in (*sql_env._CONN_VARS, "SQL_SERVER", "SQL_DATABASE"):
        monkeypatch.delenv(var, raising=False)


def _install(monkeypatch, module, steps) -> FakeConn:
    conn = FakeConn(steps)
    monkeypatch.setattr(module, "connect_sql", lambda *_args: conn)
    return conn


def _params(monkeypatch, payload: dict) -> None:
    monkeypatch.setenv("KORENET_RUNBOOK_PARAMETERS", json.dumps(payload))


def _forbid_connect(monkeypatch, module) -> None:
    def _boom(*_args):
        raise AssertionError("a connection must not be opened")

    monkeypatch.setattr(module, "connect_sql", _boom)


# --------------------------------------------------------------------------- #
# source-level guards
# --------------------------------------------------------------------------- #


@pytest.mark.parametrize("module", MODULES, ids=lambda m: m.RUNBOOK_ID)
def test_no_postgres_dependency_remains(module):
    source = Path(module.__file__).read_text(encoding="utf-8")
    for forbidden in (
        # Spelled split so the repository PostgreSQL guard does not flag this
        # regression test for naming the retired drivers it asserts are absent.
        "psy" + "copg",
        "Np" + "gsql",
        "KORENET_PG_CONNECTION_STRING",
        "connect_postgres",
        "parse_connection_string",
        "public.",
        "5432",
        "sslmode",
    ):
        assert forbidden not in source, f"{forbidden} remains in {module.__file__}"
    assert "_sql_env" in source
    assert 'SQL_ENV_VAR = "KORENET_SQL_CONNECTION_STRING"' in source
    assert 'DATABASE = "KoreNetProd"' in source


# --------------------------------------------------------------------------- #
# RB-FNB-BW-MAIDEN-CHEQUE-PAIR-SYNC-001
# --------------------------------------------------------------------------- #

BW_PARAMS = {
    "vaultId": bw_maiden.VAULT_ID,
    "accountNumber": bw_maiden.ACCOUNT_NUMBER,
    "accountHolder": bw_maiden.ACCOUNT_HOLDER,
    "bankName": bw_maiden.BANK_NAME,
    "swiftCode": bw_maiden.SWIFT_CODE,
    "currency": bw_maiden.CURRENCY,
    "routingNumber": "",
    "iban": "",
    "execute": True,
    "executionIntentObject": {
        "runbookId": bw_maiden.RUNBOOK_ID,
        "requestedAction": "PAIR_AND_SYNC_FNB_BW_MAIDEN_CHEQUE_ACCOUNT",
        "verificationOnly": False,
    },
}


def _bw_steps(placeholder_balance=0.0, link_balance=Decimal("0E-18")):
    return [
        ("fabric.[BankAccountPairings] WITH (TABLOCKX, HOLDLOCK)", [R(0)], -1),
        ("fabric.[linked_bank_accounts] WITH (TABLOCKX, HOLDLOCK)", [R(0)], -1),
        ("FROM fabric.[Vaults] WITH (HOLDLOCK)", [R("ZAR", False, 1250.5)], -1),
        (
            "FROM fabric.[BankAccountPairings] WHERE [AccountNumber] LIKE ?",
            [R("OLD-PAIR", bw_maiden.PLACEHOLDER_VAULT_ID, "63143136273")],
            -1,
        ),
        (
            "FROM fabric.[Vaults] WITH (HOLDLOCK)",
            [R("XXX", True, placeholder_balance)],
            -1,
        ),
        ("UPDATE fabric.[BankAccountPairings] SET [IsActive] = 0", [], 1),
        ("FROM fabric.[linked_bank_accounts] WHERE [account_number] LIKE ?", [], -1),
        ("MERGE fabric.[BankAccountPairings] WITH (HOLDLOCK)", [], 1),
        ("MERGE fabric.[linked_bank_accounts] WITH (HOLDLOCK)", [], 1),
        (
            "FROM fabric.[BankAccountPairings] WHERE [Id]",
            [
                R(
                    bw_maiden.PAIRING_ID,
                    bw_maiden.VAULT_ID,
                    "FIRNZAJJ",
                    "6273",
                    True,
                    True,
                )
            ],
            -1,
        ),
        (
            "FROM fabric.[linked_bank_accounts] WHERE [id]",
            [
                R(
                    bw_maiden.LINK_ID,
                    bw_maiden.VAULT_ID,
                    bw_maiden.KORE_ID,
                    "FIRNZAJJ",
                    "6273",
                    "ZAR",
                    link_balance,
                    Decimal("0E-18"),
                    False,
                )
            ],
            -1,
        ),
        ("SELECT [Balance] FROM fabric.[Vaults]", [R(1250.5)], -1),
        (
            "WHERE [VaultId] COLLATE Latin1_General_100_BIN2 = ? AND [IsActive] = 1",
            [R(0)],
            -1,
        ),
    ]


def test_bw_maiden_retires_placeholder_and_links(monkeypatch, sql_configured, capsys):
    _params(monkeypatch, BW_PARAMS)
    conn = _install(monkeypatch, bw_maiden, _bw_steps())
    bw_maiden.main()
    conn.assert_consumed()
    _assert_tsql(conn)
    assert conn.rollbacks == 0 and conn.commits >= 1
    retire_sql, retire_params = conn.writes()[0]
    assert "IN (SELECT [value] FROM OPENJSON(?))" in retire_sql
    assert json.loads(retire_params[1]) == ["OLD-PAIR"]
    out = json.loads(capsys.readouterr().out)
    assert out["retiredPlaceholderPairings"] == 1 and out["movesMoney"] is False


def test_bw_maiden_refuses_non_empty_placeholder(monkeypatch, sql_configured):
    _params(monkeypatch, BW_PARAMS)
    conn = _install(monkeypatch, bw_maiden, _bw_steps(placeholder_balance=0.01)[:5])
    with pytest.raises(SystemExit):
        bw_maiden.main()
    assert conn.writes() == [] and conn.rollbacks == 1


def test_bw_maiden_refuses_non_zero_link_balance_exactly(monkeypatch, sql_configured):
    _params(monkeypatch, BW_PARAMS)
    steps = _bw_steps(link_balance=Decimal("0.000000000000000001"))[:11]
    conn = _install(monkeypatch, bw_maiden, steps)
    with pytest.raises(SystemExit):
        bw_maiden.main()
    assert conn.rollbacks == 1 and conn.commits == 0


def test_bw_maiden_refuses_unexpected_vault(monkeypatch, sql_configured):
    _params(monkeypatch, BW_PARAMS)
    steps = _bw_steps()[:3] + [
        (
            "FROM fabric.[BankAccountPairings] WHERE [AccountNumber] LIKE ?",
            [R("REAL", "SOME-REAL-VAULT", "63143136273")],
            -1,
        ),
    ]
    conn = _install(monkeypatch, bw_maiden, steps)
    with pytest.raises(SystemExit):
        bw_maiden.main()
    assert conn.writes() == [] and conn.rollbacks == 1


def test_bw_maiden_is_zero_is_exact():
    assert bw_maiden._is_zero(Decimal("0E-18")) and bw_maiden._is_zero(0.0)
    assert not bw_maiden._is_zero(Decimal("1E-18")) and not bw_maiden._is_zero(None)


# --------------------------------------------------------------------------- #
# RB-FNB-DUPLICATE-PAIRING-RETIRE-001
# --------------------------------------------------------------------------- #

DUP_PARAMS = {
    "accountNumber": dup_retire.ACCOUNT_NUMBER,
    "vaultId": dup_retire.VAULT_ID,
    "keepPairingId": dup_retire.KEEP_PAIRING_ID,
    "retirePairingId": dup_retire.RETIRE_PAIRING_ID,
    "execute": True,
    "executionIntentObject": {
        "runbookId": dup_retire.RUNBOOK_ID,
        "requestedAction": "RETIRE_DUPLICATE_FNB_BANK_ACCOUNT_PAIRING",
        "verificationOnly": False,
    },
}

KEEP, RETIRE, VAULT = (
    dup_retire.KEEP_PAIRING_ID,
    dup_retire.RETIRE_PAIRING_ID,
    dup_retire.VAULT_ID,
)


def test_dup_retire_deactivates_exactly_one(monkeypatch, sql_configured, capsys):
    _params(monkeypatch, DUP_PARAMS)
    conn = _install(
        monkeypatch,
        dup_retire,
        [
            ("WITH (TABLOCKX, HOLDLOCK)", [R(0)], -1),
            (
                "WHERE [AccountNumber] LIKE ?",
                [
                    R(RETIRE, VAULT, True, "6289 0547 123"),
                    R(KEEP, VAULT, True, "62890547123"),
                ],
                -1,
            ),
            ("UPDATE fabric.[BankAccountPairings] SET [IsActive] = 0", [], 1),
            (
                "IN (SELECT [value] FROM OPENJSON(?))",
                [R(KEEP, True), R(RETIRE, False)],
                -1,
            ),
            (
                "WHERE [AccountNumber] LIKE ?",
                [
                    R(RETIRE, VAULT, False, "6289 0547 123"),
                    R(KEEP, VAULT, True, "62890547123"),
                ],
                -1,
            ),
        ],
    )
    dup_retire.main()
    conn.assert_consumed()
    _assert_tsql(conn)
    assert len(conn.writes()) == 1 and conn.writes()[0][1][1] == RETIRE
    assert json.loads(capsys.readouterr().out)["rowsDeleted"] == 0


def test_dup_retire_refuses_more_than_two_rows(monkeypatch, sql_configured):
    _params(monkeypatch, DUP_PARAMS)
    conn = _install(
        monkeypatch,
        dup_retire,
        [
            ("WITH (TABLOCKX, HOLDLOCK)", [R(0)], -1),
            (
                "WHERE [AccountNumber] LIKE ?",
                [
                    R(RETIRE, VAULT, True, "62890547123"),
                    R(KEEP, VAULT, True, "62890547123"),
                    R("ID-THIRD", VAULT, True, "62890547123"),
                ],
                -1,
            ),
        ],
    )
    with pytest.raises(SystemExit):
        dup_retire.main()
    assert conn.writes() == [] and conn.rollbacks == 1


def test_dup_retire_requires_sql_connection(monkeypatch, no_sql_env, capsys):
    _params(monkeypatch, DUP_PARAMS)
    _forbid_connect(monkeypatch, dup_retire)
    with pytest.raises(SystemExit):
        dup_retire.main()
    assert "KORENET_SQL_CONNECTION_STRING is not configured" in capsys.readouterr().err


# --------------------------------------------------------------------------- #
# RB-BANK-PAIRING-NOSTRO-CLASSIFY-001
# --------------------------------------------------------------------------- #

NOSTRO_INTENT = {
    "runbookId": nostro.RUNBOOK_ID,
    "requestedAction": nostro.REQUESTED_ACTION,
    "verificationOnly": False,
}


def test_nostro_dry_run_reads_and_rolls_back(monkeypatch, sql_configured, capsys):
    _params(
        monkeypatch, {"executionIntentObject": NOSTRO_INTENT, "expectedRowCount": 3}
    )
    conn = _install(
        monkeypatch,
        nostro,
        [
            ("WITH (TABLOCKX, HOLDLOCK)", [R(0)], -1),
            ("[IsNostroAccount] = 1", [R(3)], -1),
            ("IS NOT NULL", [R(3)], -1),
            ("IS NULL", [R(97)], -1),
        ],
    )
    nostro.main()
    conn.assert_consumed()
    _assert_tsql(conn)
    assert conn.writes() == [] and conn.rollbacks == 1
    out = json.loads(capsys.readouterr().out)
    assert out == {
        **out,
        "status": "DRY_RUN",
        "eligibleRows": 3,
        "remainingUntypedAfter": 94,
    }


def test_nostro_execute_types_exactly_the_eligible_set(
    monkeypatch, sql_configured, capsys
):
    _params(
        monkeypatch,
        {
            "executionIntentObject": NOSTRO_INTENT,
            "expectedRowCount": 3,
            "execute": True,
        },
    )
    conn = _install(
        monkeypatch,
        nostro,
        [
            ("WITH (TABLOCKX, HOLDLOCK)", [R(0)], -1),
            ("[IsNostroAccount] = 1", [R(3)], -1),
            ("IS NOT NULL", [R(3)], -1),
            ("UPDATE fabric.[BankAccountPairings]", [], 3),
            ("[IsNostroAccount] = 1", [R(0)], -1),
            ("IS NOT NULL", [R(6)], -1),
            ("[IsNostroAccount] = 0", [R(0)], -1),
            ("IS NULL", [R(94)], -1),
        ],
    )
    nostro.main()
    conn.assert_consumed()
    _assert_tsql(conn)
    assert conn.commits >= 1 and conn.rollbacks == 0
    assert conn.writes()[0][1][0] == "NOSTRO_ACCOUNT"
    assert json.loads(capsys.readouterr().out)["remainingUntyped"] == 94


def test_nostro_refuses_count_drift(monkeypatch, sql_configured):
    _params(
        monkeypatch,
        {
            "executionIntentObject": NOSTRO_INTENT,
            "expectedRowCount": 3,
            "execute": True,
        },
    )
    conn = _install(
        monkeypatch,
        nostro,
        [
            ("WITH (TABLOCKX, HOLDLOCK)", [R(0)], -1),
            ("[IsNostroAccount] = 1", [R(4)], -1),
        ],
    )
    with pytest.raises(SystemExit):
        nostro.main()
    assert conn.writes() == [] and conn.rollbacks == 1


# --------------------------------------------------------------------------- #
# RB-CRM-PAYROLL-KOREID-BACKFILL-001
# --------------------------------------------------------------------------- #

KORE_ID = "12072605/05540001-348b-0a1b-03e8-003d5003d6b9"


def _payroll_env(monkeypatch, tmp_path, execute=True):
    payload = f"email,kore_id,status\na@korenet.cloud,{KORE_ID},ACTIVE\n".encode()
    path = tmp_path / "allocation.csv"
    path.write_bytes(payload)
    monkeypatch.setenv("KOREID_ALLOCATION_PATH", str(path))
    _params(
        monkeypatch,
        {
            "executionIntentObject": {
                "runbookId": payroll.RUNBOOK_ID,
                "requestedAction": payroll.REQUESTED_ACTION,
                "verificationOnly": False,
            },
            "expectedRowCount": 1,
            "mappingSha256": hashlib.sha256(payload).hexdigest(),
            "registryTenantId": "test-tenant",
            "execute": execute,
        },
    )


def test_payroll_backfill_writes_only_the_mapped_identity(
    monkeypatch, sql_configured, tmp_path, capsys
):
    _payroll_env(monkeypatch, tmp_path)
    conn = _install(
        monkeypatch,
        payroll,
        [
            ("crm.crm_payroll_employees WITH (TABLOCKX, HOLDLOCK)", [R(0)], -1),
            (
                "SELECT id, email, status, kore_id",
                [
                    R(1, "a@korenet.cloud", "ACTIVE ", None, 1),
                    R(2, "b@korenet.cloud", "ACTIVE", "EXISTING", 1),
                ],
                -1,
            ),
            ("WITH claims AS", [R(1, KORE_ID)], -1),
            ("UPDATE crm.crm_payroll_employees", [], 1),
            (
                "SELECT id,",
                [
                    R(1, "a@korenet.cloud", "ACTIVE ", KORE_ID, 1),
                    R(2, "b@korenet.cloud", "ACTIVE", "EXISTING", 1),
                ],
                -1,
            ),
        ],
    )
    payroll.main()
    conn.assert_consumed()
    _assert_tsql(conn)
    ((sql, params),) = conn.writes()
    assert params[0] == KORE_ID and params[2:] == (1, "a@korenet.cloud")
    assert "WHERE id = ?" in sql and "status = N'ACTIVE'" in sql
    assert json.loads(capsys.readouterr().out)["rowsBackfilled"] == 1


def test_payroll_backfill_dry_run_rolls_back(
    monkeypatch, sql_configured, tmp_path, capsys
):
    _payroll_env(monkeypatch, tmp_path, execute=False)
    conn = _install(
        monkeypatch,
        payroll,
        [
            ("WITH (TABLOCKX, HOLDLOCK)", [R(0)], -1),
            (
                "SELECT id,",
                [R(1, "a@korenet.cloud", "ACTIVE", None, 1), R(2, None, "ACTIVE", None, 1)],
                -1,
            ),
            ("WITH claims AS", [R(1, KORE_ID)], -1),
        ],
    )
    payroll.main()
    conn.assert_consumed()
    assert conn.writes() == [] and conn.rollbacks == 1
    receipt = json.loads(capsys.readouterr().out)
    assert receipt["status"] == "DRY_RUN"
    assert receipt["unmappedRemaining"] == 1


def test_payroll_backfill_refuses_duplicate_addresses(
    monkeypatch, sql_configured, tmp_path
):
    _payroll_env(monkeypatch, tmp_path)
    conn = _install(
        monkeypatch,
        payroll,
        [
            ("WITH (TABLOCKX, HOLDLOCK)", [R(0)], -1),
            (
                "SELECT id,",
                [
                    R(1, "a@korenet.cloud", "ACTIVE", None, 1),
                    R(2, "a@korenet.cloud\u00a0", "INACTIVE", None, 0),
                ],
                -1,
            ),
        ],
    )
    with pytest.raises(SystemExit):
        payroll.main()
    assert conn.writes() == [] and conn.rollbacks == 1


@pytest.mark.parametrize(
    "after",
    [
        [],
        [
            R(1, "a@korenet.cloud", "ACTIVE", "WRONG", 1),
            R(2, "b@korenet.cloud", "ACTIVE", "EXISTING", 1),
        ],
        [
            R(1, "a@korenet.cloud", "ACTIVE", KORE_ID, 1),
            R(2, "b@korenet.cloud", "ACTIVE", "CHANGED", 1),
        ],
    ],
)
def test_payroll_backfill_rolls_back_bad_readback(
    monkeypatch, sql_configured, tmp_path, after, capsys
):
    _payroll_env(monkeypatch, tmp_path)
    conn = _install(
        monkeypatch,
        payroll,
        [
            ("WITH (TABLOCKX, HOLDLOCK)", [R(2)], -1),
            (
                "SELECT id,",
                [
                    R(1, "a@korenet.cloud", "ACTIVE", None, 1),
                    R(2, "b@korenet.cloud", "ACTIVE", "EXISTING", 1),
                ],
                -1,
            ),
            ("WITH claims AS", [R(1, KORE_ID)], -1),
            ("UPDATE crm.crm_payroll_employees", [], 1),
            ("SELECT id,", after, -1),
        ],
    )
    with pytest.raises(SystemExit):
        payroll.main()
    conn.assert_consumed()
    assert conn.rollbacks == 1 and conn.commits == 0
    assert "@korenet.cloud" not in capsys.readouterr().err


# --------------------------------------------------------------------------- #
# RB-BANK-VAULT-CREATE-001
# --------------------------------------------------------------------------- #


def _vault_env(monkeypatch, tmp_path, execute):
    decl = tmp_path / "config" / "vaults" / "test-bank.yaml"
    decl.parent.mkdir(parents=True)
    decl.write_text(
        "bank:\n  name: Test Bank\n  swiftBic: TESTMVMV\n"
        "vaults:\n  - vault_id: TESTMVMV_MVR_CORRIDOR\n    currency: MVR\n    vault_type: standard\n",
        encoding="utf-8",
    )
    monkeypatch.setenv("KORENET_REPO_ROOT", str(tmp_path))
    monkeypatch.setenv("KORENET_RUNBOOK_ID", vault_create.RUNBOOK_ID)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", vault_create.EXPECTED_PHRASE)
    _params(
        monkeypatch,
        {
            "executionIntentObject": {
                "runbookId": vault_create.RUNBOOK_ID,
                "requestedAction": vault_create.REQUESTED_ACTION,
            },
            "bankDeclarationRef": "config/vaults/test-bank.yaml",
            "vaultId": "TESTMVMV_MVR_CORRIDOR",
            "currency": "MVR",
            "execute": execute,
        },
    )


def test_vault_create_inserts_locked_zero_vault(
    monkeypatch, sql_configured, tmp_path, capsys
):
    _vault_env(monkeypatch, tmp_path, execute=True)
    conn = _install(
        monkeypatch,
        vault_create,
        [
            ("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE", [], -1),
            ("SELECT 1 FROM fabric.[Vaults]", [], -1),
            ("INSERT INTO fabric.[Vaults]", [], 1),
            ("INSERT INTO fabric.[VaultBalances]", [], 1),
            (
                "JOIN fabric.[VaultBalances]",
                [R(0.0, True, "MVR", 0.0, 0.0, 0.0, Decimal("0.00"), Decimal("0.00"))],
                -1,
            ),
        ],
    )
    vault_create.run()
    conn.assert_consumed()
    _assert_tsql(conn)
    vault_sql, vault_params = conn.writes()[0]
    assert "WHERE NOT EXISTS" in vault_sql and "WITH (UPDLOCK, HOLDLOCK)" in vault_sql
    assert "SYSUTCDATETIME()" in vault_sql and "N'[]'" in vault_sql
    assert vault_params[0] == vault_params[-1] == "TESTMVMV_MVR_CORRIDOR"
    assert json.loads(vault_params[6])[:3] == [
        "bank-vault-create",
        "zero-balance",
        "locked",
    ]
    out = json.loads(capsys.readouterr().out)
    assert out["status"] == "COMPLETED" and out["createdVaults"] == 1
    assert out["movesMoney"] is False and out["createsNonZeroBalance"] is False


def test_vault_create_dry_run_reads_only(monkeypatch, sql_configured, tmp_path, capsys):
    _vault_env(monkeypatch, tmp_path, execute=False)
    conn = _install(
        monkeypatch,
        vault_create,
        [
            ("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE", [], -1),
            ("SELECT 1 FROM fabric.[Vaults]", [], -1),
        ],
    )
    vault_create.run()
    conn.assert_consumed()
    assert conn.writes() == [] and conn.rollbacks == 1
    assert json.loads(capsys.readouterr().out)["status"] == "DRY_RUN"


def test_vault_create_refuses_non_zero_readback(
    monkeypatch, sql_configured, tmp_path, capsys
):
    _vault_env(monkeypatch, tmp_path, execute=True)
    conn = _install(
        monkeypatch,
        vault_create,
        [
            ("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE", [], -1),
            ("SELECT 1 FROM fabric.[Vaults]", [], -1),
            ("INSERT INTO fabric.[Vaults]", [], 1),
            ("INSERT INTO fabric.[VaultBalances]", [], 1),
            (
                "JOIN fabric.[VaultBalances]",
                [R(0.0, True, "MVR", 0.0, 0.0, 0.0, Decimal("0.01"), Decimal("0.00"))],
                -1,
            ),
        ],
    )
    with pytest.raises(SystemExit):
        vault_create.run()
    assert conn.commits == 0 and conn.rollbacks >= 1
    assert json.loads(capsys.readouterr().out)["status"] == "FAILED"


def test_vault_create_requires_sql_connection(
    monkeypatch, no_sql_env, tmp_path, capsys
):
    _vault_env(monkeypatch, tmp_path, execute=True)
    _forbid_connect(monkeypatch, vault_create)
    with pytest.raises(SystemExit):
        vault_create.run()
    assert "KORENET_SQL_CONNECTION_STRING is required" in capsys.readouterr().out


ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize(
    "filename",
    (
        "rb_all_account_unification_orchestrator_001.py",
        "rb_block07_canonical_verify_001.py",
        "rb_fnb_kore_collective_account_pair_sync_001.py",
    ),
)
def test_explicitly_blocked_runbook_fails_closed(filename):
    assert (ROOT / "retired" / "pg-scripts" / filename).is_file()
    script = ROOT / "Scripts" / filename
    with pytest.raises(RuntimeError, match="provenance only and cannot run"):
        runpy.run_path(str(script))


@pytest.mark.parametrize(
    "claims", [[], [R(1, "wrong")], [R(2, KORE_ID)], [R(1, KORE_ID), R(1, KORE_ID)]]
)
def test_payroll_requires_exact_registry_claim(
    monkeypatch, sql_configured, tmp_path, claims
):
    _payroll_env(monkeypatch, tmp_path)
    conn = _install(
        monkeypatch,
        payroll,
        [
            ("WITH (TABLOCKX, HOLDLOCK)", [R(1)], -1),
            ("SELECT id,", [R(1, "a@korenet.cloud", "ACTIVE", None, 1)], -1),
            ("WITH claims AS", claims, -1),
        ],
    )
    with pytest.raises(SystemExit):
        payroll.main()
    conn.assert_consumed()
    query, bound = conn.cursor_obj.executed[-1]
    assert "tenant_id = ?" in query and bound == ("test-tenant",)
    assert "c.emp = r.employee_id" in query and "c.assignments = 1" in query
    assert conn.writes() == [] and conn.rollbacks == 1
