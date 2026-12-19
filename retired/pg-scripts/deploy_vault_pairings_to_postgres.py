<<<<<<< origin/main
#!/usr/bin/env python3
"""
Deploy Vault Pairing Records to PostgreSQL Production Database
Connects directly to PostgreSQL and inserts all 33 vault-bank account pairings.
"""

import json
import os
import sys
from datetime import datetime

import psycopg2


def get_db_connection():
    """Get PostgreSQL database connection"""
    connection_strings = [
        os.getenv(
            "KORENET_PG_CONNECTION_STRING",
            "postgresql://${DB_USERNAME}:${DB_PASSWORD}@korenetprog.postgres.database.azure.com:5432/korenet_fabric?sslmode=require",
        ),
    ]

    for conn_str in connection_strings:
        try:
            print(f"Trying connection: {conn_str.split('@')[1]}")
            conn = psycopg2.connect(conn_str)
            print(f"✓ Connected successfully!")
            return conn
        except Exception as e:
            print(f"  Failed: {e}")
            continue

    raise Exception("Could not connect to PostgreSQL database")


def deploy_vault_pairings():
    """Deploy all vault pairing records to PostgreSQL"""
    print("=" * 80)
    print("Deploying Vault Pairing Records to PostgreSQL Production Database")
    print("=" * 80)
    print()

    print("Loading vault pairing records...")
    with open(
        "Complete_Investec_Deliverables_Final/vault_bank_pairings_all_33_accounts.json",
        "r",
    ) as f:
        pairings = json.load(f)

    print(f"✓ Loaded {len(pairings)} vault pairing records")
    print()

    print("Connecting to PostgreSQL database...")
    conn = get_db_connection()
    cursor = conn.cursor()
    print()

    print("Checking BankAccountPairings table...")
    cursor.execute(
        """
        SELECT EXISTS (
            SELECT FROM information_schema.tables
            WHERE table_name = 'BankAccountPairings'
        );
    """
    )
    table_exists = cursor.fetchone()[0]

    if not table_exists:
        print("⚠ BankAccountPairings table does not exist. Creating it...")
        cursor.execute(
            """
            CREATE TABLE "BankAccountPairings" (
                "Id" VARCHAR(34) PRIMARY KEY,
                "VaultId" VARCHAR(34) NOT NULL,
                "BankName" VARCHAR(255) NOT NULL,
                "SwiftCode" VARCHAR(50),
                "RoutingNumber" VARCHAR(50),
                "IBAN" VARCHAR(50),
                "AccountNumber" VARCHAR(50),
                "AuthorizedSigners" TEXT,
                "Jurisdiction" VARCHAR(50),
                "IsActive" BOOLEAN DEFAULT TRUE,
                "CreatedAt" TIMESTAMP NOT NULL,
                "LastModified" TIMESTAMP NOT NULL,
                "IsGlobalCollateralAccount" BOOLEAN DEFAULT FALSE,
                "IsNostroAccount" BOOLEAN DEFAULT FALSE,
                "IsInfinityAccount" BOOLEAN DEFAULT FALSE,
                "CollateralAccountType" VARCHAR(100),
                "NostroAccountReference" VARCHAR(100),
                "EscrowEnabled" BOOLEAN DEFAULT TRUE,
                "LedgerSyncEnabled" BOOLEAN DEFAULT TRUE,
                "STPEnabled" BOOLEAN DEFAULT TRUE,
                "MoneyCreationEnabled" BOOLEAN DEFAULT TRUE,
                "GoldCertificatesEnabled" BOOLEAN DEFAULT TRUE
            );
        """
        )
        conn.commit()
        print("✓ Created BankAccountPairings table")
    else:
        print("✓ BankAccountPairings table exists")
    print()

    print("Inserting vault pairing records...")
    inserted_count = 0
    updated_count = 0

    for i, pairing in enumerate(pairings, 1):
        try:
            cursor.execute(
                'SELECT "Id" FROM "BankAccountPairings" WHERE "Id" = %s',
                (pairing["id"],),
            )
            exists = cursor.fetchone()

            if exists:
                cursor.execute(
                    """
                    UPDATE "BankAccountPairings" SET
                        "VaultId" = %s,
                        "BankName" = %s,
                        "SwiftCode" = %s,
                        "RoutingNumber" = %s,
                        "IBAN" = %s,
                        "AccountNumber" = %s,
                        "AuthorizedSigners" = %s,
                        "Jurisdiction" = %s,
                        "IsActive" = %s,
                        "LastModified" = %s,
                        "IsGlobalCollateralAccount" = %s,
                        "IsNostroAccount" = %s,
                        "IsInfinityAccount" = %s,
                        "CollateralAccountType" = %s,
                        "NostroAccountReference" = %s,
                        "EscrowEnabled" = %s,
                        "LedgerSyncEnabled" = %s,
                        "STPEnabled" = %s,
                        "MoneyCreationEnabled" = %s,
                        "GoldCertificatesEnabled" = %s
                    WHERE "Id" = %s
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
                    INSERT INTO "BankAccountPairings" (
                        "Id", "VaultId", "BankName", "SwiftCode", "RoutingNumber",
                        "IBAN", "AccountNumber", "AuthorizedSigners", "Jurisdiction",
                        "IsActive", "CreatedAt", "LastModified",
                        "IsGlobalCollateralAccount", "IsNostroAccount", "IsInfinityAccount",
                        "CollateralAccountType", "NostroAccountReference",
                        "EscrowEnabled", "LedgerSyncEnabled", "STPEnabled",
                        "MoneyCreationEnabled", "GoldCertificatesEnabled"
                    ) VALUES (
                        %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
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
    print(f"✓ Inserted: {inserted_count} new records")
    print(f"✓ Updated: {updated_count} existing records")
    print(f"✓ Total: {inserted_count + updated_count} vault-bank pairings deployed")
    print()

    print("Verifying deployment...")
    cursor.execute('SELECT COUNT(*) FROM "BankAccountPairings"')
    total_count = cursor.fetchone()[0]
    print(f"✓ Total records in BankAccountPairings table: {total_count}")

    cursor.close()
    conn.close()

    return inserted_count + updated_count


if __name__ == "__main__":
    try:
        os.chdir("/home/ubuntu/repos/KoreNet")
        count = deploy_vault_pairings()
        print()
        print(
            f"Successfully deployed {count} vault-bank account pairings to PostgreSQL!"
        )
        sys.exit(0)
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        import traceback

        traceback.print_exc()
        sys.exit(1)
=======
#!/usr/bin/env python3
"""
Deploy Vault Pairing Records to PostgreSQL Production Database
Connects directly to PostgreSQL and inserts all 33 vault-bank account pairings.
"""
# RETIRED (fail-closed): ungated vault-pairing write - no runbook executor gate. Reversible retirement.
raise RuntimeError("RETIRED (fail-closed): ungated vault-pairing write. Rebuild as a gated runbook (CONFIRM RUNBOOK EXECUTION + PNR preflight) before use.")

import json
import os
import sys
from datetime import datetime

import psycopg2


def get_db_connection():
    """Get PostgreSQL database connection"""
    connection_strings = [
        os.getenv(
            "KORENET_PG_CONNECTION_STRING",
            "postgresql://${DB_USERNAME}:${DB_PASSWORD}@korenetprog.postgres.database.azure.com:5432/korenet_fabric?sslmode=require",
        ),
    ]

    for conn_str in connection_strings:
        try:
            print(f"Trying connection: {conn_str.split('@')[1]}")
            conn = psycopg2.connect(conn_str)
            print(f"✓ Connected successfully!")
            return conn
        except Exception as e:
            print(f"  Failed: {e}")
            continue

    raise Exception("Could not connect to PostgreSQL database")


def deploy_vault_pairings():
    """Deploy all vault pairing records to PostgreSQL"""
    print("=" * 80)
    print("Deploying Vault Pairing Records to PostgreSQL Production Database")
    print("=" * 80)
    print()

    print("Loading vault pairing records...")
    with open(
        "Complete_Investec_Deliverables_Final/vault_bank_pairings_all_33_accounts.json",
        "r",
    ) as f:
        pairings = json.load(f)

    print(f"✓ Loaded {len(pairings)} vault pairing records")
    print()

    print("Connecting to PostgreSQL database...")
    conn = get_db_connection()
    cursor = conn.cursor()
    print()

    print("Checking BankAccountPairings table...")
    cursor.execute(
        """
        SELECT EXISTS (
            SELECT FROM information_schema.tables
            WHERE table_name = 'BankAccountPairings'
        );
    """
    )
    table_exists = cursor.fetchone()[0]

    if not table_exists:
        print("⚠ BankAccountPairings table does not exist. Creating it...")
        cursor.execute(
            """
            CREATE TABLE "BankAccountPairings" (
                "Id" VARCHAR(34) PRIMARY KEY,
                "VaultId" VARCHAR(34) NOT NULL,
                "BankName" VARCHAR(255) NOT NULL,
                "SwiftCode" VARCHAR(50),
                "RoutingNumber" VARCHAR(50),
                "IBAN" VARCHAR(50),
                "AccountNumber" VARCHAR(50),
                "AuthorizedSigners" TEXT,
                "Jurisdiction" VARCHAR(50),
                "IsActive" BOOLEAN DEFAULT TRUE,
                "CreatedAt" TIMESTAMP NOT NULL,
                "LastModified" TIMESTAMP NOT NULL,
                "IsGlobalCollateralAccount" BOOLEAN DEFAULT FALSE,
                "IsNostroAccount" BOOLEAN DEFAULT FALSE,
                "IsInfinityAccount" BOOLEAN DEFAULT FALSE,
                "CollateralAccountType" VARCHAR(100),
                "NostroAccountReference" VARCHAR(100),
                "EscrowEnabled" BOOLEAN DEFAULT TRUE,
                "LedgerSyncEnabled" BOOLEAN DEFAULT TRUE,
                "STPEnabled" BOOLEAN DEFAULT TRUE,
                "MoneyCreationEnabled" BOOLEAN DEFAULT TRUE,
                "GoldCertificatesEnabled" BOOLEAN DEFAULT TRUE
            );
        """
        )
        conn.commit()
        print("✓ Created BankAccountPairings table")
    else:
        print("✓ BankAccountPairings table exists")
    print()

    print("Inserting vault pairing records...")
    inserted_count = 0
    updated_count = 0

    for i, pairing in enumerate(pairings, 1):
        try:
            cursor.execute(
                'SELECT "Id" FROM "BankAccountPairings" WHERE "Id" = %s',
                (pairing["id"],),
            )
            exists = cursor.fetchone()

            if exists:
                cursor.execute(
                    """
                    UPDATE "BankAccountPairings" SET
                        "VaultId" = %s,
                        "BankName" = %s,
                        "SwiftCode" = %s,
                        "RoutingNumber" = %s,
                        "IBAN" = %s,
                        "AccountNumber" = %s,
                        "AuthorizedSigners" = %s,
                        "Jurisdiction" = %s,
                        "IsActive" = %s,
                        "LastModified" = %s,
                        "IsGlobalCollateralAccount" = %s,
                        "IsNostroAccount" = %s,
                        "IsInfinityAccount" = %s,
                        "CollateralAccountType" = %s,
                        "NostroAccountReference" = %s,
                        "EscrowEnabled" = %s,
                        "LedgerSyncEnabled" = %s,
                        "STPEnabled" = %s,
                        "MoneyCreationEnabled" = %s,
                        "GoldCertificatesEnabled" = %s
                    WHERE "Id" = %s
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
                    INSERT INTO "BankAccountPairings" (
                        "Id", "VaultId", "BankName", "SwiftCode", "RoutingNumber",
                        "IBAN", "AccountNumber", "AuthorizedSigners", "Jurisdiction",
                        "IsActive", "CreatedAt", "LastModified",
                        "IsGlobalCollateralAccount", "IsNostroAccount", "IsInfinityAccount",
                        "CollateralAccountType", "NostroAccountReference",
                        "EscrowEnabled", "LedgerSyncEnabled", "STPEnabled",
                        "MoneyCreationEnabled", "GoldCertificatesEnabled"
                    ) VALUES (
                        %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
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
    print(f"✓ Inserted: {inserted_count} new records")
    print(f"✓ Updated: {updated_count} existing records")
    print(f"✓ Total: {inserted_count + updated_count} vault-bank pairings deployed")
    print()

    print("Verifying deployment...")
    cursor.execute('SELECT COUNT(*) FROM "BankAccountPairings"')
    total_count = cursor.fetchone()[0]
    print(f"✓ Total records in BankAccountPairings table: {total_count}")

    cursor.close()
    conn.close()

    return inserted_count + updated_count


if __name__ == "__main__":
    try:
        os.chdir("/home/ubuntu/repos/KoreNet")
        count = deploy_vault_pairings()
        print()
        print(
            f"Successfully deployed {count} vault-bank account pairings to PostgreSQL!"
        )
        sys.exit(0)
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        import traceback

        traceback.print_exc()
        sys.exit(1)
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
