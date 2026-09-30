#!/usr/bin/env python3
"""RB-JOURNAL-REPAIR-MASTER-VAULT-001 — repair unpaired journal entries from
the master vault, plus the schema fix that unblocks the 20 length-excluded
vaults.

Three phases in one governed transaction:

  Phase 1 — SCHEMA WIDEN (idempotent): ledger.ledger_accounts.vault_id and
            ledger.ledger_entries.vault_id varchar(34) -> varchar(64). The
            34-char cap is why 20 vaults were excluded from the journal
            backfill; widening the column is the fix the owner asked for
            ("get the schemas correct, not change after the fact").

  Phase 2 — VAULT GAP FILL: post the missing balanced CREDIT/DEBIT pairs for
            every VaultBalances row that still lacks a CREDIT entry — same
            provenance pattern as RB-VAULT-SEED-JOURNAL-BACKFILL-001 but with
            no length cap (schema is wide enough now).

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
from pathlib import Path

import psycopg2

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

WIDEN_SQL = [
    ("ledger", "ledger_accounts", "vault_id"),
    ("ledger", "ledger_entries", "vault_id"),
]

GAP_SQL = r"""
SELECT b."VaultId", b."Currency", b."AvailableBalance"
  FROM public."VaultBalances" b
 WHERE b."AvailableBalance" <> 0
   AND NOT EXISTS (SELECT 1 FROM ledger.ledger_entries le
                    WHERE le.vault_id = b."VaultId" AND le.entry_type = 'CREDIT')
 ORDER BY b."VaultId"
"""

INSERT_ACCOUNT_SQL = r"""
INSERT INTO ledger.ledger_accounts (
    id, account_id, account_type, account_name, currency,
    balance_cents, available_balance_cents, pending_balance_cents,
    status, owner_id, vault_id, kore_id, metadata, created_at, updated_at
) SELECT gen_random_uuid(), %s, %s, %s, %s, %s, %s, 0,
         'ACTIVE', NULL, %s, NULL, %s::jsonb, NOW(), NOW()
 WHERE NOT EXISTS (SELECT 1 FROM ledger.ledger_accounts a
                    WHERE a.account_id = %s)
"""

INSERT_ENTRY_SQL = r"""
INSERT INTO ledger.ledger_entries (
    id, entry_id, account_id, entry_type, amount_cents, currency,
    balance_after_cents, description, reference_id, transaction_id,
    vault_id, kore_id, metadata, created_at
) SELECT gen_random_uuid(), %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NULL, %s::jsonb, NOW()
 WHERE NOT EXISTS (SELECT 1 FROM ledger.ledger_entries le
                    WHERE le.entry_id = %s)
"""

WIDTH_SQL = r"""
SELECT character_maximum_length
  FROM information_schema.columns
 WHERE table_schema=%s AND table_name=%s AND column_name=%s
"""


def canonical(obj) -> bytes:
    """Same serialization as the migration transform — needed to match
    sourceRowSha256 for pack rows whose journalId never resolved."""
    return json.dumps(obj, sort_keys=True, default=str, allow_nan=False).encode("utf-8")


# sourceTable (as written into the migration pack) -> how to re-read the row.
# amount_expr is a column list tried in order; cents columns are /100.
SOURCE_TABLES = {
    '"public"."ShadowLedgerEntries"': {
        "conn": "fabric",
        "table": 'public."ShadowLedgerEntries"',
        "id_cols": ["EntryId"],
        "amount_cols": ["Amount"],
        "ccy_col": "Currency",
        "amount_is_cents": False,
    },
    '"ledger"."ledger_accounts"': {
        "conn": "fabric",
        "table": "ledger.ledger_accounts",
        "id_cols": ["id", "account_id"],
        "amount_cols": ["available_balance_cents", "balance_cents"],
        "ccy_col": "currency",
        "amount_is_cents": True,
    },
    'korenet_crm.public."crm_payments"': {
        "conn": "crm",
        "table": 'public."crm_payments"',
        "id_cols": ["id"],
        "amount_cols": ["amount"],
        "ccy_col": "currency",
        "amount_is_cents": False,
    },
    'korenet_crm.public."crm_revenue_records"': {
        "conn": "crm",
        "table": 'public."crm_revenue_records"',
        "id_cols": ["id"],
        "amount_cols": ["amount"],
        "ccy_col": "currency",
        "amount_is_cents": False,
    },
    'korenet_crm.public."crm_overdrafts"': {
        "conn": "crm",
        "table": 'public."crm_overdrafts"',
        "id_cols": ["id"],
        "amount_cols": ["utilized_amount"],
        "ccy_col": "currency",
        "amount_is_cents": False,
    },
    'korenet_crm.public."crm_card_fund_settlements"': {
        "conn": "crm",
        "table": 'public."crm_card_fund_settlements"',
        "id_cols": ["id"],
        "amount_cols": ["amount"],
        "ccy_col": "currency",
        "amount_is_cents": False,
    },
    'korenet_crm.public."crm_card_loads"': {
        "conn": "crm",
        "table": 'public."crm_card_loads"',
        "id_cols": ["id"],
        "amount_cols": ["amount_usd"],
        "ccy_col": "currency",
        "amount_is_cents": False,
    },
    'korenet_crm.public."crm_card_loads_archive_20260919"': {
        "conn": "crm",
        "table": 'public."crm_card_loads_archive_20260919"',
        "id_cols": ["id"],
        "amount_cols": ["amount_usd"],
        "ccy_col": "currency",
        "amount_is_cents": False,
    },
}


def resolve_unrepairable(entries, conns):
    """Re-read live source rows for entries missing amount/currency.
    Returns (resolved_map: sha -> (amount, ccy, resolved_id), still_missing).

    Rows are fetched via SELECT row_to_json(t) so the hashed dict is
    byte-identical to what the migration transform hashed — psycopg2
    decodes it to a dict with the same keys/value rendering."""
    resolved = {}
    still_missing = []
    # group by source table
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
            found = None
            if jid:
                for idc in spec["id_cols"]:
                    try:
                        cur.execute("SAVEPOINT rb_repair_lookup")
                        cur.execute(
                            f'SELECT row_to_json(t) FROM {spec["table"]} t '
                            f'WHERE CAST(t."{idc}" AS text)=%s',
                            (str(jid),),
                        )
                        row = cur.fetchone()
                        cur.execute("RELEASE SAVEPOINT rb_repair_lookup")
                        if row:
                            found = row[0]
                            if isinstance(found, str):
                                found = json.loads(found)
                            break
                    except Exception:
                        cur.execute("ROLLBACK TO SAVEPOINT rb_repair_lookup")
                        cur.execute("RELEASE SAVEPOINT rb_repair_lookup")
            # journalId null → match by the migration's own row hash
            if found is None and not jid:
                if sha_index is None:
                    sha_index = {}
                    try:
                        cur.execute("SAVEPOINT rb_repair_scan")
                        cur.execute(f'SELECT row_to_json(t) FROM {spec["table"]} t')
                        for (d,) in cur.fetchall():
                            if isinstance(d, str):
                                d = json.loads(d)
                            sha_index[hashlib.sha256(canonical(d)).hexdigest()] = d
                        cur.execute("RELEASE SAVEPOINT rb_repair_scan")
                    except Exception:
                        cur.execute("ROLLBACK TO SAVEPOINT rb_repair_scan")
                        cur.execute("RELEASE SAVEPOINT rb_repair_scan")
                        sha_index = {}
                found = sha_index.get(sha)
            if found is None:
                e["reason"] = (
                    "source row not found (changed or deleted since migration)"
                )
                still_missing.append(e)
                continue
            amount = None
            for ac in spec["amount_cols"]:
                if found.get(ac) is not None:
                    amount = float(found[ac])
                    if spec["amount_is_cents"]:
                        amount = amount / 100.0
                    break
            ccy = found.get(spec["ccy_col"])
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


def fail(msg: str) -> None:
    print(json.dumps({"status": "FAILED", "runbookId": RUNBOOK_ID, "error": msg}))
    sys.exit(1)


def repair_account(ccy: str) -> str:
    return f"MASTER-VAULT-REPAIR-{ccy}"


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
    dsn = os.environ.get("KORENET_PG_CONNECTION_STRING", "").strip()
    if not dsn:
        fail("KORENET_PG_CONNECTION_STRING is not configured")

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

    conn = psycopg2.connect(dsn)
    conn.autocommit = False
    crm_conn = None
    crm_dsn = os.environ.get("KORENET_CRM_PG_CONNECTION_STRING", "").strip()
    if crm_dsn:
        crm_conn = psycopg2.connect(crm_dsn)
        crm_conn.autocommit = False
    conns = {"fabric": conn, "crm": crm_conn}
    cur = conn.cursor()
    try:
        # ── Phase 1: schema widen ─────────────────────────────────────────
        widened = []
        for schema, table, col in WIDEN_SQL:
            cur.execute(WIDTH_SQL, (schema, table, col))
            row = cur.fetchone()
            current = row[0] if row else None
            if current is None:
                fail(f"{schema}.{table}.{col} not found — ledger schema absent")
            if current < VAULT_ID_TARGET_WIDTH:
                if execute:
                    cur.execute(
                        f"ALTER TABLE {schema}.{table} ALTER COLUMN {col} "
                        f"TYPE varchar({VAULT_ID_TARGET_WIDTH})"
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
                cents = int(round(float(balance) * 100))
                acct = f"VAULT-{vault_id}"
                src = f"SEED-PROVENANCE-{ccy}"
                meta = json.dumps(
                    {
                        "repair": True,
                        "runbook": RUNBOOK_ID,
                        "correlationId": correlation_id,
                    }
                )
                cur.execute(
                    INSERT_ACCOUNT_SQL,
                    (
                        acct,
                        "VAULT",
                        f"Vault {vault_id}",
                        ccy,
                        cents,
                        cents,
                        vault_id,
                        meta,
                        acct,
                    ),
                )
                cur.execute(
                    INSERT_ACCOUNT_SQL,
                    (
                        src,
                        "SEED_PROVENANCE",
                        f"Seed provenance {ccy}",
                        ccy,
                        -cents,
                        -cents,
                        None,
                        meta,
                        src,
                    ),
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
                cur.execute(
                    INSERT_ACCOUNT_SQL,
                    (
                        acct,
                        "MASTER_VAULT_REPAIR",
                        f"Master vault repair contra {ccy}",
                        ccy,
                        0,
                        0,
                        None,
                        meta,
                        acct,
                    ),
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
            cents = int(round(float(amount) * 100))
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
            cur.execute(
                INSERT_ACCOUNT_SQL,
                (
                    src_acct,
                    "MIGRATED_SOURCE",
                    f"Migrated source {jid}",
                    ccy,
                    0,
                    0,
                    None,
                    meta,
                    src_acct,
                ),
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
        # (balance_cents, Amount, utilized_amount, amount_usd, ...). Re-read
        # the row and take the real amount; master vault still posts the
        # offsetting leg. Nothing is fabricated: no source amount → stays
        # unrepairable.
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
                cents = int(round(amount * 100))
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
                            "resolvedAmount": amount,
                            "resolvedCurrency": ccy,
                        }
                    )
                    cur.execute(
                        INSERT_ACCOUNT_SQL,
                        (
                            repair_account(ccy),
                            "MASTER_VAULT_REPAIR",
                            f"Master vault repair contra {ccy}",
                            ccy,
                            0,
                            0,
                            None,
                            meta,
                            repair_account(ccy),
                        ),
                    )
                    cur.execute(
                        INSERT_ACCOUNT_SQL,
                        (
                            src_acct,
                            "MIGRATED_SOURCE",
                            f"Migrated source {jid}",
                            ccy,
                            0,
                            0,
                            None,
                            meta,
                            src_acct,
                        ),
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
            if crm_conn:
                crm_conn.commit()
        else:
            conn.rollback()
            if crm_conn:
                crm_conn.rollback()
    except Exception as exc:
        conn.rollback()
        if crm_conn:
            crm_conn.rollback()
        conn.close()
        fail(f"repair failed, rolled back: {exc}")
    conn.close()
    if crm_conn:
        crm_conn.close()

    result = {
        "status": "COMPLETED" if execute else "DRY_RUN",
        "runbookId": RUNBOOK_ID,
        "correlationId": correlation_id,
        "migrationPack": os.path.basename(pack_path),
        "schemaWidened": widened,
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
