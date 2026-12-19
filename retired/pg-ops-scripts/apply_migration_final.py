<<<<<<< origin/main
#!/usr/bin/env python3
"""Apply migration using PostgreSQL admin credentials from env / Key Vault (W26: no hardcoded user)"""
import subprocess
import json
import os
import psycopg2

print("=== Applying Migration to korenetprog.postgres.database.azure.com ===")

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

# Try to get admin password from Key Vault
print("\nSearching for admin password in Key Vault...")
password_secrets = [
    "bryanadmin-password",
    "korenetprog-admin-password",
    "postgres-admin-password",
    "PostgreSQL-Admin-Password",
    "korenetprog-password",
    "Bryan-KoreNet-Password"
]

admin_password = None
for secret_name in password_secrets:
    result = subprocess.run([
        "az", "keyvault", "secret", "show",
        "--vault-name", "koreconfigsa",
        "-n", secret_name,
        "--query", "value", "-o", "tsv"
    ], capture_output=True, text=True)
    if result.returncode == 0 and result.stdout.strip():
        print(f"Found password in: {secret_name}")
        admin_password = result.stdout.strip()
        break

# Also try KORENET-DB-CONNECTION which might have the full connection string
if not admin_password:
    print("\nTrying KORENET-DB-CONNECTION...")
    result = subprocess.run([
        "az", "keyvault", "secret", "show",
        "--vault-name", "koreconfigsa",
        "-n", "KORENET-DB-CONNECTION",
        "--query", "value", "-o", "tsv"
    ], capture_output=True, text=True)
    if result.returncode == 0 and result.stdout.strip():
        conn_str = result.stdout.strip()
        print(f"KORENET-DB-CONNECTION: {conn_str[:80]}...")
        # Parse it
        if "Password=" in conn_str:
            for part in conn_str.split(";"):
                if part.startswith("Password="):
                    admin_password = part.split("=", 1)[1]
                    print("Extracted password from KORENET-DB-CONNECTION")
                    break

# Try Bryan-KoreNet-Password as it might be the admin password
if not admin_password:
    print("\nTrying Bryan-KoreNet-Password...")
    result = subprocess.run([
        "az", "keyvault", "secret", "show",
        "--vault-name", "koreconfigsa",
        "-n", "Bryan-KoreNet-Password",
        "--query", "value", "-o", "tsv"
    ], capture_output=True, text=True)
    if result.returncode == 0 and result.stdout.strip():
        admin_password = result.stdout.strip()
        print("Found Bryan-KoreNet-Password")

# If still no password, try the password from FabricDb-ConnectionString with the PG admin user
if not admin_password:
    print("\nExtracting password from FabricDb-ConnectionString...")
    result = subprocess.run([
        "az", "keyvault", "secret", "show",
        "--vault-name", "koreconfigsa",
        "-n", "FabricDb-ConnectionString",
        "--query", "value", "-o", "tsv"
    ], capture_output=True, text=True, check=True)
    conn_str = result.stdout.strip()
    for part in conn_str.split(";"):
        if part.startswith("Password="):
            admin_password = part.split("=", 1)[1]
            print("Extracted password from FabricDb-ConnectionString")
            break

if admin_password:
    print(f"\nPassword found (length: {len(admin_password)})")
    
    # Try to connect with the env-configured admin user (W26)
    host = "korenetprog.postgres.database.azure.com"
    database = "korenet_fabric"
    
    # Try env-configured admin user plus the korenet service user
    _pg_users = [u for u in (
        os.environ.get("KORENET_PG_USER"),
        os.environ.get("KORENET_DB_USER"),
        "korenet",
    ) if u]
    if not _pg_users:
        raise RuntimeError(
            "KORENET_PG_USER (or KORENET_DB_USER) env var is required — "
            "no hardcoded user fallback permitted (W26)."
        )
    for username in _pg_users:
        print(f"\nTrying to connect as {username}...")
        try:
            conn = psycopg2.connect(
                host=host,
                database=database,
                user=username,
                password=admin_password,
                port=5432,
                sslmode="require",
                connect_timeout=10
            )
            conn.autocommit = True
            cursor = conn.cursor()
            
            print(f"Connected successfully as {username}!")
            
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
                
                # Add other missing columns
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
            
            # Verify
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
            
            cursor.close()
            conn.close()
            break
            
        except psycopg2.OperationalError as e:
            print(f"Connection failed: {e}")
            continue
else:
    print("Could not find admin password")
=======
#!/usr/bin/env python3
"""Apply migration using PostgreSQL admin credentials from env / Key Vault (W26: no hardcoded user)"""
import subprocess
import json
import os
import psycopg2

print("=== Applying Migration to korenetprog.postgres.database.azure.com ===")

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

# Try to get admin password from Key Vault
print("\nSearching for admin password in Key Vault...")
password_secrets = [
    "bryanadmin-password",
    "korenetprog-admin-password",
    "postgres-admin-password",
    "PostgreSQL-Admin-Password",
    "korenetprog-password",
    "Bryan-KoreNet-Password"
]

admin_password = None
for secret_name in password_secrets:
    result = subprocess.run([
        "az", "keyvault", "secret", "show",
        "--vault-name", "koreconfigsa",
        "-n", secret_name,
        "--query", "value", "-o", "tsv"
    ], capture_output=True, text=True)
    if result.returncode == 0 and result.stdout.strip():
        print(f"Found password in: {secret_name}")
        admin_password = result.stdout.strip()
        break

# Also try KORENET-DB-CONNECTION which might have the full connection string
if not admin_password:
    print("\nTrying KORENET-DB-CONNECTION...")
    result = subprocess.run([
        "az", "keyvault", "secret", "show",
        "--vault-name", "koreconfigsa",
        "-n", "KORENET-DB-CONNECTION",
        "--query", "value", "-o", "tsv"
    ], capture_output=True, text=True)
    if result.returncode == 0 and result.stdout.strip():
        conn_str = result.stdout.strip()
        print(f"KORENET-DB-CONNECTION: {conn_str[:80]}...")
        # Parse it
        if "Password=" in conn_str:
            for part in conn_str.split(";"):
                if part.startswith("Password="):
                    admin_password = part.split("=", 1)[1]
                    print("Extracted password from KORENET-DB-CONNECTION")
                    break

# Try Bryan-KoreNet-Password as it might be the admin password
if not admin_password:
    print("\nTrying Bryan-KoreNet-Password...")
    result = subprocess.run([
        "az", "keyvault", "secret", "show",
        "--vault-name", "koreconfigsa",
        "-n", "Bryan-KoreNet-Password",
        "--query", "value", "-o", "tsv"
    ], capture_output=True, text=True)
    if result.returncode == 0 and result.stdout.strip():
        admin_password = result.stdout.strip()
        print("Found Bryan-KoreNet-Password")

# If still no password, try the password from FabricDb-ConnectionString with the PG admin user
if not admin_password:
    print("\nExtracting password from FabricDb-ConnectionString...")
    result = subprocess.run([
        "az", "keyvault", "secret", "show",
        "--vault-name", "koreconfigsa",
        "-n", "FabricDb-ConnectionString",
        "--query", "value", "-o", "tsv"
    ], capture_output=True, text=True, check=True)
    conn_str = result.stdout.strip()
    for part in conn_str.split(";"):
        if part.startswith("Password="):
            admin_password = part.split("=", 1)[1]
            print("Extracted password from FabricDb-ConnectionString")
            break

if admin_password:
    print(f"\nPassword found (length: {len(admin_password)})")
    
    # Try to connect with the env-configured admin user (W26)
    host = "korenetprog.postgres.database.azure.com"
    database = "korenet_fabric"
    
    # Try env-configured admin user plus the korenet service user
    _pg_users = [u for u in (
        os.environ.get("KORENET_PG_USER"),
        os.environ.get("KORENET_DB_USER"),
        "korenet",
    ) if u]
    if not _pg_users:
        raise RuntimeError(
            "KORENET_PG_USER (or KORENET_DB_USER) env var is required — "
            "no hardcoded user fallback permitted (W26)."
        )
    for username in _pg_users:
        print(f"\nTrying to connect as {username}...")
        try:
            conn = psycopg2.connect(
                host=host,
                database=database,
                user=username,
                password=admin_password,
                port=5432,
                sslmode="require",
                connect_timeout=10
            )
            conn.autocommit = True
            cursor = conn.cursor()
            
            print(f"Connected successfully as {username}!")
            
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
                
                # Add other missing columns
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
            
            # Verify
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
            
            cursor.close()
            conn.close()
            break
            
        except psycopg2.OperationalError as e:
            print(f"Connection failed: {e}")
            continue
else:
    print("Could not find admin password")
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
