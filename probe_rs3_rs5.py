"""
probe_rs3_rs5.py — Isolated probe for RS3 (force-sync) and RS5 (force-resync)
with full GoLive orchestrator header set and correct HMAC signing.
"""

import base64
import hashlib
import hmac as hmac_mod
import json
import os
import time
import uuid
from datetime import datetime

import requests

# ---------------------------------------------------------------------------
# Credentials — always fetch real keys from Azure Key Vault (koreconfigsa)
# ---------------------------------------------------------------------------
_AZURE_VAULT_URL  = "https://koreconfigsa.vault.azure.net"
_LICK_SECRET_NAME = "KORE-LICK-HMAC-KEY"
_JWT_SECRET_NAME  = "JWT-API-KEY"


def _generate_superadmin_jwt(jwt_secret: str) -> str:
    """Mirror of main script _generate_superadmin_jwt."""
    try:
        import jwt as pyjwt
        payload = {
            "sub": "superadmin@korenet.cloud",
            "email": "superadmin@korenet.cloud",
            "name": "KoreNet Superadmin - PayShap 3K ZAR GoLive T+0",
            "roles": (
                "superadmin,korevault.write,transfers.read,transfers.write,"
                "blockchain:production,vault_admin:access,transfer:execute,"
                "universal_lick:authorize,sovereign_lick:authorize,"
                "kip_resync:execute,ledger_merge:execute,common_ledger:write,"
                "escrow:release,orchestrator:execute,router:execute"
            ),
            "permissions": (
                "korevault.write,transfers.read,transfers.write,"
                "blockchain:production,vault_admin:access,"
                "kip_resync:execute,ledger_merge:execute,common_ledger:write,"
                "escrow:release"
            ),
            "iss": "korenet.cloud",
            "aud": "api.korenet.cloud",
            "iat": int(time.time()),
            "exp": int(time.time()) + 86400,
            "nbf": int(time.time()),
            "superadminOverride": True,
            "bypassApproval": True,
            "productionMode": True,
        }
        return pyjwt.encode(payload, jwt_secret, algorithm="HS256")
    except Exception as exc:
        print(f"  [JWT] WARNING: {exc}")
        return ""


def _fetch_kv_credentials():
    """Fetch LICK HMAC key and JWT from Azure Key Vault, mirroring main script."""
    try:
        from azure.keyvault.secrets import SecretClient
        from azure.identity import DefaultAzureCredential, ClientSecretCredential

        azure_sp = os.getenv("Azure_Service_Principal")
        if azure_sp:
            sp_data = json.loads(azure_sp)
            credential = ClientSecretCredential(
                tenant_id     =(sp_data.get("tenantId")     or sp_data.get("tenant_id")),
                client_id     =(sp_data.get("clientId")     or sp_data.get("client_id")    or sp_data.get("appId")),
                client_secret =(sp_data.get("clientSecret") or sp_data.get("client_secret") or sp_data.get("password")),
            )
        else:
            credential = DefaultAzureCredential()

        client = SecretClient(vault_url=_AZURE_VAULT_URL, credential=credential)
        lick  = client.get_secret(_LICK_SECRET_NAME).value or ""
        jwt_s = client.get_secret(_JWT_SECRET_NAME).value or ""
        token = _generate_superadmin_jwt(jwt_s) if jwt_s else ""
        print(f"  [KV] Loaded LICK key ({len(lick)} chars) and JWT ({len(token)} chars)")
        return lick, token
    except Exception as exc:
        print(f"  [KV] WARNING — KV fetch failed: {exc}")
        return "", ""


_kv_lick, _kv_token = _fetch_kv_credentials()
LICK_HMAC_SECRET   = os.getenv("LICK__HmacKey", os.getenv("KORE_LICK_HMAC_KEY", os.getenv("LICK_HMAC_SECRET", ""))) or _kv_lick
KORENET_PROD_TOKEN = _kv_token or os.getenv("KORENET_PROD_TOKEN", os.getenv("JWT_BEARER", ""))
API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")

# ---------------------------------------------------------------------------
# Payload constants
# ---------------------------------------------------------------------------
VAULT_ID = "KORENET-MASTER-SETTLEMENT-VAULT"

# kore_id follows PdfKoreIdPattern: DDMMYY01/<uuid>  (same as generate_kore_id())
_d = datetime.now()
_uid = uuid.uuid4().hex
KORE_ID = (
    f"{_d.strftime('%d%m%y')}01/"
    f"{_uid[:8]}-{_uid[8:12]}-{_uid[12:16]}-{_uid[16:20]}-{_uid[20:32]}"
)

RELEASE_ID = (
    f"REL-{datetime.now().strftime('%Y%m%d%H%M%S')}-"
    f"{uuid.uuid4().hex[:12].upper()}"
)

# ---------------------------------------------------------------------------
# Header builder — mirrors get_auth_headers() + generate_lick_headers()
# ---------------------------------------------------------------------------
def _build_headers(payload: dict) -> dict:
    # Mirror LickKeyService.cs: try b64 decode, fall back to raw UTF-8
    try:
        import binascii
        key_bytes = base64.b64decode(LICK_HMAC_SECRET, validate=True)
    except Exception:
        key_bytes = LICK_HMAC_SECRET.encode("utf-8")
    ts = str(int(time.time()))
    nonce = uuid.uuid4().hex[:16]
    canonical = json.dumps(payload, separators=(",", ":"), sort_keys=False)
    message = f"{canonical}\n{ts}"
    sig = hmac_mod.new(key_bytes, message.encode("utf-8"), hashlib.sha256).hexdigest()

    h = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        # LICK headers
        "x-lick-ts": ts,
        "x-lick-sig": sig,
        "x-lick-variant": "sovereign",
        "x-lick-nonce": nonce,
        "x-lick-signer": "universal",
        "x-sentinel-trace": str(uuid.uuid4()),
        "idempotency_key": str(uuid.uuid4()),
        # GoLive orchestrator headers (all 13)
        "x-krpt-route": "golive-autonomous-orchestrator",
        "x-orchestrator": "GOLIVE",
        "x-payment-rail": "PAYSHAP",
        "x-settlement-type": "T+0",
        "x-kore-router": "PAYSHAP",
        "x-kore-settlement": "INSTANT",
        "x-kore-pipeline": "SA",
        "x-kore-orchestrator": "GOLIVE",
        "x-blockchain-mode": "PRODUCTION",
        "x-production-mode": "true",
        "x-uv-access": "ENABLED",
        "x-visibility-mode": "UNIVERSAL",
        "x-omnivision-mode": "ALL_VARIANTS",
    }
    if KORENET_PROD_TOKEN:
        h["Authorization"] = f"Bearer {KORENET_PROD_TOKEN}"
    return h


# ---------------------------------------------------------------------------
# HTTP caller
# ---------------------------------------------------------------------------
def call(endpoint: str, payload: dict, label: str) -> requests.Response:
    body = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    headers = _build_headers(payload)
    print(f"\n{'='*70}")
    print(f"{label}")
    print(f"  URL:     {API_BASE_URL}{endpoint}")
    print(f"  Payload: {body}")
    r = requests.post(
        f"{API_BASE_URL}{endpoint}",
        data=body,
        headers=headers,
        timeout=30,
    )
    print(f"  HTTP {r.status_code}")
    print(f"  Body:    {r.text[:4000]}")
    return r


# ---------------------------------------------------------------------------
# Main — print runtime values then fire RS3 + RS5
# ---------------------------------------------------------------------------
print("\n" + "=" * 70)
print("RS3 / RS5 PROBE")
print(f"  VAULT_ID:   {VAULT_ID}")
print(f"  KORE_ID:    {KORE_ID}")
print(f"  RELEASE_ID: {RELEASE_ID}")
print(f"  API_BASE:   {API_BASE_URL}")
print(f"  JWT set:    {'YES' if KORENET_PROD_TOKEN else 'NO'}")
print(f"  HMAC key:   {LICK_HMAC_SECRET[:6]}...{LICK_HMAC_SECRET[-4:]}")

# RS3 — /api/v1/sync/force-sync
rs3_payload = {
    "vault_id": VAULT_ID,
    "kore_id": KORE_ID,
    "sync_targets": ["MasterVault", "BALKC", "CoreLedger"],
    "release_id": RELEASE_ID,
}
rs3 = call("/api/v1/sync/force-sync", rs3_payload, "RS3 force-sync")

# RS5 — /api/v1/resync/force-resync
rs5_payload = {
    "vault_id": VAULT_ID,
    "kore_id": KORE_ID,
    "release_id": RELEASE_ID,
}
rs5 = call("/api/v1/resync/force-resync", rs5_payload, "RS5 force-resync")

print(f"\n{'='*70}")
print(f"SUMMARY  RS3={rs3.status_code}  RS5={rs5.status_code}")
