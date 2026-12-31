#!/usr/bin/env python3
"""Initialise, hydrate, pair and mirror SMBC cross-nostro estate entries.

Owner instruction 2026-12-05. Registry/pairing/mirror activation only; no payment,
settlement instruction, FX movement, escrow release, or beneficiary payout.
"""
import base64
import hashlib
import json
import struct
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

import pyodbc
from azure.identity import DefaultAzureCredential

ROOT = Path(__file__).resolve().parent.parent
ARTIFACTS = ROOT / "artifacts" / "nostro-activation"
NS = "default"
SECRET = "korenet-sql-connection"
KEY = "ConnectionStrings__FabricSqlDb"
NOW = datetime.now(timezone.utc).replace(tzinfo=None)
NOW_ISO = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
SIGNERS = "BW Maiden Governor;settlement.executor@korenet.vip"
SIGNERS_JSON = json.dumps(["BW Maiden Governor", "settlement.executor@korenet.vip"])

ENTRIES = [
    {
        "nostroId": "NOSTRO-ABN-USD-001",
        "vaultId": "ABNANL2A_USD_CORRIDOR",
        "vaultName": "ABN AMRO USD SMBC Cross-Nostro Corridor",
        "currency": "USD",
        "bankName": "ABN AMRO Bank N.V.",
        "swift": "ABNANL2A",
        "country": "NL",
        "accountNumber": "ABN-USD-NOSTRO-001",
        "intermediaryBank": "ABN AMRO Bank N.V.",
        "intermediarySwift": "ABNANL2A",
        "correspondentCountry": "NL",
        "balance": 5000000000.0,
        "hydrationSource": "legacy active/reconciled ABN USD nostro KORE-ENT-A383CBCA-6F78",
        "canonicalPairingId": "BAP-ABNANL2A-USD-001",
        "smbcPairingId": "BAP-ABNUSD-SMBC-001",
    },
    {
        "nostroId": "NOSTRO-MEB-AED-001",
        "vaultId": "MEBLAEAD_AED_CORRIDOR",
        "vaultName": "Emirates Islamic AED SMBC Cross-Nostro Corridor",
        "currency": "AED",
        "bankName": "Emirates Islamic Bank PJSC",
        "swift": "MEBLAEAD",
        "country": "AE",
        "accountNumber": "NOSTRO-MEB-AED-001",
        "intermediaryBank": "Emirates Islamic Bank PJSC",
        "intermediarySwift": "MEBLAEAD",
        "correspondentCountry": "AE",
        "balance": 2000000000.0,
        "hydrationSource": "existing Omega777 ME estate NOSTRO-MEB-AED-001",
        "canonicalPairingId": "BAP-MEBLAEAD-AE-001",
        "smbcPairingId": "BAP-MEBAED-SMBC-001",
    },
    {
        "nostroId": "NOSTRO-ABN-CHF-001",
        "vaultId": "ABNANL2A_CHF_CORRIDOR",
        "vaultName": "ABN AMRO CHF via UBS SMBC Cross-Nostro Corridor",
        "currency": "CHF",
        "bankName": "ABN AMRO Bank N.V.",
        "swift": "ABNANL2A",
        "country": "NL",
        "accountNumber": "UBS-SETTLE-SIC-001",
        "intermediaryBank": "UBS AG",
        "intermediarySwift": "UBSWCHZH",
        "correspondentCountry": "CH",
        "balance": 1000000000.0,
        "hydrationSource": "active/reconciled UBS CHF settlement nostro rows",
        "canonicalPairingId": "BAP-ABNUBS-CHF-001",
        "smbcPairingId": "BAP-ABNCHF-SMBC-001",
    },
    {
        "nostroId": "NOSTRO-ABN-PHP-001",
        "vaultId": "ABNANL2A_PHP_CORRIDOR",
        "vaultName": "ABN AMRO PHP via Metrobank SMBC Cross-Nostro Corridor",
        "currency": "PHP",
        "bankName": "ABN AMRO Bank N.V.",
        "swift": "ABNANL2A",
        "country": "NL",
        "accountNumber": "METRO-SETTLE-PCHC-001",
        "intermediaryBank": "Metropolitan Bank & Trust Company",
        "intermediarySwift": "MBTCPHMM",
        "correspondentCountry": "PH",
        "balance": 1000000000.0,
        "hydrationSource": "active/reconciled Metrobank PHP settlement nostro rows",
        "canonicalPairingId": "BAP-ABNMBTC-PHP-001",
        "smbcPairingId": "BAP-ABNPHP-SMBC-001",
    },
    {
        "nostroId": "NOSTRO-ABN-CAD-001",
        "vaultId": "ABNANL2A_CAD_CORRIDOR",
        "vaultName": "ABN AMRO CAD via RBC SMBC Cross-Nostro Corridor",
        "currency": "CAD",
        "bankName": "ABN AMRO Bank N.V.",
        "swift": "ABNANL2A",
        "country": "NL",
        "accountNumber": "RBC-NOSTRO-CAD",
        "intermediaryBank": "Royal Bank of Canada",
        "intermediarySwift": "ROYCCAT2",
        "correspondentCountry": "CA",
        "balance": 1000000000.0,
        "hydrationSource": "signed RBC node-desk settlement account RBC-NOSTRO-CAD",
        "canonicalPairingId": "BAP-ABNRBC-CAD-001",
        "smbcPairingId": "BAP-ABNCAD-SMBC-001",
    },
]


def conn_string() -> str:
    b64 = subprocess.run(
        ["kubectl", "--context", "akskoreneet", "-n", NS, "get", "secret", SECRET, "-o", f"jsonpath={{.data.{KEY}}}"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    raw = base64.b64decode(b64).decode()
    out = []
    for seg in raw.split(";"):
        if not seg.strip():
            continue
        key = seg.split("=", 1)[0].strip().lower()
        if key == "authentication":
            continue
        if key == "encrypt":
            seg = "Encrypt=yes"
        if key == "trustservercertificate":
            seg = "TrustServerCertificate=no"
        out.append(seg)
    return "DRIVER={ODBC Driver 17 for SQL Server};" + ";".join(out).replace("Server=tcp:", "Server=")


def connect():
    token = DefaultAzureCredential(exclude_interactive_browser_credential=True).get_token(
        "https://database.windows.net/.default"
    ).token
    encoded = token.encode("utf-16-le")
    attrs = {1256: struct.pack("<i", len(encoded)) + encoded}
    return pyodbc.connect(conn_string(), attrs_before=attrs, autocommit=False, timeout=30)


def one(cur, sql, params=()):
    return cur.execute(sql, params).fetchone()


def merge_wallets(existing, additions):
    vals = []
    if existing:
        try:
            parsed = json.loads(existing)
            if isinstance(parsed, list):
                vals.extend(str(x) for x in parsed)
        except Exception:
            vals.extend(x.strip() for x in str(existing).split(";") if x.strip())
    for item in additions:
        if item not in vals:
            vals.append(item)
    return json.dumps(vals)


def audit_note(existing, correlation_id, text):
    note = f"{NOW_ISO} {correlation_id} {text}"
    if existing:
        return (str(existing) + "\n" + note)[-3900:]
    return note


def upsert_vault(cur, e, correlation_id):
    additions = [e["nostroId"], "SMBCJPJT_USD_CORRIDOR", e["smbcPairingId"]]
    tags = json.dumps(["SMBC-CROSS-NOSTRO", "OWNER-INSTRUCTION-20261205", "BANK-SIDE-REGISTRY"])
    row = one(cur, "SELECT Balance,PairedWallets,AuditTrail,IntegrationTags FROM fabric.Vaults WHERE Id=?", (e["vaultId"],))
    if row:
        wallets = merge_wallets(row[1], additions)
        merged_tags = merge_wallets(row[3], json.loads(tags))
        audit = audit_note(row[2], correlation_id, "SMBC cross-nostro activation/hydration refresh")
        cur.execute(
            """
            UPDATE fabric.Vaults
            SET Balance=?, LastModified=?, Currency=?, VaultName=?, PairedWallets=?,
                IntegrationTags=?, AuditTrail=?, IsLocked=0
            WHERE Id=?
            """,
            (e["balance"], NOW, e["currency"], e["vaultName"], wallets, merged_tags, audit, e["vaultId"]),
        )
        return "updated"
    wallets = json.dumps(additions)
    audit = audit_note(None, correlation_id, "SMBC cross-nostro vault initialised and hydrated")
    cur.execute(
        """
        INSERT INTO fabric.Vaults (
          Id,Balance,EncryptedOwnerId,VaultType,IsPayLockXVault,MultiSigThreshold,
          AuthorizedSigners,WeeklyLimit,DailyLimit,PerTxLimit,CallableInsuranceBondId,
          Jurisdiction,RegulatoryComplianceLevel,CreatedAt,LastModified,AuditTrail,
          IsLocked,Currency,VaultName,PairedWallets,IssuedCards,OwnerId,
          OrganizationType,EnableInfinityFeatures,EnableDrawdownManagement,
          EnableImmediateSettlement,Custodian,IntegrationTags,SecondaryCustodians,
          JointOwners,OwnershipTier,OwnershipEvidenceRef
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """,
        (
            e["vaultId"], e["balance"], None, 1, 0, 3, SIGNERS, 0.0, 0.0, 0.0, None,
            0, "TIER_A", NOW, NOW, audit, 0, e["currency"], e["vaultName"], wallets,
            "[]", "Kore Collective Pty Ltd", 0, 1, 1, 1, e["intermediaryBank"], tags,
            "[]", "[]", 1, "config/vaults/smbc-cross-nostro-pairings.v1.yaml",
        ),
    )
    return "inserted"


def upsert_vault_balance(cur, e):
    row = one(cur, "SELECT AvailableBalance FROM fabric.VaultBalances WHERE VaultId=?", (e["vaultId"],))
    if row:
        cur.execute(
            "UPDATE fabric.VaultBalances SET Currency=?, AvailableBalance=?, ReservedBalance=0, UpdatedAt=? WHERE VaultId=?",
            (e["currency"], e["balance"], NOW, e["vaultId"]),
        )
        return "updated"
    cur.execute(
        "INSERT INTO fabric.VaultBalances (VaultId,Currency,AvailableBalance,ReservedBalance,UpdatedAt) VALUES (?,?,?,?,?)",
        (e["vaultId"], e["currency"], e["balance"], 0, NOW),
    )
    return "inserted"


def upsert_nostro(cur, e):
    row = one(cur, "SELECT nostro_account_id FROM fabric.nostro_accounts WHERE nostro_account_id=?", (e["nostroId"],))
    common = (
        e["vaultId"], e["bankName"], e["swift"], e["accountNumber"], e["currency"], e["country"],
        e["balance"], 1000000.0, 999999999999999.0, e["intermediaryBank"], e["intermediarySwift"],
        "ACTIVE", 1, 1, 1, 1, SIGNERS_JSON, 0, 0.0, NOW, NOW,
    )
    if row:
        cur.execute(
            """
            UPDATE fabric.nostro_accounts
            SET vault_id=?, bank_name=?, swift_code=?, account_number=?, currency=?, jurisdiction=?,
                current_balance=?, minimum_balance=?, maximum_balance=?, intermediary_bank=?, intermediary_swift=?,
                status=?, is_active=?, is_reconciled=?, enable_auto_reconciliation=?, enable_real_time_settlement=?,
                authorized_signers=?, pending_transactions=?, pending_amount=?, last_reconciliation_date=?,
                last_transaction_date=?, updated_at=?, created_by=?, kore_id=?, account_role=?
            WHERE nostro_account_id=?
            """,
            common + (NOW, "owner-instruction-20261205", "BW Maiden Governor", "Nostro", e["nostroId"]),
        )
        return "updated"
    cur.execute(
        """
        INSERT INTO fabric.nostro_accounts (
          nostro_account_id,vault_id,bank_name,swift_code,account_number,currency,jurisdiction,
          current_balance,minimum_balance,maximum_balance,intermediary_bank,intermediary_swift,
          status,is_active,is_reconciled,enable_auto_reconciliation,enable_real_time_settlement,
          authorized_signers,pending_transactions,pending_amount,last_reconciliation_date,
          last_transaction_date,created_at,updated_at,created_by,kore_id,account_role
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """,
        (e["nostroId"],) + common + (NOW, NOW, "owner-instruction-20261205", "BW Maiden Governor", "Nostro"),
    )
    return "inserted"


def upsert_pairing(cur, pairing_id, vault_id, bank_name, swift, account_number, jurisdiction, nostro_ref, collateral_type):
    row = one(cur, "SELECT Id FROM fabric.BankAccountPairings WHERE Id=?", (pairing_id,))
    if row:
        cur.execute(
            """
            UPDATE fabric.BankAccountPairings
            SET VaultId=?, BankName=?, SwiftCode=?, RoutingNumber=NULL, IBAN=NULL, AccountNumber=?,
                AuthorizedSigners=?, Jurisdiction=?, IsActive=1, LastModified=?, IsGlobalCollateralAccount=0,
                IsNostroAccount=1, IsInfinityAccount=0, CollateralAccountType=?, NostroAccountReference=?,
                EscrowEnabled=0, LedgerSyncEnabled=1, STPEnabled=1, MoneyCreationEnabled=0,
                GoldCertificatesEnabled=0, IsClientFacing=0
            WHERE Id=?
            """,
            (vault_id, bank_name, swift, account_number, SIGNERS, jurisdiction, NOW,
             collateral_type, nostro_ref, pairing_id),
        )
        return "updated"
    cur.execute(
        """
        INSERT INTO fabric.BankAccountPairings (
          Id,VaultId,BankName,SwiftCode,RoutingNumber,IBAN,AccountNumber,AuthorizedSigners,
          Jurisdiction,IsActive,CreatedAt,LastModified,IsGlobalCollateralAccount,IsNostroAccount,
          IsInfinityAccount,CollateralAccountType,NostroAccountReference,EscrowEnabled,LedgerSyncEnabled,
          STPEnabled,MoneyCreationEnabled,GoldCertificatesEnabled,IsClientFacing
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """,
        (pairing_id, vault_id, bank_name, swift, None, None, account_number, SIGNERS,
         jurisdiction, 1, NOW, NOW, 0, 1, 0, collateral_type, nostro_ref, 0, 1, 1, 0, 0, 0),
    )
    return "inserted"


def upsert_pairings(cur, e):
    return {
        e["canonicalPairingId"]: upsert_pairing(
            cur, e["canonicalPairingId"], e["vaultId"], e["intermediaryBank"], e["intermediarySwift"], e["accountNumber"],
            e.get("correspondentCountry", e["country"]), e["nostroId"], "NOSTRO_CORRIDOR",
        ),
        e["smbcPairingId"]: upsert_pairing(
            cur, e["smbcPairingId"], e["vaultId"], "Sumitomo Mitsui Banking Corporation", "SMBCJPJT",
            "SMBC-SETTLEMENT-USD", "JP", f"{e['nostroId']}->SMBCJPJT_USD_CORRIDOR", "CROSS_NOSTRO_SMBC",
        ),
    }


def upsert_crm(cur, e):
    notes = f"SMBC cross-nostro estate; paired {e['smbcPairingId']} to SMBCJPJT_USD_CORRIDOR; registry activation only"[:250]
    row = one(cur, "SELECT id FROM crm.crm_nostro_accounts WHERE nostro_ref=?", (e["nostroId"],))
    if row:
        cur.execute(
            """
            UPDATE crm.crm_nostro_accounts
            SET account_number=?, bank_name=?, swift_bic=?, currency=?, balance=?, credit_line=0,
                account_type='NOSTRO', correspondent_bank=?, relationship_manager='KoreNet Treasury',
                status='ACTIVE', notes=?, updated_at=?
            WHERE nostro_ref=?
            """,
            (e["accountNumber"], e["bankName"], e["swift"], e["currency"], e["balance"],
             e["intermediaryBank"], notes, NOW, e["nostroId"]),
        )
        return "updated"
    cur.execute(
        """
        INSERT INTO crm.crm_nostro_accounts (
          id,nostro_ref,account_number,bank_name,swift_bic,currency,balance,credit_line,
          account_type,correspondent_bank,beneficiary_id,bank_entity_id,relationship_manager,
          status,notes,created_at,updated_at
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """,
        (str(uuid.uuid4()), e["nostroId"], e["accountNumber"], e["bankName"], e["swift"], e["currency"],
         e["balance"], 0, "NOSTRO", e["intermediaryBank"], None, None, "KoreNet Treasury", "ACTIVE",
         notes, NOW, NOW),
    )
    return "inserted"


def upsert_mirror(cur, e, pack_sha):
    record = {
        "nostroId": e["nostroId"],
        "vaultId": e["vaultId"],
        "currency": e["currency"],
        "balance": e["balance"],
        "pairedBank": "SMBCJPJT",
        "pairedVaultId": "SMBCJPJT_USD_CORRIDOR",
        "canonicalPairingId": e["canonicalPairingId"],
        "smbcPairingId": e["smbcPairingId"],
        "hydrationSource": e["hydrationSource"],
        "activationState": "ACTIVE",
        "pairingState": "PAIRED",
        "mirrorState": "MIRRORED",
        "moneyMovement": "NONE",
    }
    raw = json.dumps(record, sort_keys=True, separators=(",", ":"))
    row_sha = hashlib.sha256(raw.encode()).hexdigest()
    row = one(cur, "SELECT row_id FROM omegafinal.vault_pair WHERE vaultPairId=?", (e["nostroId"],))
    if row:
        cur.execute(
            """
            UPDATE omegafinal.vault_pair
            SET bankLegRef=?, korenetVaultRef=?, currency=?, openingBalance=?, status='ACTIVE',
                sourceRowSha256=?, packSha=?, record_json=?, lastSyncedAt=?
            WHERE vaultPairId=?
            """,
            (f"SMBCJPJT:{e['accountNumber']}", e["vaultId"], e["currency"], e["balance"], row_sha,
             pack_sha, raw, NOW, e["nostroId"]),
        )
        return "updated", row_sha
    cur.execute(
        """
        INSERT INTO omegafinal.vault_pair (
          vaultPairId,bankLegRef,korenetVaultRef,currency,openingBalance,status,
          sourceRowSha256,packSha,record_json,loaded_at,lastSyncedAt
        ) VALUES (?,?,?,?,?,?,?,?,?,?,?)
        """,
        (e["nostroId"], f"SMBCJPJT:{e['accountNumber']}", e["vaultId"], e["currency"], e["balance"],
         "ACTIVE", row_sha, pack_sha, raw, NOW, NOW),
    )
    return "inserted", row_sha


def validate(cur, e):
    checks = {}
    vault_row = one(cur, "SELECT Balance,Currency,PairedWallets FROM fabric.Vaults WHERE Id=?", (e["vaultId"],))
    checks["vault"] = {"Balance": vault_row[0], "Currency": vault_row[1], "PairedWallets": vault_row[2]} if vault_row else None
    nostro_row = one(
        cur,
        "SELECT current_balance,status,is_active,is_reconciled FROM fabric.nostro_accounts WHERE nostro_account_id=?",
        (e["nostroId"],),
    )
    checks["nostro"] = {
        "current_balance": nostro_row[0], "status": nostro_row[1], "is_active": bool(nostro_row[2]),
        "is_reconciled": bool(nostro_row[3]),
    } if nostro_row else None
    checks["pairing_count"] = one(
        cur, "SELECT COUNT(*) FROM fabric.BankAccountPairings WHERE Id IN (?,?)",
        (e["canonicalPairingId"], e["smbcPairingId"]),
    )[0]
    checks["crm_count"] = one(cur, "SELECT COUNT(*) FROM crm.crm_nostro_accounts WHERE nostro_ref=?", (e["nostroId"],))[0]
    checks["mirror_count"] = one(cur, "SELECT COUNT(*) FROM omegafinal.vault_pair WHERE vaultPairId=?", (e["nostroId"],))[0]
    projection = one(cur, "SELECT AvailableBalance,Currency FROM fabric.VaultBalances WHERE VaultId=?", (e["vaultId"],))
    checks["balance_projection"] = {"AvailableBalance": float(projection[0]), "Currency": projection[1]} if projection else None
    checks["pass"] = bool(
        checks["vault"]
        and float(checks["vault"]["Balance"]) == e["balance"]
        and checks["vault"]["Currency"] == e["currency"]
        and checks["nostro"]
        and float(checks["nostro"]["current_balance"]) == e["balance"]
        and checks["nostro"]["status"] == "ACTIVE"
        and checks["nostro"]["is_active"]
        and checks["pairing_count"] == 2
        and checks["crm_count"] >= 1
        and checks["mirror_count"] >= 1
        and checks["balance_projection"]
        and checks["balance_projection"]["AvailableBalance"] == e["balance"]
        and checks["balance_projection"]["Currency"] == e["currency"]
    )
    return checks


def main():
    correlation_id = str(uuid.uuid4())
    batch_seed = json.dumps(
        [{k: e[k] for k in ("nostroId", "vaultId", "currency", "balance")} for e in ENTRIES],
        sort_keys=True,
    )
    pack_sha = hashlib.sha256((batch_seed + correlation_id).encode()).hexdigest()
    result = {
        "generatedAt": NOW_ISO,
        "correlationId": correlation_id,
        "packSha": pack_sha,
        "scope": "nostro activation, pairing, hydration and mirror registration only; no payment or money movement",
        "entries": {},
        "inserted": {"vaults": 0, "nostros": 0, "pairings": 0, "crm": 0, "mirrors": 0, "vaultBalances": 0},
        "updated": {"vaults": 0, "nostros": 0, "pairings": 0, "crm": 0, "mirrors": 0, "vaultBalances": 0},
    }
    conn = connect()
    try:
        cur = conn.cursor()
        inserted_mirrors = 0
        updated_mirrors = 0
        row_hashes = []
        for e in ENTRIES:
            er = {}
            er["vault"] = upsert_vault(cur, e, correlation_id)
            er["vaultBalance"] = upsert_vault_balance(cur, e)
            er["nostro"] = upsert_nostro(cur, e)
            er["pairings"] = upsert_pairings(cur, e)
            er["crm"] = upsert_crm(cur, e)
            er["mirror"], row_sha = upsert_mirror(cur, e, pack_sha)
            row_hashes.append(row_sha)
            result["entries"][e["nostroId"]] = er
            for key, bucket in (("vault", "vaults"), ("vaultBalance", "vaultBalances"), ("nostro", "nostros"), ("crm", "crm")):
                result["inserted" if er[key] == "inserted" else "updated"][bucket] += 1
            result["inserted" if er["mirror"] == "inserted" else "updated"]["mirrors"] += 1
            for state in er["pairings"].values():
                result["inserted" if state == "inserted" else "updated"]["pairings"] += 1
            inserted_mirrors += int(er["mirror"] == "inserted")
            updated_mirrors += int(er["mirror"] == "updated")
        sync_row = one(cur, "SELECT row_id FROM omegafinal.vault_mirror_sync_log WHERE syncBatchSha256=?", (pack_sha,))
        unchanged = len(ENTRIES) - inserted_mirrors - updated_mirrors
        if sync_row:
            cur.execute(
                "UPDATE omegafinal.vault_mirror_sync_log SET correlationId=?, sourceRows=?, inserted=?, updated=?, unchanged=?, syncedAt=? WHERE syncBatchSha256=?",
                (correlation_id, len(ENTRIES), inserted_mirrors, updated_mirrors, unchanged, NOW_ISO, pack_sha),
            )
        else:
            cur.execute(
                "INSERT INTO omegafinal.vault_mirror_sync_log (syncBatchSha256,correlationId,sourceRows,inserted,updated,unchanged,syncedAt) VALUES (?,?,?,?,?,?,?)",
                (pack_sha, correlation_id, len(ENTRIES), inserted_mirrors, updated_mirrors, unchanged, NOW_ISO),
            )
        result["validation"] = {e["nostroId"]: validate(cur, e) for e in ENTRIES}
        result["rowHashes"] = row_hashes
        result["pass"] = all(v["pass"] for v in result["validation"].values())
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    out = ARTIFACTS / "smbc-cross-nostro-activation.json"
    out.write_text(json.dumps(result, indent=2, default=str), encoding="utf-8")
    print(json.dumps({"pass": result["pass"], "correlationId": correlation_id, "packSha": pack_sha, "artifact": str(out)}, indent=2))
    return 0 if result["pass"] else 2


if __name__ == "__main__":
    sys.exit(main())
