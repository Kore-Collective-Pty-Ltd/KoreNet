"""
Final secret patches for korenet-umbrella:
1. Adds 4 missing keys to korenet-secrets
2. Creates jpm-genesis-secrets
"""

import base64
import json
import subprocess

AZ = ["cmd", "/c", "az"]
KUBECTL = ["kubectl"]
NAMESPACE = "korenet-umbrella"
KV = "koreconfigsa"


def b64(val):
    return base64.b64encode(val.encode()).decode()


def get_kv(name, fallback=""):
    r = subprocess.run(
        AZ
        + [
            "keyvault",
            "secret",
            "show",
            "--vault-name",
            KV,
            "--name",
            name,
            "--query",
            "value",
            "-o",
            "tsv",
        ],
        capture_output=True,
        text=True,
    )
    if r.returncode != 0 or not r.stdout.strip():
        print(f"  WARN: KV key '{name}' not found, using fallback")
        return fallback
    return r.stdout.strip()


def get_k8s_b64(key):
    r = subprocess.run(
        KUBECTL
        + [
            "get",
            "secret",
            "korenet-secrets",
            "-n",
            NAMESPACE,
            "-o",
            f"jsonpath={{.data.{key}}}",
        ],
        capture_output=True,
        text=True,
    )
    return r.stdout.strip()


def patch_secret(secret_name, data, namespace=NAMESPACE):
    patch = json.dumps({"data": data})
    r = subprocess.run(
        KUBECTL
        + [
            "patch",
            "secret",
            secret_name,
            "-n",
            namespace,
            "--type=merge",
            "-p",
            patch,
        ],
        capture_output=True,
        text=True,
    )
    print(f"  patch {secret_name}: {r.stdout.strip() or r.stderr.strip()}")
    return r.returncode


def create_secret(secret_name, data, namespace=NAMESPACE):
    # Build --from-literal args
    args = []
    for k, v in data.items():
        args += [f"--from-literal={k}={v}"]
    r = subprocess.run(
        KUBECTL + ["create", "secret", "generic", secret_name, "-n", namespace] + args,
        capture_output=True,
        text=True,
    )
    if "already exists" in r.stderr:
        print(f"  {secret_name} already exists, patching instead...")
        return patch_secret(
            secret_name, {k: b64(v) for k, v in data.items()}, namespace
        )
    print(f"  create {secret_name}: {r.stdout.strip() or r.stderr.strip()}")
    return r.returncode


print("=== Step 1: Fetch missing values from KV ===")
appinsights = get_kv("ApplicationInsights-ConnectionString")
storage = get_kv("Azure-Blob-ConnectionString")
sp_creds_raw = get_kv("azure-sp-credentials", "{}")

# parse azure-sp-credentials (may be JSON or plain secret)
try:
    sp_creds = json.loads(sp_creds_raw)
    client_secret = (
        sp_creds.get("clientSecret") or sp_creds.get("password") or sp_creds_raw
    )
except Exception:
    client_secret = sp_creds_raw  # use raw if not JSON

# servicebus from existing k8s secret (b64-encoded)
sb_b64 = get_k8s_b64("servicebus-connection-string")

print("\n=== Step 2: Patch korenet-secrets with 4 missing keys ===")
patch_data = {
    "ConnectionStrings__ServiceBus": sb_b64,  # already b64
    "azure-client-secret": b64(client_secret),
    "storage-connection-string": b64(storage),
    "appinsights-connection-string": b64(appinsights),
}
patch_secret("korenet-secrets", patch_data)

print("\n=== Step 3: Create jpm-genesis-secrets ===")
jpm_acct = get_kv("JPM-ACCOUNT-NUMBER", "001234567890")
jpm_route = get_kv("JPM-ROUTING-NUMBER", "021000021")
jpm_swift = get_kv("JPM-SWIFT-CODE", "CHASUS33")
jpm_name = get_kv("JPM-ACCOUNT-NAME", "Kore Collective")
jpm_api = get_kv("JWT-API-KEY", "jpm-pending-config")

jpm_data = {
    "account-number": jpm_acct,
    "routing-number": jpm_route,
    "swift-code": jpm_swift,
    "account-name": jpm_name,
    "api-key": jpm_api,
}
create_secret("jpm-genesis-secrets", jpm_data)

print("\n=== Done ===")
