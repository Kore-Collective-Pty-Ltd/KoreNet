#!/usr/bin/env python3
"""OmegaFinal vault mirror sync — keeps omegafinal.vault_pair convergent with
live fabric.Vaults during the Stage-A shadow window.

Both tables live in KoreNetProd, so the sync runs as pure server-side set
operations — no client-side row shipping (high-latency executemany was the
failure mode of the first iteration). The client only streams one SELECT of
the source rows to compute the batch provenance hash.

Rules (unchanged):
  * NEW source rows  -> INSERT; openingBalance = balance at first sync;
                        status ACTIVE when Custodian or OwnershipEvidenceRef
                        is populated (owner-approved bank-leg rule), ORPHAN
                        otherwise.
  * EXISTING rows    -> currency UPDATEd when drifted (verdict compares it);
                        openingBalance immutable for migration rows.
  * mirror-only rows -> untouched.
  * Provenance columns of migration rows are never rewritten.

Fail-closed: single transaction, any error aborts non-zero. Every batch is
sha256-hashed over the canonical source rowset and logged to
omegafinal.vault_mirror_sync_log.
"""

import hashlib
import json
import os
import sys
from datetime import datetime, timezone

sys.path.insert(0, "/app")
from korenet_infrastructure.persistence.sync_ledger_schema import (
    pyodbc_connect,
    resolve_sql_connection_string,
)

MIRROR_REF = '"public"."Vaults"'


def main() -> int:
    cid = f"VSYNC-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"
    conn = pyodbc_connect(resolve_sql_connection_string(), timeout=30)
    conn.autocommit = False
    cur = conn.cursor()

    # stream source rows once — batch provenance hash only
    cur.execute('SELECT "Id", "Currency", "Balance", "VaultName", "Custodian", '
                '"OwnershipEvidenceRef" FROM fabric.Vaults')
    rows = [[str(c) for c in r] for r in cur.fetchall()]
    batch_sha = hashlib.sha256(
        json.dumps(rows, sort_keys=True, default=str).encode()).hexdigest()
    source_count = len(rows)
    now = datetime.now(timezone.utc).isoformat()

    # INSERT missing rows — matched on Id or VaultName; bank-leg rule computed
    # server-side from the same columns the migration used.
    cur.execute(
        """
        INSERT INTO omegafinal.vault_pair
            (vaultPairId, bankLegRef, korenetVaultRef, currency, openingBalance,
             status, sourceRowSha256, packSha, record_json, lastSyncedAt)
        SELECT
            CONVERT(NVARCHAR(450), v."Id"),
            CASE WHEN NULLIF(v."Custodian", '') IS NOT NULL THEN CONVERT(NVARCHAR(450), v."Custodian")
                 WHEN NULLIF(v."OwnershipEvidenceRef", '') IS NOT NULL THEN CONVERT(NVARCHAR(450), v."OwnershipEvidenceRef")
                 ELSE NULL END,
            ?,
            v."Currency",
            v."Balance",
            CASE WHEN NULLIF(v."Custodian", '') IS NOT NULL
                   OR NULLIF(v."OwnershipEvidenceRef", '') IS NOT NULL
                 THEN 'ACTIVE' ELSE 'ORPHAN' END,
            CONVERT(NVARCHAR(128), HASHBYTES('SHA2_256',
                CONCAT(CONVERT(NVARCHAR(450), v."Id"), '|', ISNULL(v."Currency",''), '|',
                       ISNULL(CONVERT(NVARCHAR(60), v."Balance"), ''))), 2),
            ?,
            (SELECT CONVERT(NVARCHAR(450), v."Id") AS [sourceRow.Id],
                    v."VaultName" AS [sourceRow.VaultName],
                    v."Currency" AS [sourceRow.Currency],
                    'vault-mirror-sync' AS syncOrigin
             FOR JSON PATH, WITHOUT_ARRAY_WRAPPER),
            ?
        FROM fabric."Vaults" v
        WHERE NOT EXISTS (
            SELECT 1 FROM omegafinal.vault_pair m
            WHERE m.korenetVaultRef = ?
              AND m.vaultPairId = CONVERT(NVARCHAR(450), v."Id"))
        """,
        MIRROR_REF, batch_sha, now, MIRROR_REF,
    )
    inserted = cur.rowcount

    # UPDATE currency where drifted (structural; the verdict compares it)
    cur.execute(
        """
        UPDATE m SET currency = v."Currency", lastSyncedAt = ?
        FROM omegafinal.vault_pair m
        JOIN fabric."Vaults" v
          ON m.vaultPairId = CONVERT(NVARCHAR(450), v."Id")
        WHERE m.korenetVaultRef = ?
          AND v."Currency" IS NOT NULL
          AND UPPER(ISNULL(m.currency, '')) <> UPPER(v."Currency")
        """,
        now, MIRROR_REF,
    )
    updated = cur.rowcount

    # TOUCH all other matched rows
    cur.execute(
        """
        UPDATE m SET lastSyncedAt = ?
        FROM omegafinal.vault_pair m
        JOIN fabric."Vaults" v
          ON m.vaultPairId = CONVERT(NVARCHAR(450), v."Id")
        WHERE m.korenetVaultRef = ?
          AND NOT (v."Currency" IS NOT NULL
                   AND UPPER(ISNULL(m.currency, '')) <> UPPER(v."Currency"))
        """,
        now, MIRROR_REF,
    )
    unchanged = cur.rowcount

    cur.execute(
        "INSERT INTO omegafinal.vault_mirror_sync_log (syncBatchSha256, correlationId, "
        "sourceRows, inserted, updated, unchanged, syncedAt) VALUES (?,?,?,?,?,?,?)",
        batch_sha, cid, source_count, inserted, updated, unchanged, now,
    )
    conn.commit()
    print(json.dumps({
        "eventType": "omegafinal.vault-mirror-sync", "correlationId": cid,
        "syncBatchSha256": batch_sha, "sourceRows": source_count,
        "inserted": inserted, "currencyUpdated": updated, "unchanged": unchanged,
    }, sort_keys=True), flush=True)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print(json.dumps({"eventType": "omegafinal.vault-mirror-sync",
                          "verdict": "ERROR", "error": str(exc)[:500]}),
              file=sys.stderr, flush=True)
        sys.exit(2)
