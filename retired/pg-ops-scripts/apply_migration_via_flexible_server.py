<<<<<<< origin/main
#!/usr/bin/env python3
"""Apply migration via Azure PostgreSQL Flexible Server"""
import subprocess
import json
import os

print("=== Applying Migration via Azure PostgreSQL Flexible Server ===")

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

# Get PostgreSQL flexible server details
print("\nGetting PostgreSQL flexible server details...")
result = subprocess.run([
    "az", "postgres", "flexible-server", "show",
    "--resource-group", "korenetprod",
    "--name", "korenetprog",
    "-o", "json"
], capture_output=True, text=True)

if result.returncode == 0:
    server_info = json.loads(result.stdout)
    fqdn = server_info.get("fullyQualifiedDomainName")
    print(f"Server FQDN: {fqdn}")
    print(f"State: {server_info.get('state')}")
    print(f"Version: {server_info.get('version')}")
else:
    print(f"Error: {result.stderr}")

# Try to get admin password from Key Vault
print("\nTrying to get PostgreSQL credentials from Key Vault...")
secret_names = [
    "PostgreSQL-Admin-Password",
    "postgres-admin-password",
    "korenetprog-password",
    "FabricDb-Password",
    "postgres-password"
]

password = None
for secret_name in secret_names:
    result = subprocess.run([
        "az", "keyvault", "secret", "show",
        "--vault-name", "koreconfigsa",
        "-n", secret_name,
        "--query", "value", "-o", "tsv"
    ], capture_output=True, text=True)
    if result.returncode == 0 and result.stdout.strip():
        print(f"Found password in secret: {secret_name}")
        password = result.stdout.strip()
        break

# Also try to get username
print("\nTrying to get PostgreSQL username...")
username_secrets = ["PostgreSQL-Admin-Username", "postgres-admin-username", "korenetprog-username"]
username = None
for secret_name in username_secrets:
    result = subprocess.run([
        "az", "keyvault", "secret", "show",
        "--vault-name", "koreconfigsa",
        "-n", secret_name,
        "--query", "value", "-o", "tsv"
    ], capture_output=True, text=True)
    if result.returncode == 0 and result.stdout.strip():
        print(f"Found username in secret: {secret_name}")
        username = result.stdout.strip()
        break

# Get the full connection string and parse it differently
print("\nParsing connection string for credentials...")
result = subprocess.run([
    "az", "keyvault", "secret", "show",
    "--vault-name", "koreconfigsa",
    "-n", "FabricDb-ConnectionString",
    "--query", "value", "-o", "tsv"
], capture_output=True, text=True, check=True)

conn_string = result.stdout.strip()
print(f"Connection string format: {conn_string[:50]}...")

# Parse different connection string formats
if "Host=" in conn_string:
    # Npgsql format: Host=xxx;Database=xxx;Username=xxx;Password=xxx
    parts = {}
    for part in conn_string.split(";"):
        if "=" in part:
            key, value = part.split("=", 1)
            parts[key.strip()] = value.strip()
    username = parts.get("Username") or parts.get("User Id")
    password = parts.get("Password")
    database = parts.get("Database")
elif "postgresql://" in conn_string:
    # URI format: postgresql://user:pass@host:port/database
    import urllib.parse
    parsed = urllib.parse.urlparse(conn_string)
    username = parsed.username
    password = parsed.password
    database = parsed.path.lstrip("/")

print(f"Username: {username}")
print(f"Database: {database}")

# Now connect to the flexible server
if fqdn and username and password:
    print(f"\nConnecting to {fqdn}...")
    
    import psycopg2
    
    try:
        conn = psycopg2.connect(
            host=fqdn,
            database=database or "korenet_fabric",
            user=username,
            password=password,
            port=5432,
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
        
        cursor.close()
        conn.close()
        print("\n=== Migration Complete ===")
        
    except Exception as e:
        print(f"Connection error: {e}")
else:
    print("Missing credentials - cannot connect")
=======
#!/usr/bin/env python3
"""Apply migration via Azure PostgreSQL Flexible Server"""
import subprocess
import json
import os

print("=== Applying Migration via Azure PostgreSQL Flexible Server ===")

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

# Get PostgreSQL flexible server details
print("\nGetting PostgreSQL flexible server details...")
result = subprocess.run([
    "az", "postgres", "flexible-server", "show",
    "--resource-group", "korenetprod",
    "--name", "korenetprog",
    "-o", "json"
], capture_output=True, text=True)

if result.returncode == 0:
    server_info = json.loads(result.stdout)
    fqdn = server_info.get("fullyQualifiedDomainName")
    print(f"Server FQDN: {fqdn}")
    print(f"State: {server_info.get('state')}")
    print(f"Version: {server_info.get('version')}")
else:
    print(f"Error: {result.stderr}")

# Try to get admin password from Key Vault
print("\nTrying to get PostgreSQL credentials from Key Vault...")
secret_names = [
    "PostgreSQL-Admin-Password",
    "postgres-admin-password",
    "korenetprog-password",
    "FabricDb-Password",
    "postgres-password"
]

password = None
for secret_name in secret_names:
    result = subprocess.run([
        "az", "keyvault", "secret", "show",
        "--vault-name", "koreconfigsa",
        "-n", secret_name,
        "--query", "value", "-o", "tsv"
    ], capture_output=True, text=True)
    if result.returncode == 0 and result.stdout.strip():
        print(f"Found password in secret: {secret_name}")
        password = result.stdout.strip()
        break

# Also try to get username
print("\nTrying to get PostgreSQL username...")
username_secrets = ["PostgreSQL-Admin-Username", "postgres-admin-username", "korenetprog-username"]
username = None
for secret_name in username_secrets:
    result = subprocess.run([
        "az", "keyvault", "secret", "show",
        "--vault-name", "koreconfigsa",
        "-n", secret_name,
        "--query", "value", "-o", "tsv"
    ], capture_output=True, text=True)
    if result.returncode == 0 and result.stdout.strip():
        print(f"Found username in secret: {secret_name}")
        username = result.stdout.strip()
        break

# Get the full connection string and parse it differently
print("\nParsing connection string for credentials...")
result = subprocess.run([
    "az", "keyvault", "secret", "show",
    "--vault-name", "koreconfigsa",
    "-n", "FabricDb-ConnectionString",
    "--query", "value", "-o", "tsv"
], capture_output=True, text=True, check=True)

conn_string = result.stdout.strip()
print(f"Connection string format: {conn_string[:50]}...")

# Parse different connection string formats
if "Host=" in conn_string:
    # Npgsql format: Host=xxx;Database=xxx;Username=xxx;Password=xxx
    parts = {}
    for part in conn_string.split(";"):
        if "=" in part:
            key, value = part.split("=", 1)
            parts[key.strip()] = value.strip()
    username = parts.get("Username") or parts.get("User Id")
    password = parts.get("Password")
    database = parts.get("Database")
elif "postgresql://" in conn_string:
    # URI format: postgresql://user:pass@host:port/database
    import urllib.parse
    parsed = urllib.parse.urlparse(conn_string)
    username = parsed.username
    password = parsed.password
    database = parsed.path.lstrip("/")

print(f"Username: {username}")
print(f"Database: {database}")

# Now connect to the flexible server
if fqdn and username and password:
    print(f"\nConnecting to {fqdn}...")
    
    import psycopg2
    
    try:
        conn = psycopg2.connect(
            host=fqdn,
            database=database or "korenet_fabric",
            user=username,
            password=password,
            port=5432,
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
        
        cursor.close()
        conn.close()
        print("\n=== Migration Complete ===")
        
    except Exception as e:
        print(f"Connection error: {e}")
else:
    print("Missing credentials - cannot connect")
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
