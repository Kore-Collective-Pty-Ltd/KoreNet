<<<<<<< origin/main
#!/usr/bin/env python3
"""Apply the Custodian column migration directly via SQL"""
import subprocess
import json
import os

print("=== Applying Migration via Direct SQL ===")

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

# Get connection string
print("Fetching connection string from Key Vault...")
result = subprocess.run([
    "az", "keyvault", "secret", "show",
    "--vault-name", "koreconfigsa",
    "-n", "FabricDb-ConnectionString",
    "--query", "value", "-o", "tsv"
], capture_output=True, text=True, check=True)

conn_string = result.stdout.strip()
print(f"Connection string retrieved (length: {len(conn_string)})")

# Parse connection string
# Format: Host=xxx;Database=xxx;Username=xxx;Password=xxx
conn_parts = {}
for part in conn_string.split(";"):
    if "=" in part:
        key, value = part.split("=", 1)
        conn_parts[key.strip()] = value.strip()

print(f"Host: {conn_parts.get('Host', conn_parts.get('Server', 'unknown'))}")
print(f"Database: {conn_parts.get('Database', 'unknown')}")

# Install psycopg2 if needed
try:
    import psycopg2
except ImportError:
    print("Installing psycopg2...")
    subprocess.run(["pip3", "install", "psycopg2-binary"], check=True)
    import psycopg2

# Build connection parameters
host = conn_parts.get("Host") or conn_parts.get("Server")
database = conn_parts.get("Database")
user = conn_parts.get("Username") or conn_parts.get("User Id")
password = conn_parts.get("Password")
port = conn_parts.get("Port", "5432")

print(f"\nConnecting to PostgreSQL at {host}:{port}/{database}...")

try:
    conn = psycopg2.connect(
        host=host,
        database=database,
        user=user,
        password=password,
        port=port,
        sslmode="require"
    )
    conn.autocommit = True
    cursor = conn.cursor()
    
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
        
        # Also add other missing columns from the migration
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
    
    # Verify the column exists now
    print("\nVerifying schema after migration...")
    cursor.execute("""
        SELECT column_name 
        FROM information_schema.columns 
        WHERE table_name = 'Vaults'
        ORDER BY ordinal_position
    """)
    columns = cursor.fetchall()
    print(f"Vaults table columns: {[c[0] for c in columns]}")
    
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
    
except Exception as e:
    print(f"ERROR: {e}")
    import traceback
    traceback.print_exc()
=======
#!/usr/bin/env python3
"""Apply the Custodian column migration directly via SQL"""
import subprocess
import json
import os

print("=== Applying Migration via Direct SQL ===")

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

# Get connection string
print("Fetching connection string from Key Vault...")
result = subprocess.run([
    "az", "keyvault", "secret", "show",
    "--vault-name", "koreconfigsa",
    "-n", "FabricDb-ConnectionString",
    "--query", "value", "-o", "tsv"
], capture_output=True, text=True, check=True)

conn_string = result.stdout.strip()
print(f"Connection string retrieved (length: {len(conn_string)})")

# Parse connection string
# Format: Host=xxx;Database=xxx;Username=xxx;Password=xxx
conn_parts = {}
for part in conn_string.split(";"):
    if "=" in part:
        key, value = part.split("=", 1)
        conn_parts[key.strip()] = value.strip()

print(f"Host: {conn_parts.get('Host', conn_parts.get('Server', 'unknown'))}")
print(f"Database: {conn_parts.get('Database', 'unknown')}")

# Install psycopg2 if needed
try:
    import psycopg2
except ImportError:
    print("Installing psycopg2...")
    subprocess.run(["pip3", "install", "psycopg2-binary"], check=True)
    import psycopg2

# Build connection parameters
host = conn_parts.get("Host") or conn_parts.get("Server")
database = conn_parts.get("Database")
user = conn_parts.get("Username") or conn_parts.get("User Id")
password = conn_parts.get("Password")
port = conn_parts.get("Port", "5432")

print(f"\nConnecting to PostgreSQL at {host}:{port}/{database}...")

try:
    conn = psycopg2.connect(
        host=host,
        database=database,
        user=user,
        password=password,
        port=port,
        sslmode="require"
    )
    conn.autocommit = True
    cursor = conn.cursor()
    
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
        
        # Also add other missing columns from the migration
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
    
    # Verify the column exists now
    print("\nVerifying schema after migration...")
    cursor.execute("""
        SELECT column_name 
        FROM information_schema.columns 
        WHERE table_name = 'Vaults'
        ORDER BY ordinal_position
    """)
    columns = cursor.fetchall()
    print(f"Vaults table columns: {[c[0] for c in columns]}")
    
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
    
except Exception as e:
    print(f"ERROR: {e}")
    import traceback
    traceback.print_exc()
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
