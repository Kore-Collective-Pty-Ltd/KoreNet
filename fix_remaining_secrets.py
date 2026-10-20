# RETIRED (PostgreSQL): pre-consolidation tool. KoreNetProd (Azure SQL) is authoritative.
raise RuntimeError("RETIRED: PostgreSQL-era tool - KoreNetProd (Azure SQL) is authoritative; this script is provenance only and cannot run.")
import subprocess, base64, json

NAMESPACE = "korenet-umbrella"
SECRET    = "korenet-secrets"
MGMT_ID   = "b167a4b0-268b-4c57-bdd2-12f626a16cb0"
SQL_CONN  = "Host=korenetprog.postgres.database.azure.com;Port=5432;Database=korenet_fabric;Username=bryanadmin;Password=eeff8dc33d52419de3042ea74f39a6d390a5acfe427ffa8f6946b0b376f80df6"
JWT_VAL   = "korenet-JWT-Secret-Key-2024-Production-Grade"

def b64(val):
    return base64.b64encode(val.encode()).decode()

patch_data = {
    "data": {
        "azure-managed-identity-client-id": b64(MGMT_ID),
        "azure-client-id":                  b64(MGMT_ID),
        "jwt-key":                           b64(JWT_VAL),
        "sql-connection-string":             b64(SQL_CONN),
    }
}

result = subprocess.run(
    ["kubectl", "patch", "secret", SECRET, "-n", NAMESPACE, "--type=merge", "-p", json.dumps(patch_data)],
    capture_output=True, text=True
)
print(result.stdout, result.stderr)
print("Exit:", result.returncode)
