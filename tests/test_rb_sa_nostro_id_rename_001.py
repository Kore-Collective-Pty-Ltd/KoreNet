"""Tests for RB-SA-NOSTRO-ID-RENAME-001 (TymeBank / Bank Zero stable-id rename)."""

import importlib.util
import json
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "rb_sa_nostro_id_rename_001", ROOT / "Scripts" / "rb_sa_nostro_id_rename_001.py"
)
rb = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = rb
_spec.loader.exec_module(rb)

OLD_VAULT = "OMEGA777-NOSTRO-TYMEZAJJ-ZAR"
NEW_VAULT = "OMEGA777-NOSTRO-CBZAZAJJ-ZAR"
OLD_LEDGER = "LEDGER-TYMEZAJJ-NOSTRO-ZAR"
NEW_LEDGER = "LEDGER-CBZAZAJJ-NOSTRO-ZAR"

VAULT_ID = rb.Column("fabric", "Vaults", "Id", unique=True)
BAL_VAULT = rb.Column("fabric", "VaultBalances", "VaultId", unique=True)
NOSTRO_VAULT = rb.Column("dbo", "nostro_accounts", "vault_id")
NOSTRO_SWIFT = rb.Column("dbo", "nostro_accounts", "swift_code")
LEDGER_ACCOUNT = rb.Column("ledger", "accounts", "account_id", unique=True)
NODE_ID = rb.Column("railsync", "bank_agent_node", "node_id", unique=True)
AUDIT_BIC = rb.Column("fabric", "PaymentAuditLog", "creditor_bic")
NAME = rb.Column("fabric", "Vaults", "VaultName")
SHADOW_BANK = rb.Column("railsync", "bank_shadow_ledger", "bank_id", append_only=True)


class MemoryStore:
    def __init__(self, tables, vaults):
        self.tables = {k: list(v) for k, v in tables.items()}
        self.vaults = dict(vaults)
        self.committed = False
        self.rolled_back = False
        self.mutations = 0
        self.locked = False
        self.surveyed_locked = []

    def begin_locked(self):
        self.locked = True

    def columns(self):
        return [
            VAULT_ID,
            BAL_VAULT,
            NOSTRO_VAULT,
            NOSTRO_SWIFT,
            LEDGER_ACCOUNT,
            NODE_ID,
            AUDIT_BIC,
            NAME,
            SHADOW_BANK,
        ]

    def _values(self, column):
        if column.is_vault_pk:
            return list(self.vaults)
        return self.tables.setdefault(column.key, [])

    def counts(self, column, values):
        if self.locked:
            self.surveyed_locked.append(column.key)
        data = self._values(column)
        return {v: data.count(v) for v in values if v in data}

    def vault_rows(self, ids):
        return {i: self.vaults[i] for i in ids if i in self.vaults}

    def vault_totals(self):
        return len(self.vaults), sum(r[0] for r in self.vaults.values())

    def copy_vault(self, old, new):
        self.mutations += 1
        if new in self.vaults:
            return 0
        self.vaults[new] = self.vaults[old]
        return 1

    def replace_value(self, column, old, new):
        self.mutations += 1
        data = self._values(column)
        n = data.count(old)
        self.tables[column.key] = [new if v == old else v for v in data]
        return n

    def delete_vault(self, old):
        self.mutations += 1
        return 1 if self.vaults.pop(old, None) is not None else 0

    def commit(self):
        self.committed = True
        self.locked = False

    def rollback(self):
        self.rolled_back = True


def legacy_store():
    return MemoryStore(
        {
            BAL_VAULT.key: [OLD_VAULT, "OTHER"],
            NOSTRO_VAULT.key: [OLD_VAULT],
            NOSTRO_SWIFT.key: ["TYMEZAJJ", "FIRNZAJJ"],
            LEDGER_ACCOUNT.key: [OLD_LEDGER, "VAULT-" + OLD_VAULT],
            NODE_ID.key: ["BANK_TYMEZAJJ", "BANK_SBZAZAJJ"],
            AUDIT_BIC.key: ["TYMEZAJJ"],
            NAME.key: ["TYMEZAJJ"],
            SHADOW_BANK.key: ["TYMEZAJJ"],
        },
        {OLD_VAULT: (0, "ZAR"), "OTHER": (100, "ZAR")},
    )


def test_dry_run_plans_without_mutating():
    store = legacy_store()
    result = rb.run(store, execute=False)
    assert result["status"] == "DRY_RUN"
    assert store.mutations == 0 and store.rolled_back and not store.committed
    planned = {(u["column"], u["old"], u["new"]) for u in result["updates"]}
    assert ("fabric.Vaults.Id", OLD_VAULT, NEW_VAULT) in planned
    assert ("ledger.accounts.account_id", OLD_LEDGER, NEW_LEDGER) in planned
    assert ("dbo.nostro_accounts.swift_code", "TYMEZAJJ", "CBZAZAJJ") in planned
    assert (
        "railsync.bank_agent_node.node_id",
        "BANK_TYMEZAJJ",
        "BANK_CBZAZAJJ",
    ) in planned


def test_execute_renames_vault_and_references_and_preserves_balances():
    store = legacy_store()
    result = rb.run(store, execute=True)
    assert result["status"] == "COMPLETED" and store.committed
    assert OLD_VAULT not in store.vaults and store.vaults[NEW_VAULT] == (0, "ZAR")
    assert store.vaults["OTHER"] == (100, "ZAR")
    assert store.tables[BAL_VAULT.key] == [NEW_VAULT, "OTHER"]
    assert store.tables[NOSTRO_VAULT.key] == [NEW_VAULT]
    assert store.tables[NOSTRO_SWIFT.key] == ["CBZAZAJJ", "FIRNZAJJ"]
    assert store.tables[LEDGER_ACCOUNT.key] == [NEW_LEDGER, "VAULT-" + NEW_VAULT]
    assert store.tables[NODE_ID.key] == ["BANK_CBZAZAJJ", "BANK_SBZAZAJJ"]


def test_bare_bic_only_rewritten_in_bic_columns_and_history_preserved():
    store = legacy_store()
    result = rb.run(store, execute=True)
    assert store.tables[NAME.key] == ["TYMEZAJJ"]
    assert store.tables[AUDIT_BIC.key] == ["TYMEZAJJ"]
    assert store.tables[SHADOW_BANK.key] == ["TYMEZAJJ"]
    assert result["preservedHistoricalReferences"] == {
        AUDIT_BIC.key: {"TYMEZAJJ": 1},
        SHADOW_BANK.key: {"TYMEZAJJ": 1},
    }


def test_rerun_is_no_change():
    store = legacy_store()
    rb.run(store, execute=True)
    store.committed = False
    assert rb.run(store, execute=True)["status"] == "NO_CHANGE"
    assert not store.committed


def test_fails_closed_when_new_vault_already_exists(monkeypatch):
    monkeypatch.setattr(rb, "MERGE_INTO_EXISTING_VAULTS", frozenset())
    store = legacy_store()
    store.vaults[NEW_VAULT] = (0, "ZAR")
    with pytest.raises(rb.RunbookFailure, match="already present"):
        rb.run(store, execute=True)
    assert store.mutations == 0 and not store.committed


def _merge_store():
    store = legacy_store()
    store.vaults[NEW_VAULT] = (0, "ZAR", "kept")
    return store


def test_merge_keeps_existing_new_vault_and_drops_old_row():
    store = _merge_store()
    dry = rb.run(store, execute=False)
    assert dry["status"] == "DRY_RUN" and store.mutations == 0
    assert dry["vaultMerges"] == [{"old": OLD_VAULT, "new": NEW_VAULT}]
    result = rb.run(store, execute=True)
    assert result["status"] == "COMPLETED" and store.committed
    assert OLD_VAULT not in store.vaults and store.vaults[NEW_VAULT] == (
        0,
        "ZAR",
        "kept",
    )
    assert store.tables[BAL_VAULT.key] == [NEW_VAULT, "OTHER"]
    assert store.tables[LEDGER_ACCOUNT.key] == [NEW_LEDGER, "VAULT-" + NEW_VAULT]
    assert rb.run(store, execute=True)["status"] == "NO_CHANGE"


@pytest.mark.parametrize(
    "old_row,reason",
    [((5, "ZAR"), "balance is not zero"), ((0, "USD"), "currency differs")],
)
def test_merge_refused_unless_old_vault_empty_and_same_currency(old_row, reason):
    store = _merge_store()
    store.vaults[OLD_VAULT] = old_row
    with pytest.raises(rb.RunbookFailure, match="merge precondition") as err:
        rb.run(store, execute=True)
    assert reason in err.value.extra["blockers"][0]["reason"]
    assert store.mutations == 0 and not store.committed


def test_merge_still_fails_closed_on_other_unique_conflicts():
    store = _merge_store()
    store.tables[BAL_VAULT.key].append(NEW_VAULT)
    with pytest.raises(rb.RunbookFailure, match="already present"):
        rb.run(store, execute=True)
    assert store.mutations == 0


def test_owner_preserved_columns_are_reported_not_rewritten():
    col = rb.Column("payments", "payment_instructions", "creditor_bic")
    store = legacy_store()
    store.columns = lambda: [*MemoryStore.columns(store), col]
    store.tables[col.key] = ["ZERBZAJJ"]
    result = rb.run(store, execute=True)
    assert store.tables[col.key] == ["ZERBZAJJ"]
    assert result["preservedHistoricalReferences"][col.key] == {"ZERBZAJJ": 1}


def test_fails_closed_on_unexpected_schema():
    store = legacy_store()
    store.columns = lambda: [NOSTRO_VAULT]
    with pytest.raises(rb.RunbookFailure, match="fabric.Vaults.Id"):
        rb.run(store, execute=True)


def test_fails_closed_when_balance_changes_mid_run():
    store = legacy_store()
    original = store.replace_value

    def drifting(column, old, new):
        store.vaults["OTHER"] = (99, "ZAR")
        return original(column, old, new)

    store.replace_value = drifting
    with pytest.raises(rb.RunbookFailure):
        rb.run(store, execute=True)
    assert not store.committed


def _args(**overrides):
    base = ["--correlation-id", "c-1", "--confirmation-phrase", rb.EXPECTED_PHRASE]
    for flag, value in overrides.items():
        i = base.index("--" + flag.replace("_", "-"))
        base[i + 1] = value
    return base


@pytest.mark.parametrize(
    "override,reason",
    [
        ({"confirmation_phrase": "nope"}, "confirmation phrase mismatch"),
        ({"correlation_id": ""}, "correlation id is required"),
    ],
)
def test_gate_rejects_before_connecting(override, reason, capsys, monkeypatch):
    monkeypatch.delenv("KORENET_SQL_CONNECTION_STRING", raising=False)
    assert rb.main(_args(**override)) == 1
    event = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert event["status"] == "FAILED" and reason in event["reason"]


def test_spec_binds_the_shipped_rename_map():
    import yaml

    spec = yaml.safe_load(
        (ROOT / "config/runbooks/RB-SA-NOSTRO-ID-RENAME-001.yaml").read_text()
    )
    assert spec["mappingSha256"] == rb.mapping_sha256()
    assert spec["renamePolicy"]["ids"] == rb.ID_RENAMES
    assert spec["renamePolicy"]["bareBics"] == rb.BIC_RENAMES
    assert (
        set(spec["renamePolicy"]["mergeIntoExistingVaults"])
        == rb.MERGE_INTO_EXISTING_VAULTS
    )
    assert set(spec["renamePolicy"]["preservedColumns"]) == rb.PRESERVED_COLUMNS
    assert spec["executionIntent"]["requestedAction"] == rb.REQUESTED_ACTION


def test_mapping_matches_bank_profiles():
    tyme = (ROOT / "config/banks/tyme-bank.yaml").read_text()
    zero = (ROOT / "config/banks/bank-zero.yaml").read_text()
    assert 'swiftCode: "CBZAZAJJ"' in tyme and 'swiftCode: "ZERMZAJJ"' in zero
    assert rb.ID_RENAMES["VAULT-" + OLD_VAULT] == "VAULT-" + NEW_VAULT
    for old, new in rb.ID_RENAMES.items():
        assert (
            old.replace("TYMEZAJJ", "CBZAZAJJ").replace("ZERBZAJJ", "ZERMZAJJ") == new
        )


def test_repo_config_uses_renamed_ids():
    for rel in [
        "config/banking/sa-bank-supernode-wiring.v1.yaml",
        "config/vaults/omega777-sa-nostro-estate.v1.yaml",
        "config/settlement/settlement-authority.v1.yaml",
        "Rtn.Module/Bridges/BridgeRegistry.cs",
    ]:
        text = (ROOT / rel).read_text(errors="replace")
        assert "TYMEZAJJ" not in text and "ZERBZAJJ" not in text, rel
    manifest = json.loads(
        (ROOT / "config/vaults/vault-recon-backfill.v1.json").read_text()
    )
    ids = {v["id"] for v in manifest["vaults"]}
    assert {NEW_VAULT, "OMEGA777-NOSTRO-ZERMZAJJ-ZAR"} <= ids
    assert not ids & set(rb.VAULT_IDS)


def test_database_error_emits_structured_failure(capsys, monkeypatch):
    import _sql_env

    monkeypatch.setattr(
        _sql_env, "try_sql_connection_string", lambda env=None: "Server=x"
    )

    def boom(_):
        raise RuntimeError("login timeout")

    monkeypatch.setattr(_sql_env, "connect", boom)
    assert rb.main(_args()) == 1
    event = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert event["status"] == "FAILED" and event["correlationId"] == "c-1"
    assert event["errorType"] == "RuntimeError"


def test_sql_store_columns_reads_unique_and_append_only_flags():
    class Cursor:
        def execute(self, sql, *params):
            self.sql = sql

        def fetchall(self):
            return [
                ("settlement", "inward_statements", "swift", 0, 1),
                ("ledger", "accounts", "account_id", 1, 0),
            ]

    class Conn:
        def cursor(self):
            return Cursor()

    cols = rb.SqlStore(Conn()).columns()
    assert cols == [
        rb.Column("settlement", "inward_statements", "swift", False, True),
        rb.Column("ledger", "accounts", "account_id", True, False),
    ]
    preserved = rb.candidate_columns(type("S", (), {"columns": lambda self: cols})())[1]
    assert preserved == [cols[0]]


@pytest.mark.parametrize(
    "table",
    [
        "bank_shadow_ledger",
        "bank_ledger_sync",
        "bank_reconciliation",
        "bank_node_readiness",
        "inward_statements",
    ],
)
def test_bank_evidence_tables_preserved_without_triggers(table):
    col = rb.Column("railsync", table, "bank_id")
    store = type("S", (), {"columns": lambda self: [col]})()
    assert rb.candidate_columns(store) == ([], [col])


def test_dry_run_takes_no_locks():
    store = legacy_store()
    rb.run(store, execute=False)
    assert not store.locked and store.surveyed_locked == []


def test_execute_locks_only_tables_holding_old_ids():
    store = legacy_store()
    rb.run(store, execute=True)
    assert store.surveyed_locked and not store.locked
    locked = set(store.surveyed_locked)
    assert VAULT_ID.key in locked and LEDGER_ACCOUNT.key in locked
    assert AUDIT_BIC.key not in locked and SHADOW_BANK.key not in locked


def test_sql_store_lock_hints_only_after_begin_locked():
    class Cursor:
        def __init__(self):
            self.sqls = []

        def execute(self, sql, *params):
            self.sqls.append(sql)

        def fetchall(self):
            return []

    class Conn:
        def __init__(self):
            self.c = Cursor()
            self.rolled_back = 0

        def cursor(self):
            return self.c

        def rollback(self):
            self.rolled_back += 1

    conn = Conn()
    store = rb.SqlStore(conn)
    store.counts(VAULT_ID, ["A"])
    assert "READ COMMITTED" in conn.c.sqls[0] and "WITH (" not in conn.c.sqls[-1]
    store.begin_locked()
    store.counts(VAULT_ID, ["A"])
    assert conn.rolled_back == 1
    assert any("LOCK_TIMEOUT" in s for s in conn.c.sqls)
    assert any("SERIALIZABLE" in s for s in conn.c.sqls)
    assert "WITH (UPDLOCK, HOLDLOCK)" in conn.c.sqls[-1]


def _late_writer_store():
    store = legacy_store()
    original = store.begin_locked

    def begin_locked_after_late_write():
        store.tables[NAME.key].append(OLD_VAULT)
        original()

    store.begin_locked = begin_locked_after_late_write
    return store


def test_late_write_to_unlocked_column_is_reported_after_commit():
    store = _late_writer_store()
    result = rb.run(store, execute=True)
    assert store.committed and NAME.key not in store.surveyed_locked
    assert result["status"] == "RESIDUAL_OLD_IDS"
    assert result["residualOldIds"] == {NAME.key: {OLD_VAULT: 1}}
    store.begin_locked = lambda: setattr(store, "locked", True)
    healed = rb.run(store, execute=True)
    assert healed["status"] == "COMPLETED"
    assert OLD_VAULT not in store.tables[NAME.key]
    assert NEW_VAULT in store.tables[NAME.key] and NEW_VAULT in store.vaults


def test_residual_old_ids_exit_non_zero(capsys, monkeypatch):
    import _sql_env

    class Conn:
        def rollback(self):
            pass

        def close(self):
            pass

    monkeypatch.setattr(
        _sql_env, "try_sql_connection_string", lambda env=None: "Server=x"
    )
    monkeypatch.setattr(_sql_env, "connect", lambda _: Conn())
    monkeypatch.setattr(rb, "SqlStore", lambda _: _late_writer_store())
    assert rb.main(_args() + ["--execute"]) == 1
    event = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert event["status"] == "RESIDUAL_OLD_IDS"
    assert event["residualOldIds"] == {NAME.key: {OLD_VAULT: 1}}


def test_sql_store_commit_drops_lock_hints():
    class Cursor:
        def __init__(self):
            self.sqls = []

        def execute(self, sql, *params):
            self.sqls.append(sql)

        def fetchall(self):
            return []

    class Conn:
        def __init__(self):
            self.c = Cursor()

        def cursor(self):
            return self.c

        def rollback(self):
            pass

        def commit(self):
            pass

    conn = Conn()
    store = rb.SqlStore(conn)
    store.begin_locked()
    store.commit()
    assert "READ COMMITTED" in conn.c.sqls[-1]
    store.counts(VAULT_ID, ["A"])
    assert "WITH (" not in conn.c.sqls[-1]


def test_sweep_error_after_commit_is_not_reported_as_rollback(capsys, monkeypatch):
    import _sql_env

    class Conn:
        def rollback(self):
            pass

        def close(self):
            pass

    store = legacy_store()
    original = store.counts

    def counts(column, values):
        if store.committed:
            raise RuntimeError("connection lost")
        return original(column, values)

    store.counts = counts
    monkeypatch.setattr(
        _sql_env, "try_sql_connection_string", lambda env=None: "Server=x"
    )
    monkeypatch.setattr(_sql_env, "connect", lambda _: Conn())
    monkeypatch.setattr(rb, "SqlStore", lambda _: store)
    assert rb.main(_args() + ["--execute"]) == 1
    event = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert store.committed and NEW_VAULT in store.vaults
    assert event["status"] == "RESIDUAL_SWEEP_FAILED" and event["committed"] is True
    assert "rolled back" not in event["reason"]
    assert event["errorType"] == "RuntimeError"
