#!/usr/bin/env python3
# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""RB-JOURNAL-REPAIR-MASTER-VAULT-001 — repair unpaired journal entries from
the master vault, plus the schema check that unblocks length-excluded vaults.

Post-cutover port (2026-10-06): ledger writes go to the MSSQL authority via
Scripts/korenet_mssql.py. The canonical post-cutover model is used:
  - entries       -> [ledger].[ledger_entries]  (vault_id already nvarchar(64))
  - accounts      -> [ledger].[accounts]        (account_code / purpose<=16)
  - balances      -> [ledger].[account_balances] daily snapshot
  - vault source  -> [fabric].[VaultBalances]
  - shadow source -> [fabric].[ShadowLedgerEntries]

ledger.ledger_accounts was deliberately NOT carried into the consolidated
Azure SQL schema — account rows map onto ledger.accounts instead.

PostgreSQL is retired (epic #7978). Every source row is re-read from the same
Azure SQL authority: the former korenet_crm database is the [crm] schema of
KoreNetProd (db/azure-sql/010_consolidated.sql). Source-hash (sha-match)
lookups only resolve pack rows produced from Azure SQL; PostgreSQL-era pack
rows hashed with row_to_json cannot be reproduced and stay UNREPAIRABLE —
nothing is fabricated.

Three phases in one governed transaction (MSSQL side):

  Phase 1 — SCHEMA CHECK/WIDEN (idempotent): ledger.ledger_entries.vault_id
            must be >= nvarchar(64). In the MSSQL schema it already is; the
            legacy ledger_accounts widen is skipped — the table does not
            exist post-cutover.

  Phase 2 — VAULT GAP FILL: post the missing balanced CREDIT/DEBIT pairs for
            every fabric.VaultBalances row that still lacks a CREDIT entry.

  Phase 3 — UNPAIRED JOURNAL REPAIR: for every MIGRATED_UNPAIRED entry in the
            sealed OMEGAFINAL migration pack, post a balancing leg sourced
            from the per-currency master-vault repair account
            (MASTER-VAULT-REPAIR-<CCY>, contra account backed by
            KV-MASTER-*). Entries with no amount or no currency cannot be
            repaired without fabricating value — they are listed
            fail-closed in the evidence pack as UNREPAIRABLE.

Reads parameters from KORENET_RUNBOOK_PARAMETERS (same contract as the other
python-script runbooks): execute, executionIntentObject.

Kore Collective (Pty) Ltd · 2020/118214/07
"""

import glob
import hashlib
import json
import logging
import os
import sys
from datetime import datetime, timezone
from decimal import Decimal, Inexact, InvalidOperation, Rounded, localcontext
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s  %(levelname)-8s  %(message)s"
)
logger = logging.getLogger(__name__)

RUNBOOK_ID = "RB-JOURNAL-REPAIR-MASTER-VAULT-001"
REQUESTED_ACTION = "REPAIR_UNPAIRED_JOURNAL_ENTRIES_FROM_MASTER_VAULT"
EVIDENCE_DIR = Path(os.environ.get("KORENET_EVIDENCE_DIR", ".tmp/evidence"))
MIGRATION_PACK_GLOB = os.environ.get(
    "OMEGAFINAL_MIGRATION_PACK_GLOB",
    os.path.join(
        os.environ.get("KORENET_EVIDENCE_DIR", "/var/lib/runbook-executor/evidence"),
        "omegafinal-migration-*.json",
    ),
)
VAULT_ID_TARGET_WIDTH = 64

GAP_SQL = r"""
SELECT b.[VaultId], b.[Currency], b.[AvailableBalance]
  FROM [fabric].[VaultBalances] b
 WHERE b.[AvailableBalance] <> 0
   AND NOT EXISTS (SELECT 1 FROM [ledger].[ledger_entries] le
                    WHERE le.[vault_id] = b.[VaultId] AND le.[entry_type] = 'CREDIT')
 ORDER BY b.[VaultId]
"""

INSERT_ACCOUNT_SQL = r"""
INSERT INTO [ledger].[accounts] (
    [account_code], [account_name], [purpose], [currency],
    [kore_id], [beneficial_owner], [is_active], [opened_at]
) SELECT ?, ?, ?, ?, NULL, ?, 1, SYSUTCDATETIME()
 WHERE NOT EXISTS (SELECT 1 FROM [ledger].[accounts] a
                    WHERE a.[account_code] = ?)
"""

INSERT_BALANCE_SQL = r"""
INSERT INTO [ledger].[account_balances] (
    [id], [account_id], [balance_date], [opening_balance_cents],
    [closing_balance_cents], [total_credits_cents], [total_debits_cents],
    [transaction_count], [created_at]
) SELECT NEWID(), ?, CAST(SYSUTCDATETIME() AS date), 0, ?, ?, 0, 1, SYSUTCDATETIME()
 WHERE NOT EXISTS (SELECT 1 FROM [ledger].[account_balances] ab
                    WHERE ab.[account_id] = ?
                      AND ab.[balance_date] = CAST(SYSUTCDATETIME() AS date))
"""

INSERT_ENTRY_SQL = r"""
INSERT INTO [ledger].[ledger_entries] (
    [id], [entry_id], [account_id], [entry_type], [amount_cents], [currency],
    [balance_after_cents], [description], [reference_id], [transaction_id],
    [vault_id], [kore_id], [metadata], [created_at]
) SELECT NEWID(), ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?, SYSUTCDATETIME()
 WHERE NOT EXISTS (SELECT 1 FROM [ledger].[ledger_entries] le
                    WHERE le.[entry_id] = ?)
"""

WIDTH_SQL = r"""
SELECT CHARACTER_MAXIMUM_LENGTH
  FROM INFORMATION_SCHEMA.COLUMNS
 WHERE TABLE_SCHEMA=? AND TABLE_NAME=? AND COLUMN_NAME=?
"""

TABLE_EXISTS_SQL = r"""
SELECT COUNT(*) FROM INFORMATION_SCHEMA.TABLES
 WHERE TABLE_SCHEMA=? AND TABLE_NAME=? AND TABLE_TYPE='BASE TABLE'
"""

# purpose labels <= 16 chars (ledger.accounts.purpose is nvarchar(16)).
PURPOSE_MAP = {
    "VAULT": "VAULT",
    "SEED_PROVENANCE": "SEED_PROVENANCE",
    "MIGRATED_SOURCE": "MIGRATED_SRC",
    "MASTER_VAULT_REPAIR": "MASTER_REPAIR",
}


def purpose(account_type: str) -> str:
    mapped = PURPOSE_MAP.get(account_type, account_type)
    if len(mapped) > 16:
        raise ValueError(
            f"purpose '{mapped}' exceeds ledger.accounts.purpose nvarchar(16)"
        )
    return mapped


def to_decimal(value) -> Decimal:
    """Exact Decimal from a DB/pack amount — never via IEEE float arithmetic.

    Decimal inputs (pyodbc decimal/numeric columns) are used as-is; ints and
    strings convert exactly; a float (JSON pack value) converts through its
    shortest round-trip repr. Booleans, non-numeric and non-finite values
    raise ValueError (fail closed)."""
    if isinstance(value, bool):
        raise ValueError(f"amount {value!r} is a boolean, not a monetary value")
    try:
        d = value if isinstance(value, Decimal) else Decimal(str(value).strip())
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"amount {value!r} is not a decimal number") from exc
    if not d.is_finite():
        raise ValueError(f"amount {value!r} is not finite")
    return d


def to_cents(value) -> int:
    """Exact integer cents for a 2-decimal-place amount.

    Journal repair must never round: an amount carrying non-zero digits
    beyond 2 decimal places raises ValueError instead of being rounded.
    Trailing zeros from a DB column scale (e.g. decimal(18,4) '12.3400')
    are not extra precision and are accepted. For every 2-dp value the
    result equals the legacy ``int(round(float(amount) * 100))`` within
    float's exact-integer range (tests/test_rb_journal_repair_exact_cents.py)."""
    d = to_decimal(value)
    with localcontext() as ctx:
        ctx.prec = max(28, len(d.as_tuple().digits) + 4)
        ctx.traps[Inexact] = True
        ctx.traps[Rounded] = True
        scaled = d.scaleb(2)
        if scaled != scaled.to_integral_value():
            raise ValueError(
                f"amount {value!r} has more than 2 decimal places — "
                "journal repair does not round (fail closed)"
            )
        return int(scaled)


def cents_to_amount(value) -> Decimal:
    """Exact major-unit amount from an integer-cents column (no float /100)."""
    d = to_decimal(value)
    if d != d.to_integral_value():
        raise ValueError(f"cents value {value!r} is not an integer number of cents")
    with localcontext() as ctx:
        ctx.prec = max(28, len(d.as_tuple().digits) + 4)
        ctx.traps[Inexact] = True
        ctx.traps[Rounded] = True
        return d.scaleb(-2)


def canonical(obj) -> bytes:
    """Same serialization as the migration transform — needed to match
    sourceRowSha256 for pack rows whose journalId never resolved."""
    return json.dumps(obj, sort_keys=True, default=str, allow_nan=False).encode("utf-8")


# sourceTable (as written into the migration pack) -> how to re-read the row.
# Every source is read from the Azure SQL authority (KoreNetProd). The former
# korenet_crm database is the [crm] schema of KoreNetProd
# (db/azure-sql/010_consolidated.sql, crm.crm_* tables).
#
# Two label generations exist:
#   * PostgreSQL-era packs ('"public"."X"', 'korenet_crm.public."X"'): rows were
#     hashed from row_to_json output, which Azure SQL cannot reproduce, so only
#     the journalId lookup applies ("sha_lookup": False).
#   * Azure SQL packs ('"fabric"."X"', '"crm"."X"') written by the ported
#     RB-KORENET-OMEGAFINAL-MIGRATION-001: rows are hashed from the same
#     column->value mapping this runbook rebuilds, so sha-match applies.
_SHADOW_SPEC = {
    "conn": "fabric",
    "table": "[fabric].[ShadowLedgerEntries]",
    "id_cols": ["EntryId"],
    "amount_cols": ["Amount"],
    "ccy_col": "Currency",
    "amount_is_cents": False,
}

_CRM_SOURCES = {
    "crm_payments": ("amount",),
    "crm_revenue_records": ("amount",),
    "crm_overdrafts": ("utilized_amount",),
    "crm_card_fund_settlements": ("amount",),
    "crm_card_loads": ("amount_usd",),
    "crm_card_loads_archive_20260919": ("amount_usd",),
}


def _crm_spec(table: str, amount_cols, sha_lookup: bool) -> dict:
    return {
        "conn": "fabric",
        "table": f"[crm].[{table}]",
        "id_cols": ["id"],
        "amount_cols": list(amount_cols),
        "ccy_col": "currency",
        "amount_is_cents": False,
        "sha_lookup": sha_lookup,
    }


SOURCE_TABLES = {
    '"public"."ShadowLedgerEntries"': {**_SHADOW_SPEC, "sha_lookup": False},
    '"fabric"."ShadowLedgerEntries"': {**_SHADOW_SPEC, "sha_lookup": True},
    '"ledger"."ledger_accounts"': {
        "conn": "fabric",
        "table": "[ledger].[accounts]",
        "id_cols": ["account_code"],
        "amount_cols": [],  # balance lives in account_balances — resolved separately
        "balance_table": "[ledger].[account_balances]",
        "balance_fk": "account_id",
        "balance_cols": ["closing_balance_cents", "total_credits_cents"],
        "ccy_col": "currency",
        "amount_is_cents": True,
        "sha_lookup": False,
    },
}
for _name, _amount_cols in _CRM_SOURCES.items():
    SOURCE_TABLES[f'korenet_crm.public."{_name}"'] = _crm_spec(
        _name, _amount_cols, sha_lookup=False
    )
    SOURCE_TABLES[f'"crm"."{_name}"'] = _crm_spec(_name, _amount_cols, sha_lookup=True)

_LEGACY_SHA_REASON = (
    "source row not found: the pack row carries no journalId and its "
    "sourceRowSha256 was computed from PostgreSQL row_to_json output, which the "
    "Azure SQL authority cannot reproduce (PostgreSQL is retired)"
)


def _row_dict(cur, row) -> dict:
    """Column -> value mapping of one fetched row (same shape the ported
    omegafinal migration hashes)."""
    return dict(zip([c[0] for c in cur.description], row))


def _fetch_row_dict(cur, spec, jid):
    """Id-column lookup; returns a plain dict of the row or None."""
    for idc in spec["id_cols"]:
        savepoint(cur, "rb_repair_lookup")
        try:
            cur.execute(
                f"SELECT * FROM {spec['table']} t "
                f"WHERE CAST(t.[{idc}] AS nvarchar(64)) = ?",
                (str(jid),),
            )
            row = cur.fetchone()
            if row:
                return _row_dict(cur, row)
        except Exception:
            rollback_savepoint(cur, "rb_repair_lookup")
    return None


def savepoint(cur, name):
    cur.execute(f"SAVE TRANSACTION {name}")


def rollback_savepoint(cur, name):
    cur.execute(f"ROLLBACK TRANSACTION {name}")


def _row_amount(found, spec):
    """Extract (amount, currency) from a source row dict."""
    amount = None
    for ac in spec["amount_cols"]:
        if found.get(ac) is not None:
            if spec["amount_is_cents"]:
                amount = cents_to_amount(found[ac])
            else:
                amount = to_decimal(found[ac])
            break
    return amount, found.get(spec["ccy_col"])


def _resolve_from_balances(cur, spec, found):
    """ledger.accounts rows carry no balance — use the latest
    account_balances snapshot for the account_code."""
    acct = found.get("account_code")
    if acct is None:
        return None
    cur.execute(
        f"SELECT TOP 1 [{spec['balance_cols'][0]}] FROM {spec['balance_table']} "
        f"WHERE [{spec['balance_fk']}] = ? ORDER BY [balance_date] DESC, [created_at] DESC",
        (str(acct),),
    )
    row = cur.fetchone()
    if not row or row[0] is None:
        return None
    return cents_to_amount(row[0])


def resolve_unrepairable(entries, conns):
    """Re-read live source rows for entries missing amount/currency.
    Returns (resolved_map: sha -> (amount, ccy, resolved_id), still_missing).

    sha-index scanning hashes each Azure SQL row exactly as the ported
    omegafinal migration does; it only runs for Azure SQL pack labels
    ("sha_lookup": True). PostgreSQL-era rows without a journalId stay
    unresolved — their row_to_json hashes cannot be reproduced."""
    resolved = {}
    still_missing = []
    by_table = {}
    for e in entries:
        by_table.setdefault(e.get("sourceTable"), []).append(e)
    for src_table, rows in by_table.items():
        spec = SOURCE_TABLES.get(src_table)
        if not spec:
            still_missing.extend(rows)
            continue
        conn = conns.get(spec["conn"])
        if conn is None:
            still_missing.extend(rows)
            continue
        cur = conn.cursor()
        sha_index = None  # built lazily, once per table
        for e in rows:
            jid = e.get("journalId")
            sha = e.get("sourceRowSha256")
            found = _fetch_row_dict(cur, spec, jid) if jid else None
            if spec.get("balance_table") and found is not None:
                amount = _resolve_from_balances(cur, spec, found)
                ccy = found.get(spec["ccy_col"])
                rid = jid or str(found.get("account_code") or "")
                if amount is None or ccy in (None, ""):
                    e["reason"] = "live source row carries no amount/currency"
                    still_missing.append(e)
                    continue
                resolved[sha] = (amount, str(ccy), rid)
                continue
            # journalId null → match by the migration's own row hash
            if found is None and not jid:
                if not spec.get("sha_lookup"):
                    e["reason"] = _LEGACY_SHA_REASON
                    still_missing.append(e)
                    continue
                if sha_index is None:
                    sha_index = {}
                    savepoint(cur, "rb_repair_scan")
                    try:
                        cur.execute(f"SELECT * FROM {spec['table']} t")
                        for row in cur.fetchall():
                            d = _row_dict(cur, row)
                            sha_index[hashlib.sha256(canonical(d)).hexdigest()] = d
                    except Exception as exc:
                        rollback_savepoint(cur, "rb_repair_scan")
                        logger.warning("sha index scan failed: %s", exc)
                        sha_index = {}
                found = sha_index.get(sha)
            if found is None:
                e["reason"] = (
                    "source row not found (changed or deleted since migration)"
                )
                still_missing.append(e)
                continue
            amount, ccy = _row_amount(found, spec)
            rid = jid or next(
                (str(found[c]) for c in spec["id_cols"] if found.get(c) is not None),
                None,
            )
            if amount is None or ccy in (None, ""):
                e["reason"] = "live source row carries no amount/currency"
                still_missing.append(e)
                continue
            resolved[sha] = (amount, str(ccy), rid)
    return resolved, still_missing


def _register_sql_converters(conn) -> None:
    """Decode datetimeoffset exactly as Scripts/_sql_env.connect() does, so a
    re-read row hashes identically to the row the ported omegafinal migration
    hashed (pyodbc cannot natively bind ODBC type -155)."""
    from _sql_env import _SQL_SS_TIMESTAMPOFFSET, _decode_timestamptz

    try:
        conn.add_output_converter(_SQL_SS_TIMESTAMPOFFSET, _decode_timestamptz)
    except Exception:  # pragma: no cover - driver without converter support
        pass


def fail(msg: str) -> None:
    print(json.dumps({"status": "FAILED", "runbookId": RUNBOOK_ID, "error": msg}))
    sys.exit(1)


def repair_account(ccy: str) -> str:
    return f"MASTER-VAULT-REPAIR-{ccy}"


def insert_account(
    cur,
    acct: str,
    account_type: str,
    name: str,
    ccy: str,
    balance_cents: int,
    vault_id,
    meta: str,
) -> None:
    cur.execute(
        INSERT_ACCOUNT_SQL,
        (
            acct,
            name,
            purpose(account_type),
            ccy,
            f"vault:{vault_id}" if vault_id else None,
            acct,
        ),
    )
    if balance_cents and (cur.rowcount or 0) > 0:
        credits = balance_cents if balance_cents > 0 else 0
        cur.execute(INSERT_BALANCE_SQL, (acct, balance_cents, credits, acct))


def main() -> int:
    if os.environ.get("RUNBOOK_DISABLE_JOURNAL_REPAIR_MASTER_VAULT") == "true":
        fail("runbook disabled by RUNBOOK_DISABLE_JOURNAL_REPAIR_MASTER_VAULT")

    parameters = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    intent = parameters.get("executionIntentObject") or {}
    expected = {
        "runbookId": RUNBOOK_ID,
        "requestedAction": REQUESTED_ACTION,
        "verificationOnly": False,
    }
    if any(intent.get(k) != v for k, v in expected.items()):
        fail("executionIntentObject mismatch")

    execute = parameters.get("execute") is True
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")

    import korenet_mssql

    packs = sorted(glob.glob(MIGRATION_PACK_GLOB), key=os.path.getmtime)
    if not packs:
        fail(f"no omegafinal migration pack found at {MIGRATION_PACK_GLOB}")
    pack_path = packs[-1]
    pack = json.loads(open(pack_path, encoding="utf-8").read())
    journal = [
        e
        for e in pack.get("structures", {}).get("double_entry_journal", [])
        if e.get("status") == "MIGRATED_UNPAIRED"
    ]
    logger.info(
        "migration pack %s — %d unpaired journal entries", pack_path, len(journal)
    )

    # Single Azure SQL authority: ledger writes and every source re-read
    # ([fabric], [crm], [ledger]) share one transaction. korenet_mssql is the
    # token-only, fail-closed helper; it never honours a PostgreSQL DSN.
    conn = korenet_mssql.connect()
    conn.autocommit = False
    _register_sql_converters(conn)
    conns = {"fabric": conn}
    cur = conn.cursor()
    try:
        # ── Phase 1: schema check/widen ───────────────────────────────────
        widened = []
        schema_notes = []
        cur.execute(TABLE_EXISTS_SQL, ("ledger", "ledger_accounts"))
        if cur.fetchone()[0]:
            targets = [
                ("ledger", "ledger_accounts", "vault_id"),
                ("ledger", "ledger_entries", "vault_id"),
            ]
        else:
            schema_notes.append(
                "ledger.ledger_accounts absent post-cutover — accounts map to "
                "ledger.accounts; widen check applies to ledger_entries only"
            )
            targets = [("ledger", "ledger_entries", "vault_id")]
        for schema, table, col in targets:
            cur.execute(WIDTH_SQL, (schema, table, col))
            row = cur.fetchone()
            current = row[0] if row else None
            if current is None:
                fail(f"{schema}.{table}.{col} not found — ledger schema absent")
            if current < VAULT_ID_TARGET_WIDTH:
                if execute:
                    cur.execute(
                        f"ALTER TABLE [{schema}].[{table}] ALTER COLUMN "
                        f"[{col}] nvarchar({VAULT_ID_TARGET_WIDTH}) NULL"
                    )
                widened.append(
                    {
                        "table": f"{schema}.{table}",
                        "col": col,
                        "from": current,
                        "to": VAULT_ID_TARGET_WIDTH,
                    }
                )
        logger.info("phase1 widen: %s", widened or "already >=64")

        # ── Phase 2: vault gap fill (all vaults, no length cap) ───────────
        cur.execute(GAP_SQL)
        gaps = cur.fetchall()
        logger.info("phase2 vault gaps: %d", len(gaps))
        vault_pairs_posted = 0
        if execute:
            for vault_id, ccy, balance in gaps:
                cents = to_cents(balance)
                acct = f"VAULT-{vault_id}"
                src = f"SEED-PROVENANCE-{ccy}"
                meta = json.dumps(
                    {
                        "repair": True,
                        "runbook": RUNBOOK_ID,
                        "correlationId": correlation_id,
                    }
                )
                insert_account(
                    cur, acct, "VAULT", f"Vault {vault_id}", ccy, cents, vault_id, meta
                )
                insert_account(
                    cur,
                    src,
                    "SEED_PROVENANCE",
                    f"Seed provenance {ccy}",
                    ccy,
                    -cents,
                    None,
                    meta,
                )
                ref = f"SEED-{vault_id}-{ccy}"
                cur.execute(
                    INSERT_ENTRY_SQL,
                    (
                        f"{ref}-CR",
                        acct,
                        "CREDIT",
                        cents,
                        ccy,
                        cents,
                        f"Seed credit {vault_id}",
                        ref,
                        ref,
                        vault_id,
                        meta,
                        f"{ref}-CR",
                    ),
                )
                cur.execute(
                    INSERT_ENTRY_SQL,
                    (
                        f"{ref}-DR",
                        src,
                        "DEBIT",
                        cents,
                        ccy,
                        -cents,
                        f"Seed debit provenance {ccy}",
                        ref,
                        ref,
                        None,
                        meta,
                        f"{ref}-DR",
                    ),
                )
                vault_pairs_posted += 1

        # ── Phase 3: unpaired journal repair from master vault ────────────
        repaired = 0
        unrepairable = []
        if execute:
            # per-currency repair contra accounts (balance 0 — provenance legs
            # carry the amounts on their own entries, same pattern as phase 2)
            for ccy in sorted(
                {str(e.get("currency")) for e in journal if e.get("currency")}
            ):
                acct = repair_account(ccy)
                meta = json.dumps(
                    {
                        "repair": True,
                        "contra": True,
                        "backedBy": f"KV-MASTER-{ccy}-500B",
                        "runbook": RUNBOOK_ID,
                        "correlationId": correlation_id,
                    }
                )
                insert_account(
                    cur,
                    acct,
                    "MASTER_VAULT_REPAIR",
                    f"Master vault repair contra {ccy}",
                    ccy,
                    0,
                    None,
                    meta,
                )

        for e in journal:
            amount = e.get("amount")
            ccy = e.get("currency")
            jid = e.get("journalId") or e.get("sourceRowSha256", "")[:24]
            if amount in (None, "") or not ccy or str(ccy) == "None":
                unrepairable.append(
                    {
                        "journalId": e.get("journalId"),
                        "sourceTable": e.get("sourceTable"),
                        "sourceRowSha256": e.get("sourceRowSha256"),
                        "reason": "missing amount and/or currency — cannot repair without fabricating value",
                    }
                )
                continue
            cents = to_cents(amount)
            if cents == 0:
                unrepairable.append(
                    {
                        "journalId": e.get("journalId"),
                        "sourceTable": e.get("sourceTable"),
                        "sourceRowSha256": e.get("sourceRowSha256"),
                        "reason": "zero amount — no leg to balance",
                    }
                )
                continue
            if not execute:
                repaired += 1
                continue
            ref = f"REPAIR-{jid}-{ccy}"
            src_acct = f"MIGRATED-{jid}"
            ccy = str(ccy)
            meta = json.dumps(
                {
                    "repair": True,
                    "runbook": RUNBOOK_ID,
                    "correlationId": correlation_id,
                    "sourceTable": e.get("sourceTable"),
                    "sourceRowSha256": e.get("sourceRowSha256"),
                    "journalId": e.get("journalId"),
                }
            )
            # migrated source account + master-vault repair leg, balanced pair
            insert_account(
                cur,
                src_acct,
                "MIGRATED_SOURCE",
                f"Migrated source {jid}",
                ccy,
                0,
                None,
                meta,
            )
            cur.execute(
                INSERT_ENTRY_SQL,
                (
                    f"{ref}-CR",
                    src_acct,
                    "CREDIT",
                    cents,
                    ccy,
                    cents,
                    f"Repair credit for unpaired journal {jid}",
                    ref,
                    ref,
                    None,
                    meta,
                    f"{ref}-CR",
                ),
            )
            cur.execute(
                INSERT_ENTRY_SQL,
                (
                    f"{ref}-DR",
                    repair_account(ccy),
                    "DEBIT",
                    cents,
                    ccy,
                    -cents,
                    f"Master-vault repair debit for journal {jid}",
                    ref,
                    ref,
                    None,
                    meta,
                    f"{ref}-DR",
                ),
            )
            repaired += 1

        # ── Phase 3b: resolve "unrepairable" rows from live source rows ───
        # The migration transform only read `amount`/`debit`/`credit` field
        # names — the source rows carry the value under their own columns
        # (balance snapshots, Amount, utilized_amount, amount_usd, ...).
        # Re-read the row and take the real amount; master vault still posts
        # the offsetting leg. Nothing is fabricated: no source amount →
        # stays unrepairable.
        resolved_via_source = 0
        resolved_zero = []
        if unrepairable:
            resolved_map, still_missing = resolve_unrepairable(unrepairable, conns)
            logger.info(
                "phase3b: %d resolved from source rows, %d truly missing",
                len(resolved_map),
                len(still_missing),
            )
            unrepairable_by_sha = {e.get("sourceRowSha256"): e for e in unrepairable}
            for sha, (amount, ccy, rid) in resolved_map.items():
                e = unrepairable_by_sha[sha]
                jid = e.get("journalId") or (rid or sha[:24])
                cents = to_cents(amount)
                if cents == 0:
                    # source row genuinely carries zero value — nothing to
                    # balance, so no leg is posted, but the entry is resolved
                    resolved_zero.append(
                        {
                            "journalId": e.get("journalId"),
                            "sourceTable": e.get("sourceTable"),
                            "sourceRowSha256": sha,
                            "resolvedId": rid,
                            "resolvedAmount": 0,
                            "resolvedCurrency": ccy,
                        }
                    )
                    continue
                if execute:
                    ref = f"REPAIR-{sha[:24]}-{ccy}"
                    src_acct = f"MIGRATED-{sha[:24]}"
                    meta = json.dumps(
                        {
                            "repair": True,
                            "runbook": RUNBOOK_ID,
                            "correlationId": correlation_id,
                            "sourceTable": e.get("sourceTable"),
                            "sourceRowSha256": sha,
                            "journalId": e.get("journalId"),
                            "resolvedFromSource": True,
                            # exact decimal string (was a JSON float)
                            "resolvedAmount": str(amount),
                            "resolvedCurrency": ccy,
                        }
                    )
                    insert_account(
                        cur,
                        repair_account(ccy),
                        "MASTER_VAULT_REPAIR",
                        f"Master vault repair contra {ccy}",
                        ccy,
                        0,
                        None,
                        meta,
                    )
                    insert_account(
                        cur,
                        src_acct,
                        "MIGRATED_SOURCE",
                        f"Migrated source {jid}",
                        ccy,
                        0,
                        None,
                        meta,
                    )
                    cur.execute(
                        INSERT_ENTRY_SQL,
                        (
                            f"{ref}-CR",
                            src_acct,
                            "CREDIT",
                            cents,
                            ccy,
                            cents,
                            f"Repair credit for unpaired journal {jid} (source-resolved)",
                            ref,
                            ref,
                            None,
                            meta,
                            f"{ref}-CR",
                        ),
                    )
                    cur.execute(
                        INSERT_ENTRY_SQL,
                        (
                            f"{ref}-DR",
                            repair_account(ccy),
                            "DEBIT",
                            cents,
                            ccy,
                            -cents,
                            f"Master-vault repair debit for journal {jid}",
                            ref,
                            ref,
                            None,
                            meta,
                            f"{ref}-DR",
                        ),
                    )
                resolved_via_source += 1
            unrepairable = [
                e for e in unrepairable if e.get("sourceRowSha256") not in resolved_map
            ]

        if execute:
            conn.commit()
        else:
            conn.rollback()
    except Exception as exc:
        conn.rollback()
        conn.close()
        fail(f"repair failed, rolled back: {exc}")
    conn.close()

    result = {
        "status": "NOT_EVIDENCED" if execute else "DRY_RUN",
        "runbookId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "dataAuthority": "mssql-azure-sql",
        "migrationPack": os.path.basename(pack_path),
        "schemaWidened": widened,
        "schemaNotes": schema_notes,
        "vaultGapPairsPosted": vault_pairs_posted if execute else 0,
        "vaultGapsDetected": len(gaps),
        "unpairedEntries": len(journal),
        "repairedFromMasterVault": repaired,
        "repairedViaSourceRowResolve": resolved_via_source,
        "resolvedZeroAmount": len(resolved_zero),
        "resolvedZeroRows": resolved_zero[:200],
        "unrepairable": len(unrepairable),
        "unrepairableRows": unrepairable[:500],
        "emittedAt": datetime.now(timezone.utc).isoformat(),
    }
    out = json.dumps(result, indent=2)
    print(out)
    if execute:
        EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
        digest = hashlib.sha256(out.encode()).hexdigest()
        (EVIDENCE_DIR / f"journal-repair-{digest[:16]}.json").write_text(
            out, encoding="utf-8"
        )
        print(f"[evidence] journal-repair-{digest[:16]}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
