#!/usr/bin/env python3
"""Patch korenet-secrets in korenet-umbrella with all missing keys."""
import subprocess, base64, json, sys

def b64(s): return base64.b64encode(s.encode()).decode()

AZ      = ["cmd", "/c", "az"]
KUBECTL = ["kubectl"]

def get_kv(name):
    r = subprocess.run(AZ+["keyvault","secret","show","--vault-name","koreconfigsa","--name",name,"--query","value","-o","tsv"], capture_output=True, text=True)
    if r.returncode != 0:
        print(f"WARN: KV key {name} not found, using empty string")
        return ""
    return r.stdout.strip()

def get_k8s(key, ns="korenet-umbrella", secret="korenet-secrets"):
    r = subprocess.run(KUBECTL+["get","secret",secret,"-n",ns,"-o",f"jsonpath={{.data.{key}}}"], capture_output=True, text=True)
    if r.returncode != 0 or not r.stdout.strip():
        print(f"WARN: k8s key {key} not found")
        return ""
    return r.stdout.strip()  # already base64

# Existing cluster values (already base64)
hmac = get_k8s("UNIVERSAL_LICK_HMAC_KEY")
db   = get_k8s("database-connection-string")
sb   = get_k8s("azure-servicebus-connection-string")
jwt  = get_k8s("jwt-secret")

# KV values (plaintext → base64)
cc_tok   = b64(get_kv("KORENET-ELEVATED-AUTH-TOKEN"))
jpm_acct = b64(get_kv("JPM-ACCOUNT-NUMBER"))
jpm_rte  = b64(get_kv("JPM-ROUTING-NUMBER"))
jpm_sw   = b64(get_kv("JPM-SWIFT-CODE"))
jpm_nm   = b64(get_kv("JPM-ACCOUNT-NAME"))

# Fixed values
tid = b64("c44685be-fd01-4433-a3b6-c46d3e11b82c")

patch = {
    "data": {
        "lick-secret-key":               hmac,
        "KORE_LICK_HMAC_KEY":            hmac,
        "LEDGER_DB_CONNECTION_STRING":    db,
        "SOVEREIGN_DB_CONNECTION_STRING": db,
        "postgres-connection-string":     db,
        "ConnectionStrings__FabricDb":   db,
        "servicebus-connection-string":   sb,
        "JWT__SecretKey":                 jwt,
        "JWT-API-KEY":                    jwt,
        "controlcenter-auth-token":       cc_tok,
        "azure-tenant-id":                tid,
        "JPM-ACCOUNT-NUMBER":             jpm_acct,
        "JPM-ROUTING-NUMBER":             jpm_rte,
        "JPM-SWIFT-CODE":                 jpm_sw,
        "JPM-ACCOUNT-NAME":               jpm_nm,
    }
}

patch_json = json.dumps(patch)
print(f"Patching {len(patch['data'])} keys...")
r = subprocess.run(
    KUBECTL+["patch","secret","korenet-secrets","-n","korenet-umbrella","-p",patch_json],
    capture_output=True, text=True
)
print(r.stdout.strip() or r.stderr.strip())
print(f"Exit: {r.returncode}")
