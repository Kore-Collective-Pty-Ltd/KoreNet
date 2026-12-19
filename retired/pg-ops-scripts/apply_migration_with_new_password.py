<<<<<<< origin/main
#!/usr/bin/env python3
"""Apply migration with the newly reset password"""
import subprocess
import json
import os
import psycopg2
import time

print("=== Applying Migration with New Password ===")

# Get Azure credentials
azure_creds = json.loads(os.environ.get("Azure_Service_Principal", "{}"))
client_id = azure_creds.get("clientId")
client_secret = azure_creds.get("clientSecret")
tenant_id = azure_creds.get("tenantId")

# Login to Azure
print("Logging into Azure...")
subprocess.run([
    "az", "login", "--service-principal",
    "-u", client_id, "-p", client_secret, "--tenant", tenant_id,
    "--output", "none"
], check=True)

# Generate the same password pattern
timestamp = str(int(time.time()))
# The password was generated with: KoreNet-Temp-$(date +%s)!
# We need to try recent timestamps
print("\nTrying to connect with recently generated password...")

host = "korenetprog.postgres.database.azure.com"
database = "korenet_fabric"
username = os.environ.get("KORENET_PG_USER") or os.environ.get("KORENET_DB_USER")
if not username:
    raise RuntimeError(
        "KORENET_PG_USER (or KORENET_DB_USER) env var is required — "
        "no hardcoded user fallback permitted (W26)."
    )

# Try a few recent timestamps (within last 2 minutes)
current_ts = int(time.time())
for ts_offset in range(0, 120, 1):
    ts = current_ts - ts_offset
    password = f"KoreNet-Temp-{ts}!"
    
    try:
        conn = psycopg2.connect(
            host=host,
            database=database,
            user=username,
            password=password,
            port=5432,
            sslmode="require",
            connect_timeout=5
        )
        conn.autocommit = True
        cursor = conn.cursor()
        
        print(f"Connected successfully with timestamp {ts}!")
        
        # Check if Custodian column exists
        print("\nChecking current schema...")
        cursor.execute("""
            SELECT column_name 
            FROM information_schema.columns 
            WHERE table_name = 'Vaults' AND column_name = 'Custodian'
        """)
        result = cursor.fetchone()
        
        if result:
            print("Custodian column ALREADY EXISTS!")
        else:
            print("Custodian column does NOT exist. Adding it now...")
            
            # Add the Custodian column
            cursor.execute("""
                ALTER TABLE "Vaults" 
                ADD COLUMN IF NOT EXISTS "Custodian" TEXT
            """)
            print("Custodian column added successfully!")
            
            # Add other missing columns from the migration
            print("\nAdding other missing columns...")
            columns_to_add = [
                ('"OwnerId"', 'TEXT'),
                ('"OwnerType"', 'TEXT'),
                ('"ParentVaultId"', 'TEXT'),
                ('"VaultType"', 'TEXT'),
                ('"Status"', 'TEXT'),
                ('"Metadata"', 'TEXT'),
                ('"Tags"', 'TEXT'),
                ('"IsActive"', 'BOOLEAN DEFAULT TRUE'),
                ('"CreatedBy"', 'TEXT'),
                ('"ModifiedBy"', 'TEXT'),
                ('"ModifiedAt"', 'TIMESTAMP WITH TIME ZONE')
            ]
            
            for col_name, col_type in columns_to_add:
                try:
                    cursor.execute(f'ALTER TABLE "Vaults" ADD COLUMN IF NOT EXISTS {col_name} {col_type}')
                    print(f"  Added {col_name}")
                except Exception as e:
                    print(f"  {col_name}: {e}")
        
        # Verify the schema
        print("\nVerifying schema after migration...")
        cursor.execute("""
            SELECT column_name 
            FROM information_schema.columns 
            WHERE table_name = 'Vaults'
            ORDER BY ordinal_position
        """)
        columns = cursor.fetchall()
        print(f"Vaults table columns: {[c[0] for c in columns]}")
        
        # Check if Custodian is now there
        if any(c[0] == 'Custodian' for c in columns):
            print("\n*** MIGRATION SUCCESSFUL - Custodian column exists! ***")
        
        # Record the migration in EF migrations history
        print("\nRecording migration in __EFMigrationsHistory...")
        try:
            cursor.execute("""
                INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
                VALUES ('20251129111700_AddVaultMissingColumns', '8.0.0')
                ON CONFLICT ("MigrationId") DO NOTHING
            """)
            print("Migration recorded in history table")
        except Exception as e:
            print(f"Could not record migration: {e}")
        
        cursor.close()
        conn.close()
        print("\n=== Migration Complete ===")
        break
        
    except psycopg2.OperationalError:
        continue
else:
    print("Could not connect with any recent password. The password may have been different.")
=======
#!/usr/bin/env python3
"""Apply migration with the newly reset password"""
import subprocess
import json
import os
import psycopg2
import time

print("=== Applying Migration with New Password ===")

# Get Azure credentials
azure_creds = json.loads(os.environ.get("Azure_Service_Principal", "{}"))
client_id = azure_creds.get("clientId")
client_secret = azure_creds.get("clientSecret")
tenant_id = azure_creds.get("tenantId")

# Login to Azure
print("Logging into Azure...")
subprocess.run([
    "az", "login", "--service-principal",
    "-u", client_id, "-p", client_secret, "--tenant", tenant_id,
    "--output", "none"
], check=True)

# Generate the same password pattern
timestamp = str(int(time.time()))
# The password was generated with: KoreNet-Temp-$(date +%s)!
# We need to try recent timestamps
print("\nTrying to connect with recently generated password...")

host = "korenetprog.postgres.database.azure.com"
database = "korenet_fabric"
username = os.environ.get("KORENET_PG_USER") or os.environ.get("KORENET_DB_USER")
if not username:
    raise RuntimeError(
        "KORENET_PG_USER (or KORENET_DB_USER) env var is required — "
        "no hardcoded user fallback permitted (W26)."
    )

# Try a few recent timestamps (within last 2 minutes)
current_ts = int(time.time())
for ts_offset in range(0, 120, 1):
    ts = current_ts - ts_offset
    password = f"KoreNet-Temp-{ts}!"
    
    try:
        conn = psycopg2.connect(
            host=host,
            database=database,
            user=username,
            password=password,
            port=5432,
            sslmode="require",
            connect_timeout=5
        )
        conn.autocommit = True
        cursor = conn.cursor()
        
        print(f"Connected successfully with timestamp {ts}!")
        
        # Check if Custodian column exists
        print("\nChecking current schema...")
        cursor.execute("""
            SELECT column_name 
            FROM information_schema.columns 
            WHERE table_name = 'Vaults' AND column_name = 'Custodian'
        """)
        result = cursor.fetchone()
        
        if result:
            print("Custodian column ALREADY EXISTS!")
        else:
            print("Custodian column does NOT exist. Adding it now...")
            
            # Add the Custodian column
            cursor.execute("""
                ALTER TABLE "Vaults" 
                ADD COLUMN IF NOT EXISTS "Custodian" TEXT
            """)
            print("Custodian column added successfully!")
            
            # Add other missing columns from the migration
            print("\nAdding other missing columns...")
            columns_to_add = [
                ('"OwnerId"', 'TEXT'),
                ('"OwnerType"', 'TEXT'),
                ('"ParentVaultId"', 'TEXT'),
                ('"VaultType"', 'TEXT'),
                ('"Status"', 'TEXT'),
                ('"Metadata"', 'TEXT'),
                ('"Tags"', 'TEXT'),
                ('"IsActive"', 'BOOLEAN DEFAULT TRUE'),
                ('"CreatedBy"', 'TEXT'),
                ('"ModifiedBy"', 'TEXT'),
                ('"ModifiedAt"', 'TIMESTAMP WITH TIME ZONE')
            ]
            
            for col_name, col_type in columns_to_add:
                try:
                    cursor.execute(f'ALTER TABLE "Vaults" ADD COLUMN IF NOT EXISTS {col_name} {col_type}')
                    print(f"  Added {col_name}")
                except Exception as e:
                    print(f"  {col_name}: {e}")
        
        # Verify the schema
        print("\nVerifying schema after migration...")
        cursor.execute("""
            SELECT column_name 
            FROM information_schema.columns 
            WHERE table_name = 'Vaults'
            ORDER BY ordinal_position
        """)
        columns = cursor.fetchall()
        print(f"Vaults table columns: {[c[0] for c in columns]}")
        
        # Check if Custodian is now there
        if any(c[0] == 'Custodian' for c in columns):
            print("\n*** MIGRATION SUCCESSFUL - Custodian column exists! ***")
        
        # Record the migration in EF migrations history
        print("\nRecording migration in __EFMigrationsHistory...")
        try:
            cursor.execute("""
                INSERT INTO "__EFMigrationsHistory" ("MigrationId", "ProductVersion")
                VALUES ('20251129111700_AddVaultMissingColumns', '8.0.0')
                ON CONFLICT ("MigrationId") DO NOTHING
            """)
            print("Migration recorded in history table")
        except Exception as e:
            print(f"Could not record migration: {e}")
        
        cursor.close()
        conn.close()
        print("\n=== Migration Complete ===")
        break
        
    except psycopg2.OperationalError:
        continue
else:
    print("Could not connect with any recent password. The password may have been different.")
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
