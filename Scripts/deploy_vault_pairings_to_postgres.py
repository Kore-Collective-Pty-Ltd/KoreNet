#!/usr/bin/env python3
"""
Deploy Vault Pairing Records to KoreNetProd (Azure SQL).
Connects via pyodbc and inserts all vault-bank account pairings.
"""
# RETIRED (fail-closed): ungated financial write - no runbook executor gate. Reversible retirement.
raise RuntimeError(
    "RETIRED (fail-closed): ungated financial write. Rebuild as a gated runbook (CONFIRM RUNBOOK EXECUTION + PNR preflight) before use."
)

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Scripts"))
from _sql_env import connect, sql_connection_string  # noqa: E402


def get_db_connection():
    """Get SQL Server database connection (fail-closed on missing config)."""
    return connect(sql_connection_string())


def deploy_vault_pairings():
    """Deploy all vault pairing records to KoreNetProd"""
    print("=" * 80)
    print("Deploying Vault Pairing Records to KoreNetProd (Azure SQL)")
    print("=" * 80)
    print()

    print("Loading vault pairing records...")
    with open(
        ROOT
        / "Complete_Investec_Deliverables_Final/vault_bank_pairings_all_33_accounts.json",
        "r",
    ) as f:
        pairings = json.load(f)

    print(f"Loaded {len(pairings)} vault pairing records")
    print()

    print("Connecting to Azure SQL database...")
    conn = get_db_connection()
    cursor = conn.cursor()
    print()

    print("Checking BankAccountPairings table...")
    cursor.execute(
        "SELECT CASE WHEN OBJECT_ID('dbo.BankAccountPairings', 'U') IS NULL THEN 0 ELSE 1 END"
    )
    table_exists = bool(cursor.fetchone()[0])

    if not table_exists:
        print("BankAccountPairings table does not exist. Creating it...")
        cursor.execute(
            """
            CREATE TABLE [BankAccountPairings] (
                [Id] NVARCHAR(64) PRIMARY KEY,
                [VaultId] NVARCHAR(64) NOT NULL,
                [BankName] NVARCHAR(255) NOT NULL,
                [SwiftCode] NVARCHAR(50),
                [RoutingNumber] NVARCHAR(50),
                [IBAN] NVARCHAR(50),
                [AccountNumber] NVARCHAR(50),
                [AuthorizedSigners] NVARCHAR(max),
                [Jurisdiction] NVARCHAR(50),
                [IsActive] BIT DEFAULT 1,
                [CreatedAt] DATETIMEOFFSET NOT NULL,
                [LastModified] DATETIMEOFFSET NOT NULL,
                [IsGlobalCollateralAccount] BIT DEFAULT 0,
                [IsNostroAccount] BIT DEFAULT 0,
                [IsInfinityAccount] BIT DEFAULT 0,
                [CollateralAccountType] NVARCHAR(100),
                [NostroAccountReference] NVARCHAR(100),
                [EscrowEnabled] BIT DEFAULT 1,
                [LedgerSyncEnabled] BIT DEFAULT 1,
                [STPEnabled] BIT DEFAULT 1,
                [MoneyCreationEnabled] BIT DEFAULT 1,
                [GoldCertificatesEnabled] BIT DEFAULT 1
            );
        """
        )
        conn.commit()
        print("Created BankAccountPairings table")
    else:
        print("BankAccountPairings table exists")
    print()

    print("Inserting vault pairing records...")
    inserted_count = 0
    updated_count = 0

    for i, pairing in enumerate(pairings, 1):
        try:
            cursor.execute(
                "SELECT [Id] FROM [BankAccountPairings] WHERE [Id] = ?",
                (pairing["id"],),
            )
            exists = cursor.fetchone()

            if exists:
                cursor.execute(
                    """
                    UPDATE [BankAccountPairings] SET
                        [VaultId] = ?,
                        [BankName] = ?,
                        [SwiftCode] = ?,
                        [RoutingNumber] = ?,
                        [IBAN] = ?,
                        [AccountNumber] = ?,
                        [AuthorizedSigners] = ?,
                        [Jurisdiction] = ?,
                        [IsActive] = ?,
                        [LastModified] = ?,
                        [IsGlobalCollateralAccount] = ?,
                        [IsNostroAccount] = ?,
                        [IsInfinityAccount] = ?,
                        [CollateralAccountType] = ?,
                        [NostroAccountReference] = ?,
                        [EscrowEnabled] = ?,
                        [LedgerSyncEnabled] = ?,
                        [STPEnabled] = ?,
                        [MoneyCreationEnabled] = ?,
                        [GoldCertificatesEnabled] = ?
                    WHERE [Id] = ?
                """,
                    (
                        pairing["vault_id"],
                        pairing["bank_name"],
                        pairing["swift_code"],
                        pairing["routing_number"],
                        pairing["iban"],
                        pairing["account_number"],
                        ",".join(pairing["authorized_signers"]),
                        pairing["jurisdiction"],
                        pairing["is_active"],
                        pairing["last_modified"],
                        pairing["is_global_collateral_account"],
                        pairing["is_nostro_account"],
                        pairing["is_infinity_account"],
                        pairing["collateral_account_type"],
                        pairing["nostro_account_reference"],
                        pairing["escrow_enabled"],
                        pairing["ledger_sync_enabled"],
                        pairing["stp_enabled"],
                        pairing["money_creation_enabled"],
                        pairing["gold_certificates_enabled"],
                        pairing["id"],
                    ),
                )
                updated_count += 1
                print(
                    f"[{i}/{len(pairings)}] Updated: {pairing['id']} -> {pairing['vault_id']}"
                )
            else:
                cursor.execute(
                    """
                    INSERT INTO [BankAccountPairings] (
                        [Id], [VaultId], [BankName], [SwiftCode], [RoutingNumber],
                        [IBAN], [AccountNumber], [AuthorizedSigners], [Jurisdiction],
                        [IsActive], [CreatedAt], [LastModified],
                        [IsGlobalCollateralAccount], [IsNostroAccount], [IsInfinityAccount],
                        [CollateralAccountType], [NostroAccountReference],
                        [EscrowEnabled], [LedgerSyncEnabled], [STPEnabled],
                        [MoneyCreationEnabled], [GoldCertificatesEnabled]
                    ) VALUES (
                        ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
                    )
                """,
                    (
                        pairing["id"],
                        pairing["vault_id"],
                        pairing["bank_name"],
                        pairing["swift_code"],
                        pairing["routing_number"],
                        pairing["iban"],
                        pairing["account_number"],
                        ",".join(pairing["authorized_signers"]),
                        pairing["jurisdiction"],
                        pairing["is_active"],
                        pairing["created_at"],
                        pairing["last_modified"],
                        pairing["is_global_collateral_account"],
                        pairing["is_nostro_account"],
                        pairing["is_infinity_account"],
                        pairing["collateral_account_type"],
                        pairing["nostro_account_reference"],
                        pairing["escrow_enabled"],
                        pairing["ledger_sync_enabled"],
                        pairing["stp_enabled"],
                        pairing["money_creation_enabled"],
                        pairing["gold_certificates_enabled"],
                    ),
                )
                inserted_count += 1
                print(
                    f"[{i}/{len(pairings)}] Inserted: {pairing['id']} -> {pairing['vault_id']}"
                )

            conn.commit()

        except Exception as e:
            print(f"[{i}/{len(pairings)}] ERROR: {pairing['id']} - {e}")
            conn.rollback()
            continue

    print()
    print("=" * 80)
    print("DEPLOYMENT COMPLETE")
    print("=" * 80)
    print(f"Inserted: {inserted_count} new records")
    print(f"Updated: {updated_count} existing records")
    print(f"Total: {inserted_count + updated_count} vault-bank pairings deployed")
    print()

    print("Verifying deployment...")
    cursor.execute("SELECT COUNT(*) FROM [BankAccountPairings]")
    total_count = cursor.fetchone()[0]
    print(f"Total records in BankAccountPairings table: {total_count}")

    cursor.close()
    conn.close()

    return inserted_count + updated_count


if __name__ == "__main__":
    try:
        count = deploy_vault_pairings()
        print()
        print(
            f"Successfully deployed {count} vault-bank account pairings to Azure SQL!"
        )
        sys.exit(0)
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        import traceback

        traceback.print_exc()
        sys.exit(1)
