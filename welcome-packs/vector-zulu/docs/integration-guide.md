# Vector Zulu — Integration Guide

**Kore Collective (Pty) Ltd** · Registration: 2020/118214/07
**Classification:** SOVEREIGN · INSTITUTIONAL GRADE · LICK-SIGNED · FAIL-CLOSED
**Version:** 7.7.7

This guide covers the complete integration path for the **Vector Zulu** sovereign
institutional tenant. Every operation must pass triple-layered authentication
(mTLS + OAuth 2.0 + JWT) and LICK signing. All operations are fail-closed.

---

## Contents

1. [Prerequisites](#1-prerequisites)
2. [Initial Setup](#2-initial-setup)
3. [Authentication Flow](#3-authentication-flow)
4. [LICK Signature Protocol](#4-lick-signature-protocol)
5. [Python Integration](#5-python-integration)
6. [.NET / C# Integration](#6-net--c-integration)
7. [Testing & Validation](#7-testing--validation)
8. [KoreChain Anchoring](#8-korechain-anchoring)
9. [Error Handling](#9-error-handling)
10. [Certificate Renewal](#10-certificate-renewal)

---

## 1. Prerequisites

| Requirement | Minimum Version | Notes |
|---|---|---|
| Python | 3.9+ | For `vz_mtls_client.py` and `pair_vector_zulu_vault.py` |
| `requests` | 2.28+ | `pip install requests` |
| `PyJWT` | 2.6+ | `pip install PyJWT` |
| OpenSSL | 1.1.1+ | Certificate operations |
| `az` CLI | 2.50+ | Azure Key Vault secret retrieval |
| PowerShell | 7.0+ | For `.ps1` provisioning scripts |
| curl | 7.58+ | cURL examples throughout this guide |

Azure access required:
- `koreconfigsa` Key Vault — secrets (JWT, LICK key, client secret)
- `korenet-kv` Key Vault — certificates and PFX passphrase

---

## 2. Initial Setup

### Step 1 — Provision secrets into Azure Key Vault

Run once per environment or tenant rotation:

```powershell
# Provisions client secret + JWT bearer token into koreconfigsa
pwsh -File scripts/provision_vector_zulu_secrets.ps1
```

### Step 2 — Issue mTLS client certificate

Run once or on certificate expiry (annually):

```powershell
# Signs a new 4096-bit RSA cert under KoreNet Issuing CA G1
# Stores PFX passphrase in koreconfigsa and korenet-kv
pwsh -File scripts/issue_vector_zulu_mtls_cert.ps1
```

Certificate files are written to `certificates/`.

### Step 3 — Source environment variables

```bash
# Bash / Linux / macOS
source CREDENTIALS.env

# PowerShell (Windows)
# Run provision_vector_zulu_secrets.ps1 which prints export lines,
# or manually set:
$env:VECTOR_ZULU_CERT     = "certificates/vector-zulu-client.crt"
$env:VECTOR_ZULU_KEY      = "certificates/vector-zulu-client.key"
$env:VECTOR_ZULU_CA       = "certificates/korenet-issuing-ca.crt"
$env:VECTOR_ZULU_JWT      = az keyvault secret show --vault-name koreconfigsa --name portal-vector-zulu-jwt-bearer-token --query value -o tsv
$env:VECTOR_ZULU_LICK_KEY = az keyvault secret show --vault-name koreconfigsa --name KORE-LICK-HMAC-KEY --query value -o tsv
```

### Step 4 — Create and pair vaults

```bash
cd welcome-packs/vector-zulu/
python scripts/pair_vector_zulu_vault.py
```

This creates all three sovereign institutional vaults (USD 50B / USDT 25B / BTC 5,000)
and pairs them with their custody settlement accounts.

### Step 5 — Verify connectivity

```bash
python tools/vz_mtls_client.py health
```

Expected output:
```json
{
  "status": "healthy",
  "version": "7.7.7",
  "korechain": "connected",
  "sentinel": "active",
  "rails": "vector.korenet.cloud"
}
```

---

## 3. Authentication Flow

Every request to the Vector Zulu rails surface must pass **all three** layers.
Any layer failure returns `401` — fail-closed.

```
Client Request
     │
     ▼
┌─────────────────────────────┐
│  Layer 1: mTLS              │  ← Client cert signed by KoreNet Issuing CA G1
│  CN: vector.korenet.cloud   │    4096-bit RSA, AES-256 mutual auth
└─────────────┬───────────────┘
              │ PASS
              ▼
┌─────────────────────────────┐
│  Layer 2: OAuth 2.0 / JWT   │  ← Bearer token, HS256, tenant:vector-zulu
│  Roles: superadmin + 8      │    exp=365d, aud=api.korenet.cloud
└─────────────┬───────────────┘
              │ PASS
              ▼
┌─────────────────────────────┐
│  Layer 3: LICK Signature    │  ← HMAC-SHA256, 5-min freshness, nonce replay
│  Signer: vector-zulu        │    protection, base64-encoded key from AKV
└─────────────┬───────────────┘
              │ ALL PASS
              ▼
       Request Processed
```

### 3.1 Obtain OAuth access token

```bash
curl -X POST "$VECTOR_ZULU_TOKEN_URL" \
  --cert "$VECTOR_ZULU_CERT" --key "$VECTOR_ZULU_KEY" --cacert "$VECTOR_ZULU_CA" \
  -u "$VECTOR_ZULU_CLIENT_ID:$VECTOR_ZULU_CLIENT_SECRET" \
  -d "grant_type=client_credentials&scope=rails:read rails:write vault:admin admin:full"
```

The returned `access_token` can be used as an alternative to the pre-issued JWT.
Access tokens expire in 3600 seconds (1 hour). The pre-issued `VECTOR_ZULU_JWT`
expires in 365 days — use it for automation; use OAuth tokens for user-facing flows.

---

## 4. LICK Signature Protocol

LICK (Layered Integrity Cryptographic Keying) is required on **all mutating requests**.
Read-only (GET) endpoints do not require LICK signing but still require mTLS + JWT.

### 4.1 Canonical signature (recommended)

```
signatureInput = canonicalJSON(payload) + "\n" + unixTimestamp
signature      = hex( HMAC-SHA256( base64Decode(lickKey), UTF8(signatureInput) ) )
```

### 4.2 Required LICK headers

```
x-lick-ts      : <unix timestamp seconds>
x-lick-sig     : <hex signature>
x-lick-nonce   : <UUID v4 — unique per request>
x-lick-signer  : vector-zulu
x-sentinel-trace: <UUID v4 — Sentinel audit trail>
Idempotency-Key : <UUID v4 — prevent duplicate transactions>
X-Tenant-Id    : vector-zulu
```

### 4.3 Python helper

```python
import base64, hashlib, hmac, json, time, uuid

LICK_KEY_B64 = os.environ["VECTOR_ZULU_LICK_KEY"]

def lick_sign(payload_json: str, timestamp: int) -> str:
    key = base64.b64decode(LICK_KEY_B64)
    msg = f"{payload_json}\n{timestamp}"
    return hmac.new(key, msg.encode(), hashlib.sha256).hexdigest()

def lick_headers(payload_json: str) -> dict:
    ts = int(time.time())
    return {
        "Content-Type":     "application/json",
        "Authorization":    f"Bearer {os.environ['VECTOR_ZULU_JWT']}",
        "x-lick-ts":        str(ts),
        "x-lick-sig":       lick_sign(payload_json, ts),
        "x-lick-nonce":     str(uuid.uuid4()),
        "x-lick-signer":    "vector-zulu",
        "x-sentinel-trace": str(uuid.uuid4()),
        "Idempotency-Key":  str(uuid.uuid4()),
        "X-Tenant-Id":      "vector-zulu",
    }
```

### 4.4 Automated signing via client tool

```bash
# The client tool handles all signing automatically
python tools/vz_mtls_client.py vault transfer \
  --from VZ-USD-VAULT --to TARGET-VAULT \
  --amount 5000000 --currency USD
```

---

## 5. Python Integration

### 5.1 Session setup

```python
import os, requests

session = requests.Session()
session.cert = (
    os.environ["VECTOR_ZULU_CERT"],
    os.environ["VECTOR_ZULU_KEY"],
)
session.verify = os.environ["VECTOR_ZULU_CA"]
session.headers.update({
    "Authorization": f"Bearer {os.environ['VECTOR_ZULU_JWT']}",
    "X-Tenant-Id": "vector-zulu",
})
```

### 5.2 Vault balance check (read-only — no LICK required)

```python
resp = session.get(
    "https://vault.korenet.cloud/v1/vaults/VZ-USD-VAULT/balance",
    timeout=30,
)
resp.raise_for_status()
balance = resp.json()
print(f"USD vault balance: {balance['availableBalance']:,.2f}")
```

### 5.3 Treasury transfer (LICK-signed)

```python
import json, time, uuid, base64, hashlib, hmac as _hmac

LICK_KEY = base64.b64decode(os.environ["VECTOR_ZULU_LICK_KEY"])

def sign(payload_str: str) -> tuple[int, str]:
    ts = int(time.time())
    sig = _hmac.new(LICK_KEY, f"{payload_str}\n{ts}".encode(), hashlib.sha256).hexdigest()
    return ts, sig

payload = json.dumps({
    "fromVaultId": "VZ-USD-VAULT",
    "toVaultId":   "RECIPIENT-VAULT",
    "amount":      10_000_000.00,
    "currency":    "USD",
    "reference":   "Treasury disbursement",
    "signers":     ["vector-zulu"],
    "transferType": "TREASURY_TRANSFER",
}, separators=(",", ":"))

ts, sig = sign(payload)

resp = session.post(
    "https://api.korenet.cloud/api/transfer/treasury",
    data=payload,
    headers={
        **session.headers,
        "Content-Type":     "application/json",
        "x-lick-ts":        str(ts),
        "x-lick-sig":       sig,
        "x-lick-nonce":     str(uuid.uuid4()),
        "x-lick-signer":    "vector-zulu",
        "x-sentinel-trace": str(uuid.uuid4()),
        "Idempotency-Key":  str(uuid.uuid4()),
    },
    timeout=120,
)
resp.raise_for_status()
txn = resp.json()
print(f"Transfer settled: {txn['transferId']}  anchor={txn['koreChainAnchorHash']}")
```

---

## 6. .NET / C# Integration

### 6.1 HttpClient with mTLS

```csharp
using System.Security.Cryptography.X509Certificates;
using System.Net.Http;

// Load PFX from filesystem (or Azure Key Vault)
var cert = new X509Certificate2(
    Environment.GetEnvironmentVariable("VECTOR_ZULU_PFX"),
    Environment.GetEnvironmentVariable("VECTOR_ZULU_PFX_PASS")
);

var handler = new HttpClientHandler();
handler.ClientCertificates.Add(cert);
// Pin the KoreNet Issuing CA (optional but recommended)
handler.ServerCertificateCustomValidationCallback = (msg, cert2, chain, err) =>
    cert2?.Issuer.Contains("KoreNet Issuing CA G1") == true || err == System.Net.Security.SslPolicyErrors.None;

using var client = new HttpClient(handler) { BaseAddress = new Uri("https://api.korenet.cloud") };
client.DefaultRequestHeaders.Add("Authorization", $"Bearer {Environment.GetEnvironmentVariable("VECTOR_ZULU_JWT")}");
client.DefaultRequestHeaders.Add("X-Tenant-Id", "vector-zulu");
```

### 6.2 LICK signing in C#

```csharp
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

string lickSign(string payloadJson, long timestamp)
{
    var keyBytes = Convert.FromBase64String(Environment.GetEnvironmentVariable("VECTOR_ZULU_LICK_KEY")!);
    var msg      = Encoding.UTF8.GetBytes($"{payloadJson}\n{timestamp}");
    using var hmac = new HMACSHA256(keyBytes);
    return Convert.ToHexString(hmac.ComputeHash(msg)).ToLower();
}

var payload = JsonSerializer.Serialize(new {
    fromVaultId  = "VZ-USD-VAULT",
    toVaultId    = "RECIPIENT-VAULT",
    amount       = 10_000_000.00,
    currency     = "USD",
    reference    = "Treasury disbursement",
    signers      = new[] { "vector-zulu" },
    transferType = "TREASURY_TRANSFER",
}, new JsonSerializerOptions { WriteIndented = false });

var ts  = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
var sig = lickSign(payload, ts);

var request = new HttpRequestMessage(HttpMethod.Post, "/api/transfer/treasury")
{
    Content = new StringContent(payload, Encoding.UTF8, "application/json")
};
request.Headers.Add("x-lick-ts",        ts.ToString());
request.Headers.Add("x-lick-sig",       sig);
request.Headers.Add("x-lick-nonce",     Guid.NewGuid().ToString());
request.Headers.Add("x-lick-signer",    "vector-zulu");
request.Headers.Add("x-sentinel-trace", Guid.NewGuid().ToString());
request.Headers.Add("Idempotency-Key",  Guid.NewGuid().ToString());

var response = await client.SendAsync(request);
response.EnsureSuccessStatusCode();
```

---

## 7. Testing & Validation

### 7.1 Health check (no LICK required)

```bash
curl --cert "$VECTOR_ZULU_CERT" --key "$VECTOR_ZULU_KEY" --cacert "$VECTOR_ZULU_CA" \
  -H "Authorization: Bearer $VECTOR_ZULU_JWT" \
  "https://api.korenet.cloud/api/v1/health"
```

### 7.2 Vault list

```bash
python tools/vz_mtls_client.py vault list
```

### 7.3 Verify vault balances

```bash
python tools/vz_mtls_client.py vault balance --id VZ-USD-VAULT
python tools/vz_mtls_client.py vault balance --id VZ-USDT-VAULT
python tools/vz_mtls_client.py vault balance --id VZ-BTC-VAULT
```

### 7.4 LICK signature test

```bash
python tools/vz_mtls_client.py lick-sign \
  --payload '{"test":"vector-zulu-integration"}' \
  --variant canonical
```

### 7.5 Oracle sanctions check (integration smoke test)

```bash
python tools/vz_mtls_client.py oracle sanctions \
  --entity "Vector Zulu Test Entity" --jurisdiction GLOBAL
```

---

## 8. KoreChain Anchoring

Every mutating operation returns a `koreChainAnchorHash`. This is the SHA-256
hash of the transaction payload anchored to KoreChain (ChainID 7777).

### Verify a KoreChain anchor

```bash
curl --cert "$VECTOR_ZULU_CERT" --key "$VECTOR_ZULU_KEY" --cacert "$VECTOR_ZULU_CA" \
  -H "Authorization: Bearer $VECTOR_ZULU_JWT" \
  "https://korechain.korenet.cloud/api/v1/anchor/<koreChainAnchorHash>"
```

### Live contract addresses (KoreChain 7777)

| Contract | Address |
|---|---|
| MonetaryLayerV2 | `0x95401dc811bb5740090279Ba06cfA8fcF6113778` |
| KoreStableV2 | `0x851356ae760d987E095750cCeb3bC6014560891C` |
| KoreSovereignV2 | `0xf5059a5D33d5853360D16C683c16e67980206f36` |

---

## 9. Error Handling

| HTTP Code | Error Code | Meaning | Resolution |
|---|---|---|---|
| 401 | `mtls_required` | mTLS cert missing or CN mismatch | Verify `VECTOR_ZULU_CERT`/`KEY` paths |
| 401 | `token_expired` | JWT expired | Refresh via OAuth or re-issue JWT |
| 401 | `lick_signature_invalid` | HMAC mismatch | Verify `VECTOR_ZULU_LICK_KEY` in AKV |
| 401 | `lick_timestamp_expired` | Clock drift > 5 min | Sync system time |
| 401 | `lick_nonce_replay` | Duplicate nonce | Always generate fresh UUID v4 |
| 403 | `insufficient_scope` | JWT scope missing | Re-issue with correct scopes |
| 403 | `multisig_required` | 2-of-4 threshold not met | Collect signatory approvals |
| 409 | `idempotency_conflict` | Duplicate `Idempotency-Key` | Use new UUID v4 for retries |
| 429 | `rate_limited` | > 100 req/min | Exponential back-off |
| 503 | `sentinel_frozen` | Tier-A freeze active | 4-signatory quorum to unfreeze |

All errors return JSON:
```json
{
  "error": "<error_code>",
  "message": "<human readable>",
  "correlationId": "<uuid>",
  "sentinelTrace": "<uuid>"
}
```

---

## 10. Certificate Renewal

Certificates expire annually (May 1, 2027). Renew at least 30 days before expiry.

### Check expiry

```bash
openssl x509 -in certificates/vector-zulu-client.crt -noout -dates
```

### Renew using the CSR template

```bash
# Generate a new CSR using the template
openssl req -new -newkey rsa:4096 -sha256 \
  -config templates/csr-renewal.cnf \
  -keyout certificates/vector-zulu-client-new.key \
  -out certificates/vector-zulu-client-new.csr

# Or re-run the full provisioning script (preferred — handles AKV upload):
pwsh -File scripts/issue_vector_zulu_mtls_cert.ps1
```

---

*Kore Collective (Pty) Ltd · 2020/118214/07 · KoreNet Omega Ultra Sovereign Edition v7.7.7*
*Digitally signed by: BW Maiden, Governor, Kore Society Sovereign DAO Cooperative, General Benjii*
