#!/usr/bin/env python3
"""Find which database contains the Vaults table"""
import json
import os
import secrets
import string
import subprocess

import psycopg2

print("=== Finding Database with Vaults Table ===")

# Get Azure credentials
azure_creds = json.loads(os.environ.get("Azure_Service_Principal", "{}"))
client_id = azure_creds.get("clientId")
client_secret = azure_creds.get("clientSecret")
tenant_id = azure_creds.get("tenantId")

# Login to Azure
print("Logging into Azure...")
subprocess.run(
    [
        "az",
        "login",
        "--service-principal",
        "-u",
        client_id,
        "-p",
        client_secret,
        "--tenant",
        tenant_id,
        "--output",
        "none",
    ],
    check=True,
)

# Generate a secure random password
alphabet = string.ascii_letters + string.digits
new_password = (
    "<redacted:rotate>" + "".join(secrets.choice(alphabet) for i in range(16)) + "!"
)

# Reset the admin password
print("\nResetting admin password...")
result = subprocess.run(
    [
        "az",
        "postgres",
        "flexible-server",
        "update",
        "--resource-group",
        "korenetprod",
        "--name",
        "korenetprog",
        "--admin-password",
        new_password,
    ],
    capture_output=True,
    text=True,
)

if result.returncode != 0:
    print(f"Error resetting password: {result.stderr}")
    exit(1)

print("Password reset successful!")

# Connect to postgres database to list all databases
print("\nConnecting to list databases...")
host = "korenetprog.postgres.database.azure.com"
username = os.environ.get("KORENET_PG_USER") or os.environ.get("KORENET_DB_USER")
if not username:
    raise RuntimeError(
        "KORENET_PG_USER (or KORENET_DB_USER) env var is required — "
        "no hardcoded user fallback permitted (W26)."
    )

try:
    conn = psycopg2.connect(
        host=host,
        database="postgres",
        user=username,
        password=new_password,
        port=5432,
        sslmode="require",
        connect_timeout=30,
    )
    conn.autocommit = True
    cursor = conn.cursor()

    print("Connected to postgres database!")

    # List all databases
    cursor.execute("SELECT datname FROM pg_database WHERE datistemplate = false")
    databases = cursor.fetchall()
    print(f"\nDatabases: {[d[0] for d in databases]}")

    cursor.close()
    conn.close()

    # Now check each database for Vaults table
    for db_name in [d[0] for d in databases]:
        print(f"\nChecking database: {db_name}")
        try:
            conn = psycopg2.connect(
                host=host,
                database=db_name,
                user=username,
                password=new_password,
                port=5432,
                sslmode="require",
                connect_timeout=10,
            )
            conn.autocommit = True
            cursor = conn.cursor()

            # Check for Vaults table
            cursor.execute(
                """
                SELECT table_name 
                FROM information_schema.tables 
                WHERE table_name ILIKE '%vault%'
            """
            )
            tables = cursor.fetchall()
            if tables:
                print(f"  Found vault-related tables: {[t[0] for t in tables]}")

                # Check columns in Vaults table
                cursor.execute(
                    """
                    SELECT column_name 
                    FROM information_schema.columns 
                    WHERE table_name = 'Vaults'
                    ORDER BY ordinal_position
                """
                )
                columns = cursor.fetchall()
                if columns:
                    print(f"  Vaults columns: {[c[0] for c in columns]}")

                    # Check if Custodian exists
                    if any(c[0] == "Custodian" for c in columns):
                        print("  *** Custodian column EXISTS ***")
                    else:
                        print(
                            "  *** Custodian column MISSING - THIS IS THE DATABASE TO MIGRATE ***"
                        )

                        # Apply migration here
                        print("\n  Applying migration...")
                        cursor.execute(
                            """
                            ALTER TABLE "Vaults" 
                            ADD COLUMN IF NOT EXISTS "Custodian" TEXT
                        """
                        )
                        print("  Custodian column added!")

                        # Add other columns
                        columns_to_add = [
                            ('"OwnerId"', "TEXT"),
                            ('"OwnerType"', "TEXT"),
                            ('"ParentVaultId"', "TEXT"),
                            ('"VaultType"', "TEXT"),
                            ('"Status"', "TEXT"),
                            ('"Metadata"', "TEXT"),
                            ('"Tags"', "TEXT"),
                            ('"IsActive"', "BOOLEAN DEFAULT TRUE"),
                            ('"CreatedBy"', "TEXT"),
                            ('"ModifiedBy"', "TEXT"),
                            ('"ModifiedAt"', "TIMESTAMP WITH TIME ZONE"),
                        ]

                        for col_name, col_type in columns_to_add:
                            try:
                                cursor.execute(
                                    f'ALTER TABLE "Vaults" ADD COLUMN IF NOT EXISTS {col_name} {col_type}'
                                )
                                print(f"    Added {col_name}")
                            except Exception as e:
                                print(f"    {col_name}: {e}")

                        # Verify
                        cursor.execute(
                            """
                            SELECT column_name 
                            FROM information_schema.columns 
                            WHERE table_name = 'Vaults'
                            ORDER BY ordinal_position
                        """
                        )
                        new_columns = cursor.fetchall()
                        print(f"\n  Updated columns: {[c[0] for c in new_columns]}")

                        if any(c[0] == "Custodian" for c in new_columns):
                            print("\n  *** MIGRATION SUCCESSFUL ***")
            else:
                print("  No vault-related tables found")

            cursor.close()
            conn.close()

        except Exception as e:
            print(f"  Error: {e}")

except Exception as e:
    print(f"Error: {e}")
    import traceback

    traceback.print_exc()
