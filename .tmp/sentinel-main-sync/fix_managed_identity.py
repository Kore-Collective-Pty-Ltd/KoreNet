"""
Patches azure-managed-identity-client-id in korenet-secrets (korenet-umbrella namespace)
with the AKS kubelet user-assigned managed identity client ID.
Also writes the value to Key Vault for future patch_korenet_secrets.py runs.
"""
import subprocess, base64, json

AZ = ["cmd", "/c", "az"]
KUBECTL = ["kubectl"]

CLIENT_ID = "b167a4b0-268b-4c57-bdd2-12f626a16cb0"
SECRET_NAME = "korenet-secrets"
NAMESPACE = "korenet-umbrella"
KEY = "azure-managed-identity-client-id"
KV_NAME = "koreconfigsa"

# 1. Write to Key Vault so future patch runs pick it up
print(f"[1] Writing {KEY} to Key Vault {KV_NAME}...")
r = subprocess.run(
    AZ + ["keyvault", "secret", "set",
          "--vault-name", KV_NAME,
          "--name", KEY,
          "--value", CLIENT_ID,
          "-o", "tsv"],
    capture_output=True, text=True
)
if r.returncode == 0:
    print(f"    KV: OK (version hash: {r.stdout.strip()})")
else:
    print(f"    KV WARNING (non-fatal): {r.stderr.strip()}")

# 2. Patch the k8s secret directly
print(f"\n[2] Patching k8s secret {SECRET_NAME} in namespace {NAMESPACE}...")
val_b64 = base64.b64encode(CLIENT_ID.encode()).decode()
patch = json.dumps({"data": {KEY: val_b64}})

r = subprocess.run(
    KUBECTL + ["patch", "secret", SECRET_NAME,
               "-n", NAMESPACE,
               "--type=merge",
               "-p", patch],
    capture_output=True, text=True
)
print(f"    {r.stdout.strip() or r.stderr.strip()}")
print(f"    Exit: {r.returncode}")

if r.returncode == 0:
    print(f"\n[OK] {KEY} = {CLIENT_ID}")
else:
    print(f"\n[FAIL] Check kubectl context and namespace.")
