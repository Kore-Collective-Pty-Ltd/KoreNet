#!/usr/bin/env python3
"""RB-SA-NOSTRO-ID-RENAME-001 — rename stable TymeBank / Bank Zero ids that embed retired BICs.

TymeBank's BIC is CBZAZAJJ (not TYMEZAJJ) and Bank Zero's is ZERMZAJJ (not ZERBZAJJ), per
config/banks/*.yaml. The nostro vault ids, ledger account ids and fleet node ids still embed the
retired codes, and SettlementLedgerPostingService derives LEDGER-{BIC}-NOSTRO-{ccy} from the
current BIC, so new postings would no longer reach the existing accounts.

This runbook rewrites exact values only (never substrings) in KoreNetProd columns whose names
mark them as vault / ledger / node / bank / BIC keys. fabric.Vaults.Id is renamed by copying the
row under the new id, repointing every referencing column, then deleting the old row, so foreign
keys stay valid. Old vaults in MERGE_INTO_EXISTING_VAULTS already have a row under the new id; that
row is kept unchanged, references are repointed to it and the old row is deleted, but only if the
old row's balance is 0 and its currency and owner match. Balances are copied unchanged; the runbook moves no money. Dry run by default;
one SERIALIZABLE transaction (after an unlocked scan that picks the tables to lock); any failed pre/postcondition rolls everything back.
Columns left unlocked can gain an old id from a concurrent writer, so after commit every scanned
column is swept again and any old id found fails the run (RESIDUAL_OLD_IDS); a re-run repoints it.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import pathlib
import re
import sys
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Protocol

for _d in [*pathlib.Path(__file__).resolve().parents, pathlib.Path.cwd()]:
    if (_d / "Scripts" / "_sql_env.py").exists():
        sys.path.insert(0, str(_d / "Scripts"))
        break

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from korenet_infrastructure.gates.autonomy_latch import require_autonomy  # noqa: E402

RUNBOOK_ID = "RB-SA-NOSTRO-ID-RENAME-001"
EXPECTED_PHRASE = f"CONFIRM RUNBOOK EXECUTION: {RUNBOOK_ID}"
REQUESTED_ACTION = "RENAME_SA_NOSTRO_STABLE_IDS"

ID_RENAMES: dict[str, str] = {
    "OMEGA777-NOSTRO-TYMEZAJJ-ZAR": "OMEGA777-NOSTRO-CBZAZAJJ-ZAR",
    "OMEGA777-NOSTRO-ZERBZAJJ-ZAR": "OMEGA777-NOSTRO-ZERMZAJJ-ZAR",
    "LEDGER-TYMEZAJJ-NOSTRO-ZAR": "LEDGER-CBZAZAJJ-NOSTRO-ZAR",
    "LEDGER-ZERBZAJJ-NOSTRO-ZAR": "LEDGER-ZERMZAJJ-NOSTRO-ZAR",
    "BANK_TYMEZAJJ": "BANK_CBZAZAJJ",
    "BANK_ZERBZAJJ": "BANK_ZERMZAJJ",
    "SN-TYMEZAJJ": "SN-CBZAZAJJ",
    "SN-ZERBZAJJ": "SN-ZERMZAJJ",
}
BIC_RENAMES: dict[str, str] = {"TYMEZAJJ": "CBZAZAJJ", "ZERBZAJJ": "ZERMZAJJ"}
VAULT_IDS = {k: v for k, v in ID_RENAMES.items() if k.startswith("OMEGA777-NOSTRO-")}
# SettlementLedgerPostingService.VaultAccount derives VAULT-{vaultId} ledger accounts.
ID_RENAMES.update({f"VAULT-{old}": f"VAULT-{new}" for old, new in VAULT_IDS.items()})

KEY_COLUMN = re.compile(
    r"vault|account|ledger|nostro|node|bank|bridge|fleet|supernode|swift|bic", re.I
)
BIC_COLUMN = re.compile(r"swift|bic|bank_?id|bank_?code", re.I)
# Records of what already happened keep the ids they were written with.
PRESERVED_TABLE = re.compile(
    r"audit|history|event|log|outbox|archive|snapshot|receipt|evidence|confirmation"
    r"|shadow_ledger|ledger_sync|bank_reconciliation|node_readiness|inward_|state_transition",
    re.I,
)
VAULTS_TABLE = ("fabric", "Vaults")
# Owner decision: TymeBank already has a configured vault under its new id (custodian, multisig 3,
# zero limits) beside the empty legacy row; keep the configured one and drop the legacy row.
MERGE_INTO_EXISTING_VAULTS = frozenset({"OMEGA777-NOSTRO-TYMEZAJJ-ZAR"})
# Owner decision: past payment and settlement records keep the BIC / vault id they were sent with.
PRESERVED_COLUMNS = frozenset(
    {
        "fabric.settlement_transactions.bank_swift",
        "payments.payment_instructions.creditor_bic",
        "payments.payment_instructions.debtor_account",
        "ledger_finality.transactions.ReceiverBankCode",
    }
)


def mapping_sha256() -> str:
    payload = {
        "ids": ID_RENAMES,
        "bics": BIC_RENAMES,
        "mergeIntoExistingVaults": sorted(MERGE_INTO_EXISTING_VAULTS),
        "preservedColumns": sorted(PRESERVED_COLUMNS),
    }
    return hashlib.sha256(
        json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


@dataclass(frozen=True)
class Column:
    schema: str
    table: str
    column: str
    unique: bool = False
    append_only: bool = False

    @property
    def key(self) -> str:
        return f"{self.schema}.{self.table}.{self.column}"

    @property
    def is_vault_pk(self) -> bool:
        return (self.schema, self.table) == VAULTS_TABLE and self.column == "Id"


class Store(Protocol):
    def columns(self) -> list[Column]: ...
    def begin_locked(self) -> None: ...
    def counts(self, column: Column, values: list[str]) -> dict[str, int]: ...
    def vault_rows(self, ids: list[str]) -> dict[str, tuple]: ...
    def vault_totals(self) -> tuple[int, Any]: ...
    def copy_vault(self, old: str, new: str) -> int: ...
    def replace_value(self, column: Column, old: str, new: str) -> int: ...
    def delete_vault(self, old: str) -> int: ...
    def commit(self) -> None: ...
    def rollback(self) -> None: ...


class RunbookFailure(Exception):
    def __init__(self, reason: str, **extra: Any) -> None:
        super().__init__(reason)
        self.reason = reason
        self.extra = extra


def renames_for(column: Column) -> dict[str, str]:
    renames = dict(ID_RENAMES)
    if BIC_COLUMN.search(column.column):
        renames.update(BIC_RENAMES)
    return renames


def candidate_columns(store: Store) -> tuple[list[Column], list[Column]]:
    keyed = [c for c in store.columns() if KEY_COLUMN.search(c.column) or c.is_vault_pk]
    preserved = [
        c
        for c in keyed
        if c.append_only
        or PRESERVED_TABLE.search(c.table)
        or c.key in PRESERVED_COLUMNS
    ]
    return [c for c in keyed if c not in preserved], preserved


def survey(store: Store, columns: list[Column]) -> dict[str, dict[str, int]]:
    found: dict[str, dict[str, int]] = {}
    for col in columns:
        renames = renames_for(col)
        counts = store.counts(col, sorted({*renames, *renames.values()}))
        hits = {v: n for v, n in counts.items() if n}
        if hits:
            found[col.key] = hits
    return found


def old_id_hits(
    columns: list[Column], found: dict[str, dict[str, int]]
) -> dict[str, dict[str, int]]:
    residual: dict[str, dict[str, int]] = {}
    for col in columns:
        olds = renames_for(col)
        hits = {v: n for v, n in found.get(col.key, {}).items() if v in olds}
        if hits:
            residual[col.key] = hits
    return residual


def build_plan(
    columns: list[Column], found: dict[str, dict[str, int]]
) -> dict[str, Any]:
    updates, conflicts, merges = [], [], []
    for col in columns:
        hits = found.get(col.key, {})
        for old, new in renames_for(col).items():
            if not hits.get(old):
                continue
            if col.is_vault_pk and hits.get(new) and old in MERGE_INTO_EXISTING_VAULTS:
                merges.append({"old": old, "new": new})
            elif (col.unique or col.is_vault_pk) and hits.get(new):
                conflicts.append({"column": col.key, "old": old, "new": new})
            updates.append(
                {"column": col.key, "old": old, "new": new, "rows": hits[old]}
            )
    return {"updates": updates, "conflicts": conflicts, "vaultMerges": merges}


def merge_blockers(store: Store, merges: list[dict[str, str]]) -> list[dict[str, Any]]:
    """Rows are (Balance, Currency, ...[, OwnerId]); merging must not drop a balance."""
    rows = store.vault_rows([m["old"] for m in merges] + [m["new"] for m in merges])
    blockers = []
    for m in merges:
        old, new = rows.get(m["old"]), rows.get(m["new"])
        if old is None or new is None:
            blockers.append({**m, "reason": "vault row missing"})
        elif old[0] != 0:
            blockers.append({**m, "reason": "old vault balance is not zero"})
        elif old[1] != new[1]:
            blockers.append({**m, "reason": "currency differs"})
        elif len(old) > 4 and old[4] != new[4]:
            blockers.append({**m, "reason": "owner differs"})
    return blockers


def run(store: Store, execute: bool) -> dict[str, Any]:
    columns, preserved = candidate_columns(store)
    by_key = {c.key: c for c in columns}
    if "fabric.Vaults.Id" not in by_key:
        raise RunbookFailure(
            "fabric.Vaults.Id not found; refusing to run against an unexpected schema"
        )
    before = survey(store, columns)
    preserved_hits = survey(store, preserved)
    all_columns = columns
    if execute:
        # The full scan runs without locks; only the tables that hold old ids are
        # re-surveyed under SERIALIZABLE update locks, so production writers are
        # blocked for the short rename window rather than the whole scan.
        columns = [c for c in columns if c.key in before or c.is_vault_pk]
        store.begin_locked()
        before = survey(store, columns)
    plan = build_plan(columns, before)
    result: dict[str, Any] = {
        "mappingSha256": mapping_sha256(),
        "columnsScanned": len(columns),
        "preservedHistoricalReferences": preserved_hits,
        **plan,
    }
    if plan["conflicts"]:
        store.rollback()
        raise RunbookFailure(
            "new id already present beside old id; resolve manually",
            conflicts=plan["conflicts"],
        )
    blockers = merge_blockers(store, plan["vaultMerges"])
    if blockers:
        store.rollback()
        raise RunbookFailure(
            "vault merge precondition failed; resolve manually", blockers=blockers
        )
    if not plan["updates"]:
        store.rollback()
        return {"status": "NO_CHANGE", **result}
    if not execute:
        store.rollback()
        return {"status": "DRY_RUN", **result}

    count_before, total_before = store.vault_totals()
    vault_olds = [
        u["old"] for u in plan["updates"] if u["column"] == "fabric.Vaults.Id"
    ]
    merged = {m["old"] for m in plan["vaultMerges"]}
    rows_before = store.vault_rows(vault_olds)
    kept_before = store.vault_rows([VAULT_IDS[o] for o in merged])
    for old in vault_olds:
        if old in merged:
            continue
        if store.copy_vault(old, VAULT_IDS[old]) != 1:
            raise RunbookFailure(
                "vault copy did not insert exactly one row", vaultId=old
            )
    for u in plan["updates"]:
        col = by_key[u["column"]]
        if col.is_vault_pk:
            continue
        changed = store.replace_value(col, u["old"], u["new"])
        if changed != u["rows"]:
            raise RunbookFailure(
                "row count changed between survey and update", **u, changed=changed
            )
    for old in vault_olds:
        if store.delete_vault(old) != 1:
            raise RunbookFailure(
                "old vault row was not deleted exactly once", vaultId=old
            )

    rows_after = store.vault_rows([VAULT_IDS[o] for o in vault_olds])
    for old in vault_olds:
        expected = (
            kept_before.get(VAULT_IDS[old]) if old in merged else rows_before.get(old)
        )
        if rows_after.get(VAULT_IDS[old]) != expected:
            raise RunbookFailure(
                "renamed vault row differs from the original", vaultId=old
            )
    if store.vault_totals() != (count_before - len(merged), total_before):
        raise RunbookFailure("fabric.Vaults row count or balance total changed")
    after = survey(store, columns)
    for u in plan["updates"]:
        left = after.get(u["column"], {}).get(u["old"], 0)
        added = (
            0 if u["column"] == "fabric.Vaults.Id" and u["old"] in merged else u["rows"]
        )
        expected_new = before.get(u["column"], {}).get(u["new"], 0) + added
        if left or after.get(u["column"], {}).get(u["new"], 0) != expected_new:
            raise RunbookFailure("postcondition failed", **u, oldLeft=left)
    store.commit()
    # A writer can add an old id to a column that held none during the unlocked scan;
    # that column was never locked, so check every scanned column once more.
    try:
        residual = old_id_hits(all_columns, survey(store, all_columns))
        store.rollback()
    except Exception as exc:  # noqa: BLE001 - the rename is already committed
        return {
            "status": "RESIDUAL_SWEEP_FAILED",
            **result,
            "vaultsRenamed": vault_olds,
            "errorType": type(exc).__name__,
        }
    if residual:
        return {
            "status": "RESIDUAL_OLD_IDS",
            **result,
            "vaultsRenamed": vault_olds,
            "residualOldIds": residual,
        }
    return {"status": "COMPLETED", **result, "vaultsRenamed": vault_olds}


class SqlStore:
    """T-SQL implementation for KoreNetProd (Azure SQL)."""

    COLUMNS_SQL = """
    SELECT s.name, t.name, c.name,
           CASE WHEN EXISTS (
               SELECT 1 FROM sys.indexes i
                 JOIN sys.index_columns ic ON ic.object_id = i.object_id AND ic.index_id = i.index_id
                WHERE i.object_id = t.object_id AND i.is_unique = 1 AND ic.column_id = c.column_id
                  AND (SELECT COUNT(*) FROM sys.index_columns x
                        WHERE x.object_id = i.object_id AND x.index_id = i.index_id AND x.is_included_column = 0) = 1)
           THEN 1 ELSE 0 END,
           CASE WHEN EXISTS (
               SELECT 1 FROM sys.triggers tr
                 JOIN sys.trigger_events e ON e.object_id = tr.object_id AND e.type_desc = 'UPDATE'
                 JOIN sys.sql_modules m ON m.object_id = tr.object_id
                WHERE tr.parent_id = t.object_id AND tr.is_disabled = 0
                  AND (m.definition LIKE '%append-only%' OR m.definition LIKE '%immutable%'))
           THEN 1 ELSE 0 END
      FROM sys.tables t
      JOIN sys.schemas s ON s.schema_id = t.schema_id
      JOIN sys.columns c ON c.object_id = t.object_id
      JOIN sys.types ty ON ty.user_type_id = c.user_type_id
     WHERE ty.name IN ('char', 'varchar', 'nchar', 'nvarchar') AND c.is_computed = 0
       AND t.is_ms_shipped = 0
    """

    LOCK_TIMEOUT_MS = 10000

    def __init__(self, connection) -> None:
        self.connection = connection
        self.cursor = connection.cursor()
        self.locked = False
        self.cursor.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")

    def begin_locked(self) -> None:
        self.connection.rollback()
        self.cursor.execute(f"SET LOCK_TIMEOUT {self.LOCK_TIMEOUT_MS}")
        self.cursor.execute("SET TRANSACTION ISOLATION LEVEL SERIALIZABLE")
        self.locked = True

    @staticmethod
    def _q(name: str) -> str:
        return "[" + name.replace("]", "]]") + "]"

    def _hint(self, hints: str) -> str:
        return f" WITH ({hints})" if self.locked else ""

    def _table(self, column: Column) -> str:
        return f"{self._q(column.schema)}.{self._q(column.table)}"

    def columns(self) -> list[Column]:
        self.cursor.execute(self.COLUMNS_SQL)
        return [
            Column(s, t, c, bool(u), bool(i))
            for s, t, c, u, i in self.cursor.fetchall()
        ]

    def counts(self, column: Column, values: list[str]) -> dict[str, int]:
        marks = ",".join("?" for _ in values)
        col = self._q(column.column)
        self.cursor.execute(
            f"SELECT {col}, COUNT(*) FROM {self._table(column)}{self._hint('UPDLOCK, HOLDLOCK')} "
            f"WHERE {col} IN ({marks}) GROUP BY {col}",
            tuple(values),
        )
        return {str(v): int(n) for v, n in self.cursor.fetchall()}

    def vault_rows(self, ids: list[str]) -> dict[str, tuple]:
        if not ids:
            return {}
        marks = ",".join("?" for _ in ids)
        self.cursor.execute(
            f"SELECT Id, Balance, Currency, VaultType, IsLocked, OwnerId FROM fabric.Vaults WHERE Id IN ({marks})",
            tuple(ids),
        )
        return {str(r[0]): tuple(r[1:]) for r in self.cursor.fetchall()}

    def vault_totals(self) -> tuple[int, Any]:
        self.cursor.execute(
            f"SELECT COUNT(*), SUM(Balance) FROM fabric.Vaults{self._hint('HOLDLOCK')}"
        )
        count, total = self.cursor.fetchone()
        return int(count), total

    def copy_vault(self, old: str, new: str) -> int:
        require_autonomy(self.cursor, REQUESTED_ACTION, dialect="mssql")
        self.cursor.execute(
            """SELECT c.name FROM sys.columns c JOIN sys.types ty ON ty.user_type_id = c.user_type_id
                WHERE c.object_id = OBJECT_ID('fabric.Vaults') AND c.is_computed = 0 AND c.is_identity = 0
                  AND ty.name NOT IN ('timestamp', 'rowversion') ORDER BY c.column_id"""
        )
        names = [r[0] for r in self.cursor.fetchall()]
        cols = ", ".join(self._q(n) for n in names)
        select = ", ".join("?" if n == "Id" else self._q(n) for n in names)
        self.cursor.execute(
            f"INSERT INTO fabric.Vaults ({cols}) SELECT {select} FROM fabric.Vaults WHERE Id = ?",
            (new, old),
        )
        return self.cursor.rowcount

    def replace_value(self, column: Column, old: str, new: str) -> int:
        col = self._q(column.column)
        self.cursor.execute(
            f"UPDATE {self._table(column)} SET {col} = ? WHERE {col} = ?", (new, old)
        )
        return self.cursor.rowcount

    def delete_vault(self, old: str) -> int:
        require_autonomy(self.cursor, REQUESTED_ACTION, dialect="mssql")
        self.cursor.execute("DELETE FROM fabric.Vaults WHERE Id = ?", (old,))
        return self.cursor.rowcount

    def commit(self) -> None:
        self.connection.commit()
        if self.locked:
            self.cursor.execute("SET TRANSACTION ISOLATION LEVEL READ COMMITTED")
            self.locked = False

    def rollback(self) -> None:
        self.connection.rollback()


def emit(status: str, correlation_id: str, reason: str, **extra: Any) -> None:
    print(
        json.dumps(
            {
                "eventType": "vault.nostro.id.rename",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "runbookId": RUNBOOK_ID,
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "status": status,
                "reason": reason,
                "movesMoney": False,
                **extra,
            },
            default=str,
        )
    )


def validate_gate(args: argparse.Namespace) -> None:
    """The executor checks PNR, the approval envelope and the execution intent before dispatch;
    the generic script dispatcher forwards only correlation id, confirmation phrase and --execute.
    """
    if not args.correlation_id:
        raise RunbookFailure("correlation id is required")
    if args.confirmation_phrase != EXPECTED_PHRASE:
        raise RunbookFailure("confirmation phrase mismatch")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=RUNBOOK_ID)
    parser.add_argument("--correlation-id")
    parser.add_argument("--confirmation-phrase")
    parser.add_argument("--execute", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    correlation_id = args.correlation_id or "missing"
    try:
        validate_gate(args)
        from _sql_env import connect as sql_connect
        from _sql_env import try_sql_connection_string

        connection_string = try_sql_connection_string("KORENET_SQL_CONNECTION_STRING")
        if not connection_string:
            raise RunbookFailure("KORENET_SQL_CONNECTION_STRING is required")
        connection = sql_connect(connection_string)
        try:
            store = SqlStore(connection)
            result = run(store, execute=args.execute and not args.dry_run)
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()
    except RunbookFailure as exc:
        emit("FAILED", correlation_id, exc.reason, **exc.extra)
        return 1
    except (
        Exception
    ) as exc:  # noqa: BLE001 - database errors still need a structured event
        emit(
            "FAILED",
            correlation_id,
            "database error; transaction rolled back",
            errorType=type(exc).__name__,
        )
        return 1
    committed_failures = {
        "RESIDUAL_OLD_IDS": "rename committed, but old ids were written to unlocked columns "
        "during the run; re-run to repoint them",
        "RESIDUAL_SWEEP_FAILED": "rename committed, but the post-commit residual sweep failed; "
        "re-run (dry run first) to check for old ids",
    }
    if result["status"] in committed_failures:
        emit(
            result["status"],
            correlation_id,
            committed_failures[result["status"]],
            committed=True,
            **{k: v for k, v in result.items() if k != "status"},
        )
        return 1
    emit(
        result["status"],
        correlation_id,
        "ok",
        **{k: v for k, v in result.items() if k != "status"},
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
