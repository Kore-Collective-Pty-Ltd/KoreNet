import os
import subprocess, base64, json

NAMESPACE = "korenet-umbrella"
SECRET    = "korenet-secrets"
MGMT_ID   = "b167a4b0-268b-4c57-bdd2-12f626a16cb0"

# W26 credential scrub: this script patches the LIVE korenet-secrets cluster
# secret — credentials must come from env / Key Vault, never literals.
# Fail closed when unset.
_SQL_CONN = os.environ.get("KORENET_SQL_CONNECTION_STRING") or os.environ.get("FABRIC_SQL_CONNECTION_STRING")
if not _SQL_CONN:
    raise RuntimeError(
        "KORENET_SQL_CONNECTION_STRING env var is required (full ADO conn string "
        "including credentials) — no hardcoded connection string fallback (W26)."
    )
SQL_CONN = _SQL_CONN
JWT_VAL = os.environ.get("KORENET_JWT_SECRET")
if not JWT_VAL:
    raise RuntimeError(
        "KORENET_JWT_SECRET env var is required — no hardcoded JWT secret fallback (W26)."
    )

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
