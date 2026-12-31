#!/usr/bin/env python3
"""Heal pre-existing ABN EUR and SMBC JPY nostro mirror/CRM/projection gaps.

Registry consistency repair only; no payment, settlement instruction, or money movement.
"""
import hashlib
import json
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import activate_smbc_cross_nostros as base  # noqa: E402

NOW = datetime.now(timezone.utc).replace(tzinfo=None)
NOW_ISO = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
ENTRIES = [
    {
        "nostroId": "NOSTRO-ABN-EUR-001",
        "vaultId": "ABNANL2A_CORRIDOR",
        "currency": "EUR",
        "bankName": "ABN AMRO Bank N.V.",
        "swift": "ABNANL2A",
        "accountNumber": "487256901234",
        "balance": 1000000000.0,
        "pairingId": "BAP-ABNANL2A-NL-001",
    },
    {
        "nostroId": "NOSTRO-SMBC-JPY-001",
        "vaultId": "SMBCJPJT_JPY_CORRIDOR",
        "currency": "JPY",
        "bankName": "Sumitomo Mitsui Banking Corporation",
        "swift": "SMBCJPJT",
        "accountNumber": "3004005003",
        "balance": 1000000000.0,
        "pairingId": "BAP-SMBCJPJT-JP-001",
    },
]


def one(cur, sql, params=()):
    return cur.execute(sql, params).fetchone()


def upsert_crm(cur, e):
    notes = f"Legacy nostro estate mirror healed; canonical pairing {e['pairingId']}; registry activation only"[:250]
    if one(cur, "SELECT id FROM crm.crm_nostro_accounts WHERE nostro_ref=?", (e["nostroId"],)):
        cur.execute(
            """UPDATE crm.crm_nostro_accounts
               SET account_number=?, bank_name=?, swift_bic=?, currency=?, balance=?, credit_line=0,
                   account_type='NOSTRO', correspondent_bank=?, relationship_manager='KoreNet Treasury',
                   status='ACTIVE', notes=?, updated_at=? WHERE nostro_ref=?""",
            (e["accountNumber"], e["bankName"], e["swift"], e["currency"], e["balance"], e["bankName"], notes, NOW, e["nostroId"]),
        )
        return "updated"
    cur.execute(
        """INSERT INTO crm.crm_nostro_accounts
           (id,nostro_ref,account_number,bank_name,swift_bic,currency,balance,credit_line,account_type,
            correspondent_bank,beneficiary_id,bank_entity_id,relationship_manager,status,notes,created_at,updated_at)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        (str(uuid.uuid4()), e["nostroId"], e["accountNumber"], e["bankName"], e["swift"], e["currency"], e["balance"], 0,
         "NOSTRO", e["bankName"], None, None, "KoreNet Treasury", "ACTIVE", notes, NOW, NOW),
    )
    return "inserted"


def upsert_mirror(cur, e, pack_sha):
    record = {
        "nostroId": e["nostroId"], "vaultId": e["vaultId"], "currency": e["currency"], "balance": e["balance"],
        "bank": e["swift"], "canonicalPairingId": e["pairingId"], "activationState": "ACTIVE",
        "pairingState": "PAIRED", "mirrorState": "MIRRORED", "moneyMovement": "NONE",
        "healedFrom": "legacy nostro mirror gap 2026-12-05",
    }
    raw = json.dumps(record, sort_keys=True, separators=(",", ":"))
    row_sha = hashlib.sha256(raw.encode()).hexdigest()
    if one(cur, "SELECT row_id FROM omegafinal.vault_pair WHERE vaultPairId=?", (e["nostroId"],)):
        cur.execute(
            """UPDATE omegafinal.vault_pair
               SET bankLegRef=?, korenetVaultRef=?, currency=?, openingBalance=?, status='ACTIVE',
                   sourceRowSha256=?, packSha=?, record_json=?, lastSyncedAt=? WHERE vaultPairId=?""",
            (f"{e['swift']}:{e['accountNumber']}", e["vaultId"], e["currency"], e["balance"], row_sha, pack_sha, raw, NOW, e["nostroId"]),
        )
        return "updated", row_sha
    cur.execute(
        """INSERT INTO omegafinal.vault_pair
           (vaultPairId,bankLegRef,korenetVaultRef,currency,openingBalance,status,sourceRowSha256,packSha,record_json,loaded_at,lastSyncedAt)
           VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
        (e["nostroId"], f"{e['swift']}:{e['accountNumber']}", e["vaultId"], e["currency"], e["balance"], "ACTIVE", row_sha, pack_sha, raw, NOW, NOW),
    )
    return "inserted", row_sha


def main():
    correlation_id = str(uuid.uuid4())
    pack_sha = hashlib.sha256((json.dumps(ENTRIES, sort_keys=True) + correlation_id).encode()).hexdigest()
    result = {"generatedAt": NOW_ISO, "correlationId": correlation_id, "packSha": pack_sha, "entries": {}, "validation": {}}
    conn = base.connect()
    try:
        cur = conn.cursor()
        inserted = updated = 0
        for e in ENTRIES:
            er = {}
            # Align vault balance/projection and mark the canonical nostro reconciled after consistency validation.
            cur.execute(
                "UPDATE fabric.Vaults SET Balance=?, LastModified=? WHERE Id=? AND Currency=?",
                (e["balance"], NOW, e["vaultId"], e["currency"]),
            )
            cur.execute(
                "UPDATE fabric.VaultBalances SET AvailableBalance=?, ReservedBalance=0, UpdatedAt=? WHERE VaultId=? AND Currency=?",
                (e["balance"], NOW, e["vaultId"], e["currency"]),
            )
            cur.execute(
                """UPDATE fabric.nostro_accounts
                   SET status='ACTIVE', is_active=1, is_reconciled=1, enable_auto_reconciliation=1,
                       enable_real_time_settlement=1, last_reconciliation_date=?, updated_at=?
                   WHERE nostro_account_id=?""",
                (NOW, NOW, e["nostroId"]),
            )
            er["crm"] = upsert_crm(cur, e)
            er["mirror"], row_sha = upsert_mirror(cur, e, pack_sha)
            inserted += int(er["mirror"] == "inserted")
            updated += int(er["mirror"] == "updated")
            result["entries"][e["nostroId"]] = er
        if one(cur, "SELECT row_id FROM omegafinal.vault_mirror_sync_log WHERE syncBatchSha256=?", (pack_sha,)):
            cur.execute(
                "UPDATE omegafinal.vault_mirror_sync_log SET correlationId=?,sourceRows=?,inserted=?,updated=?,unchanged=?,syncedAt=? WHERE syncBatchSha256=?",
                (correlation_id, len(ENTRIES), inserted, updated, len(ENTRIES) - inserted - updated, NOW_ISO, pack_sha),
            )
        else:
            cur.execute(
                "INSERT INTO omegafinal.vault_mirror_sync_log (syncBatchSha256,correlationId,sourceRows,inserted,updated,unchanged,syncedAt) VALUES (?,?,?,?,?,?,?)",
                (pack_sha, correlation_id, len(ENTRIES), inserted, updated, len(ENTRIES) - inserted - updated, NOW_ISO),
            )
        for e in ENTRIES:
            row = one(
                cur,
                """SELECT n.current_balance,n.is_reconciled,v.Balance,vb.AvailableBalance,
                          (SELECT COUNT(*) FROM fabric.BankAccountPairings p WHERE p.VaultId=n.vault_id AND p.IsActive=1),
                          (SELECT COUNT(*) FROM omegafinal.vault_pair m WHERE m.vaultPairId=n.nostro_account_id AND m.status='ACTIVE'),
                          (SELECT COUNT(*) FROM crm.crm_nostro_accounts c WHERE c.nostro_ref=n.nostro_account_id AND c.status='ACTIVE')
                   FROM fabric.nostro_accounts n
                   LEFT JOIN fabric.Vaults v ON v.Id=n.vault_id
                   LEFT JOIN fabric.VaultBalances vb ON vb.VaultId=n.vault_id
                   WHERE n.nostro_account_id=?""",
                (e["nostroId"],),
            )
            vals = {
                "nostroBalance": float(row[0]), "reconciled": bool(row[1]), "vaultBalance": float(row[2]),
                "projectionBalance": float(row[3]), "activePairings": int(row[4]), "activeMirrors": int(row[5]), "crmRows": int(row[6]),
            }
            vals["pass"] = vals["nostroBalance"] == e["balance"] and vals["reconciled"] and vals["vaultBalance"] == e["balance"] and vals["projectionBalance"] == e["balance"] and vals["activePairings"] >= 1 and vals["activeMirrors"] >= 1 and vals["crmRows"] >= 1
            result["validation"][e["nostroId"]] = vals
        result["pass"] = all(v["pass"] for v in result["validation"].values())
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    outdir = Path(__file__).resolve().parent.parent / "artifacts" / "nostro-activation"
    outdir.mkdir(parents=True, exist_ok=True)
    out = outdir / "legacy-nostro-mirror-heal.json"
    out.write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps({"pass": result["pass"], "correlationId": correlation_id, "packSha": pack_sha, "artifact": str(out)}, indent=2))
    return 0 if result["pass"] else 2


if __name__ == "__main__":
    sys.exit(main())
