# Vector Zulu — Complete Credentials, Portal Links & LICK Signing Instructions

**Kore Collective (Pty) Ltd** · Registration: 2020/118214/07
**Classification:** SOVEREIGN · INSTITUTIONAL GRADE · LICK-SIGNED · FAIL-CLOSED
**Issued:** May 1, 2026 · **Expires:** May 1, 2027 · **Version:** 7.7.7

---

## 1. Tenant Identity

| Field | Value |
|---|---|
| Tenant ID | `vector-zulu` |
| Display Name | Vector Zulu |
| Subdomain | `vector.korenet.cloud` |
| Admin Level | **FULL ADMIN** |
| Sentinel Tier | **A** |
| Multi-Sig | 2-of-4 Signatories |
| Quorum Override | 4-Signatory (Maiden / Governor / Kore Society DAO / General Benjii) |

---

## 2. Portal Links & Service Endpoints

### 2.1 Core Portals

| Portal | URL |
|---|---|
| **KoreNet Main Portal** | `https://korenet.cloud` |
| **Vector Zulu Rails** | `https://vector.korenet.cloud` |
| **KoreNet API** | `https://api.korenet.cloud` |
| **KoreVault API** | `https://vault.korenet.cloud/v1` |
| **OAuth 2.0 / Auth** | `https://auth.korenet.cloud` |
| **Token URL** | `https://auth.korenet.cloud/oauth2/token` |
| **JWKS** | `https://auth.korenet.cloud/.well-known/jwks.json` |
| **OpenID Configuration** | `https://auth.korenet.cloud/.well-known/openid-configuration` |
| **Swagger / API Docs** | `https://api.korenet.cloud/swagger/v1/swagger.json` |
| **Admin Portal** | `https://admin.korenet.cloud` |
| **Hooks / Webhooks** | `https://hooks.korenet.cloud` |

### 2.2 Module-Specific API Endpoints

| Module | Base Path | Description |
|---|---|---|
| **Oracle** | `GET/POST /api/v1/oracle/*` | Entity enrichment, FX rates, sanctions screening |
| **Token Launch** | `POST /api/v1/tokens/*` | Token launch, mint, burn, multi-chain deploy |
| **Payment Mirror** | `POST /api/v1/payment-mirror/*` | Mint, settle, redeem, burn-sell lifecycle |
| **Stablecoin** | `GET/POST /api/v1/stablecoins/*` | USDT/USDC transfer, swap, bridge, mint/burn |
| **Vault** | `GET/POST /vaults/*` (via vault.korenet.cloud) | Vault CRUD, balance, transfer |
| **Transfer** | `POST /api/transfer/*` | Treasury, vault-to-vault, nostro, wire |
| **Settlement** | `POST /api/settlement/execute` | Settlement execution |
| **Escrow** | `POST /api/escrow/settlement/initiate` | Escrow settlement |
| **KIP** | `POST /api/kip/*` | KIP submission, approval, rejection |
| **Compliance** | `GET/POST /api/compliance/*` | AML/KYC, OFAC screening |

### 2.3 Infrastructure Portals

| Portal | URL |
|---|---|
| **Azure DevOps (KoreNet)** | `https://dev.azure.com/KoreNet` |
| **Azure Key Vault (Certs)** | `korenet-kv` (*.korenet.cloud / *.korenet.vip wildcards) |
| **Azure Key Vault (Secrets)** | `koreconfigsa` (API keys, JWT secrets, LICK keys) |
| **AKS Cluster** | `akskoreneet` |

---

## 3. Complete Secrets & Credentials

### 3.1 OAuth 2.0 Client Credentials

| Field | Value |
|---|---|
| Grant Type | `client_credentials` |
| Client ID | `vz_6cd7b8d0c8a74feee1c64e3774d3f664` |
| Client Secret | *Provisioned at build from Azure Key Vault `koreconfigsa`* |
| Audience | `https://api.korenet.cloud`, `https://vector.korenet.cloud`, `https://vault.korenet.cloud` |
| Scopes | `rails:read rails:write transfers:read transfers:write vault:read vault:write vault:admin ledger:read ledger:write sentinel:read sentinel:write sentinel:admin kip:submit kip:approve compliance:read compliance:write treasury:read treasury:write crypto:custody crypto:transfer blockchain:anchor blockchain:verify admin:full` |

### 3.2 JWT Bearer Token

| Field | Value |
|---|---|
| Algorithm | HS256 |
| Key ID | `korenet-rails-hs256-g1` |
| Issuer | `https://auth.korenet.cloud` |
| Audience | `https://api.korenet.cloud`, `https://vector.korenet.cloud` |
| Subject | `tenant:vector-zulu` |
| Validity | 365 days from issuance |
| HS256 Secret | Stored in Azure Key Vault `koreconfigsa` as `jwt-secret` |
| Roles | superadmin, vault_admin, transfer_admin, ledger_admin, sentinel_admin, kip_admin, compliance_admin, treasury_admin, crypto_admin |

### 3.3 mTLS Client Certificate

| Field | Value |
|---|---|
| Common Name | `vector.korenet.cloud` |
| Subject DN | `C=ZA, ST=Gauteng, L=Johannesburg, O=KoreNet Rails, OU=Vector Zulu, CN=vector.korenet.cloud, emailAddress=ops@vector.korenet.cloud` |
| Key Size | 4096-bit RSA |
| Valid From | May 1, 2026 |
| Valid Until | May 1, 2027 |
| SHA-256 Fingerprint | `AB:F5:E1:62:C4:E0:E6:48:87:48:CC:DC:C4:D6:E7:94:07:4C:39:87:DC:BD:D3:D2:E0:91:9A:33:00:0C:19:B0` |
| SHA-1 Fingerprint | `26:A0:E4:DC:B1:69:83:92:43:E8:94:52:9E:D5:E9:FD:A9:ED:58:73` |
| PFX Passphrase | *Provisioned at build from Azure Key Vault `korenet-kv` as `vector-zulu-client-pfx`* |
| Issuing CA | KoreNet Issuing CA G1 |
| CA SHA-256 | `ED:93:01:04:7B:09:47:C9:21:AA:AC:1D:C9:8F:08:66:A9:A8:12:CA:D0:24:7A:1A:20:25:33:C9:F5:20:8C:86` |

**Certificate bundle files** (in `certificates/`):

| File | Purpose |
|---|---|
| `vector-zulu-client.crt` | X.509 client certificate |
| `vector-zulu-client.key` | 4096-bit RSA private key |
| `vector-zulu-client.pem` | Concatenated cert + key (for `curl --cert`) |
| `vector-zulu-client.fullchain.pem` | Client + CA chain (for server-side validation) |
| `vector-zulu-client.pfx` | PKCS#12 bundle (.NET / Azure Key Vault / Windows) |
| `korenet-issuing-ca.crt` | KoreNet Issuing CA G1 (pin on client side) |

### 3.4 LICK Signing Key

| Field | Value |
|---|---|
| Algorithm | HMAC-SHA256 |
| Key Size | 256-bit |
| Key Vault | `koreconfigsa` |
| Secret Name | `KORE-LICK-HMAC-KEY` |
| Env Var | `KORE_LICK_HMAC_KEY` or `LICK_HMAC_SECRET` or `VECTOR_ZULU_LICK_KEY` |
| Encoding | Base64-encoded byte array |
| Signer ID | `vector-zulu` |

### 3.5 Authorized Signatories

| # | Signer | Role |
|---|---|---|
| 1 | General Benjii | Signatory |
| 2 | BW Maiden | Signatory / Governor |
| 3 | settlement.executor@korenet.vip | Settlement Executor |
| 4 | vector-zulu-admin@korenet.cloud | Tenant Admin |

### 3.6 Environment Variables

```bash
# Tenant
export VECTOR_ZULU_TENANT="vector-zulu"
export VECTOR_ZULU_SUBDOMAIN="vector.korenet.cloud"

# Endpoints
export VECTOR_ZULU_RAILS_URL="https://vector.korenet.cloud"
export VECTOR_ZULU_API_URL="https://api.korenet.cloud"
export VECTOR_ZULU_VAULT_URL="https://vault.korenet.cloud/v1"
export VECTOR_ZULU_OAUTH_URL="https://auth.korenet.cloud"
export VECTOR_ZULU_TOKEN_URL="https://auth.korenet.cloud/oauth2/token"

# OAuth 2.0
export VECTOR_ZULU_CLIENT_ID="vz_6cd7b8d0c8a74feee1c64e3774d3f664"
export VECTOR_ZULU_CLIENT_SECRET="<FROM_KEY_VAULT_koreconfigsa/VECTOR-ZULU-CLIENT-SECRET>"

# JWT
export VECTOR_ZULU_JWT="<FROM_KEY_VAULT_koreconfigsa/VECTOR-ZULU-JWT>"
export VECTOR_ZULU_JWT_SECRET="<FROM_KEY_VAULT_koreconfigsa/jwt-secret>"

# mTLS
export VECTOR_ZULU_CERT="certificates/vector-zulu-client.crt"
export VECTOR_ZULU_KEY="certificates/vector-zulu-client.key"
export VECTOR_ZULU_CA="certificates/korenet-issuing-ca.crt"
export VECTOR_ZULU_PFX="certificates/vector-zulu-client.pfx"
export VECTOR_ZULU_PFX_PASS="<FROM_KEY_VAULT_korenet-kv/vector-zulu-client-pfx>"

# LICK
export VECTOR_ZULU_LICK_KEY="<FROM_KEY_VAULT_koreconfigsa/VECTOR-ZULU-LICK-KEY>"
export VECTOR_ZULU_SIGNER_ID="vector-zulu"
```

---

## 4. Authentication Layers (Triple-Layered, Fail-Closed)

Every request to the Vector Zulu rails surface must pass **all three** layers.
Failure on any single layer results in `401` rejection — fail-closed.

### Layer 1: mTLS (Mutual TLS)

The client MUST present the X.509 certificate signed by KoreNet Issuing CA G1.

```bash
# Using PEM cert + key
curl --cert $VECTOR_ZULU_CERT --key $VECTOR_ZULU_KEY --cacert $VECTOR_ZULU_CA \
     https://vector.korenet.cloud/api/v1/health

# Using PFX (Windows / .NET)
curl --cert-type P12 --cert "$VECTOR_ZULU_PFX:$VECTOR_ZULU_PFX_PASS" \
     https://vector.korenet.cloud/api/v1/health
```

**Python:**
```python
import requests

session = requests.Session()
session.cert = ("certificates/vector-zulu-client.crt",
                "certificates/vector-zulu-client.key")
session.verify = "certificates/korenet-issuing-ca.crt"
resp = session.get("https://vector.korenet.cloud/api/v1/health")
```

### Layer 2: OAuth 2.0 Client Credentials

Obtain a short-lived access token:

```bash
curl -X POST "https://auth.korenet.cloud/oauth2/token" \
     --cert $VECTOR_ZULU_CERT --key $VECTOR_ZULU_KEY --cacert $VECTOR_ZULU_CA \
     -u "$VECTOR_ZULU_CLIENT_ID:$VECTOR_ZULU_CLIENT_SECRET" \
     -d "grant_type=client_credentials&scope=rails:read rails:write vault:admin admin:full"
```

### Layer 3: JWT Bearer Token

Present as `Authorization: Bearer <JWT>` on every request:

```bash
curl --cert $VECTOR_ZULU_CERT --key $VECTOR_ZULU_KEY --cacert $VECTOR_ZULU_CA \
     -H "Authorization: Bearer $VECTOR_ZULU_JWT" \
     https://vector.korenet.cloud/api/v1/health
```

---

## 5. LICK Signature — How to Produce for Vector Zulu

LICK (Layered Integrity Cryptographic Keying) enforces cryptographic signing
on all mutating operations. The Vector Zulu tenant uses HMAC-SHA256 with a
base64-encoded key stored in Azure Key Vault `koreconfigsa` as `KORE-LICK-HMAC-KEY`.

### 5.1 Signature Formats

#### Format 1: Canonical (Primary — recommended)

```
signatureInput = canonicalJSON(payload) + "\n" + unixTimestamp
signature      = hex( HMAC-SHA256( base64Decode(lickKey), UTF8(signatureInput) ) )
```

- `canonicalJSON` = compact JSON (no whitespace, `separators=(",",":")`)
- `unixTimestamp` = seconds since Unix epoch
- Output = lowercase hexadecimal string

#### Format 2: Universal (Legacy — includes replay protection)

```
signatureInput = canonicalJSON(payload) + "|" + timestamp + "|" + nonce + "|" + signerId
signature      = base64( HMAC-SHA256( base64Decode(lickKey), UTF8(signatureInput) ) )
```

- `nonce` = UUID v4 (unique per request)
- `signerId` = `vector-zulu`
- Output = base64-encoded string

### 5.2 Required HTTP Headers

Every LICK-signed request must include these headers:

| Header | Required | Description |
|---|---|---|
| `Authorization` | Yes | `Bearer <JWT>` |
| `Content-Type` | Yes | `application/json` |
| `x-lick-ts` | Yes | Unix timestamp (seconds) as string |
| `x-lick-sig` | Yes | HMAC-SHA256 signature (hex or base64) |
| `x-lick-nonce` | Yes | UUID v4 (unique per request) |
| `x-lick-signer` | Yes | `vector-zulu` |
| `x-lick-variant` | Optional | `canonical` (default) or `universal` |
| `x-sentinel-trace` | Yes | UUID v4 for Sentinel audit trail |
| `Idempotency-Key` | Recommended | UUID v4 to prevent duplicate transactions |
| `X-Tenant-Id` | Recommended | `vector-zulu` |

### 5.3 Step-by-Step: Generate a LICK Signature

#### Bash / cURL

```bash
# 1. Set credentials
LICK_KEY="$VECTOR_ZULU_LICK_KEY"   # base64-encoded key from Key Vault
SIGNER="vector-zulu"
TIMESTAMP=$(date +%s)
NONCE=$(uuidgen)

# 2. Build the canonical payload (compact JSON, no whitespace)
PAYLOAD='{"fromVaultId":"VZ-USD-VAULT","toVaultId":"TARGET-VAULT","amount":1000000.00,"currency":"USD","reference":"VZ Treasury Transfer","signers":["vector-zulu"],"transferType":"TREASURY_TRANSFER"}'

# 3. Compute HMAC-SHA256 (canonical format)
SIG=$(printf "%s\n%s" "$PAYLOAD" "$TIMESTAMP" \
  | openssl dgst -sha256 -mac HMAC \
    -macopt hexkey:$(echo -n "$LICK_KEY" | base64 -d | xxd -p -c 256) \
  | awk '{print $2}')

# 4. Make the signed request
curl -X POST https://api.korenet.cloud/api/transfer/treasury \
  --cert $VECTOR_ZULU_CERT --key $VECTOR_ZULU_KEY --cacert $VECTOR_ZULU_CA \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $VECTOR_ZULU_JWT" \
  -H "x-lick-ts: $TIMESTAMP" \
  -H "x-lick-sig: $SIG" \
  -H "x-lick-nonce: $NONCE" \
  -H "x-lick-signer: $SIGNER" \
  -H "x-sentinel-trace: $(uuidgen)" \
  -H "Idempotency-Key: $(uuidgen)" \
  -H "X-Tenant-Id: vector-zulu" \
  -d "$PAYLOAD"
```

#### Python

```python
import base64, hashlib, hmac, json, time, uuid, requests

# Credentials
LICK_KEY_B64 = "<KORE-LICK-HMAC-KEY from Key Vault>"
JWT_TOKEN    = "<vector-zulu JWT>"
SIGNER       = "vector-zulu"

def lick_sign(payload_json: str, timestamp: int) -> str:
    """Canonical LICK signature (hex)."""
    key_bytes = base64.b64decode(LICK_KEY_B64)
    msg = f"{payload_json}\n{timestamp}"
    return hmac.new(key_bytes, msg.encode("utf-8"), hashlib.sha256).hexdigest()

def lick_headers(payload_json: str) -> dict:
    ts = int(time.time())
    return {
        "Content-Type":    "application/json",
        "Authorization":   f"Bearer {JWT_TOKEN}",
        "x-lick-ts":       str(ts),
        "x-lick-sig":      lick_sign(payload_json, ts),
        "x-lick-nonce":    str(uuid.uuid4()),
        "x-lick-signer":   SIGNER,
        "x-sentinel-trace": str(uuid.uuid4()),
        "Idempotency-Key": str(uuid.uuid4()),
        "X-Tenant-Id":     "vector-zulu",
    }

# Example: treasury transfer
payload = json.dumps({
    "fromVaultId": "VZ-USD-VAULT",
    "toVaultId": "TARGET-VAULT",
    "amount": 1000000.00,
    "currency": "USD",
    "reference": "VZ Treasury Transfer",
    "signers": ["vector-zulu"],
    "transferType": "TREASURY_TRANSFER"
}, separators=(",", ":"))

session = requests.Session()
session.cert = ("certificates/vector-zulu-client.crt",
                "certificates/vector-zulu-client.key")
session.verify = "certificates/korenet-issuing-ca.crt"

resp = session.post(
    "https://api.korenet.cloud/api/transfer/treasury",
    data=payload,
    headers=lick_headers(payload),
    timeout=120,
)
print(resp.json())
```

#### .NET / C# (using LICKCLI)

```bash
# Sign data using the LICK CLI tool
dotnet run --project LICKCLI -- sign \
  --data '{"test":"payload"}' \
  --key-id "$KORE_LICK_HMAC_KEY" \
  --algorithm HMACSHA256

# Generate dual signatures (BWM + BENJII)
dotnet run --project LICKCLI -- dual-sign \
  --data '{"fromVaultId":"VZ-USD-VAULT","amount":1000000}' \
  --bwm-key "$LICK_KEY_BWM" \
  --benjii-key "$LICK_KEY_BENJII"

# Create a LICK authentication envelope
dotnet run --project LICKCLI -- envelope \
  --payload '{"fromVaultId":"VZ-USD-VAULT","toVaultId":"TARGET","amount":1000000}' \
  --bwm-key "$LICK_KEY_BWM" \
  --benjii-key "$LICK_KEY_BENJII"
```

### 5.4 Signature Validation Rules

- **Timestamp freshness:** Server rejects signatures where `|now - x-lick-ts| > 300s` (5 minutes).
  Use `/api/v1/health` response timestamps for clock alignment.
- **Nonce uniqueness:** Each `x-lick-nonce` must be globally unique (UUID v4). Replay detection rejects duplicates.
- **Canonical form:** The server re-canonicalises the body before verifying. Ensure your payload uses compact JSON with no trailing whitespace.
- **Key encoding:** The LICK key is base64-encoded in Key Vault. Decode to raw bytes before computing HMAC.
- **Fail-closed:** Missing or invalid LICK signature returns `401 lick_signature_invalid`.

### 5.5 Using the Client Tool for LICK Signing

The included `tools/vz_mtls_client.py` handles all LICK signing automatically:

```bash
# Generate a standalone LICK signature (inspect headers + sig)
python tools/vz_mtls_client.py lick-sign \
  --payload '{"fromVaultId":"VZ-USD-VAULT","amount":1000000}' \
  --variant canonical

# Generate universal variant (with nonce + signer in sig input)
python tools/vz_mtls_client.py lick-sign \
  --payload '{"fromVaultId":"VZ-USD-VAULT","amount":1000000}' \
  --variant universal
```

---

## 6. mTLS Client Tool — `tools/vz_mtls_client.py`

A production-grade Python CLI that wraps all Vector Zulu operations with
automatic mTLS + JWT + LICK signing.

### 6.1 Prerequisites

```bash
pip install requests PyJWT
```

### 6.2 Configuration

Set the environment variables from Section 3.6, then:

```bash
# Source from welcome pack
source CREDENTIALS.env  # or export manually
```

### 6.3 Commands

#### Health Check
```bash
python tools/vz_mtls_client.py health
```

#### OAuth Token Refresh
```bash
python tools/vz_mtls_client.py oauth --scope "rails:read rails:write vault:admin"
```

#### Oracle Operations
```bash
# Entity enrichment (risk score, FX rate, sanctions)
python tools/vz_mtls_client.py oracle enrich --entity "Acme Corp" --type BENEFICIARY --jurisdiction ZA

# FX rate query
python tools/vz_mtls_client.py oracle fx-rate --jurisdiction ZA

# Sanctions screening
python tools/vz_mtls_client.py oracle sanctions --entity "Target Entity" --jurisdiction GLOBAL
```

#### Token Operations
```bash
# Launch a new token
python tools/vz_mtls_client.py token launch --name "VZ Token" --symbol VZT --supply 1000000000 --chain ethereum --decimals 18

# Mint tokens
python tools/vz_mtls_client.py token mint --address 0x1234... --amount 500000 --recipient 0x5678... --chain ethereum

# Burn tokens
python tools/vz_mtls_client.py token burn --address 0x1234... --amount 100000 --chain ethereum

# Multi-chain deploy
python tools/vz_mtls_client.py token deploy-multi --name "VZ Token" --symbol VZT --supply 1000000000 --chains ethereum polygon bsc

# List / info
python tools/vz_mtls_client.py token list
python tools/vz_mtls_client.py token info --address 0x1234...
```

#### Payment Mirroring Operations
```bash
# Full lifecycle: mint -> settle -> redeem -> burn-sell -> close

# 1. Mint mirror tokens for an incoming payment
python tools/vz_mtls_client.py mirror mint \
  --uetr 5f6d7e8f-1234-5678-9abc-def012345678 \
  --customer vector-zulu --asset USD --amount 10000000 \
  --rail-ref SWIFT-MT103-REF --vault VZ-USD-VAULT

# 2. Record settlement
python tools/vz_mtls_client.py mirror settle \
  --uetr 5f6d7e8f-1234-5678-9abc-def012345678

# 3. Redeem for fiat
python tools/vz_mtls_client.py mirror redeem \
  --uetr 5f6d7e8f-1234-5678-9abc-def012345678 --amount 10000000

# 4. Burn-sell via venue routing (CryptoHost -> KoreExchange -> Uniswap)
python tools/vz_mtls_client.py mirror burn-sell \
  --uetr 5f6d7e8f-1234-5678-9abc-def012345678 --amount 10000000 --venue cryptohost

# 5. Close the tranche
python tools/vz_mtls_client.py mirror close \
  --uetr 5f6d7e8f-1234-5678-9abc-def012345678

# Query
python tools/vz_mtls_client.py mirror get --uetr 5f6d7e8f-1234-5678-9abc-def012345678
python tools/vz_mtls_client.py mirror list --status Active --limit 50
```

#### Stablecoin Operations
```bash
# List supported stablecoins
python tools/vz_mtls_client.py stablecoin list

# Get balance
python tools/vz_mtls_client.py stablecoin balance --wallet VZ-WALLET --symbol USDT

# Transfer USDT
python tools/vz_mtls_client.py stablecoin transfer \
  --from-wallet VZ-WALLET --to 0xRecipient... --symbol USDT --amount 1000000 --chain ethereum

# Swap USDT -> USDC
python tools/vz_mtls_client.py stablecoin swap \
  --from-symbol USDT --to-symbol USDC --amount 5000000 --chain ethereum

# Bridge stablecoins cross-chain (Ethereum -> Polygon)
python tools/vz_mtls_client.py stablecoin bridge \
  --from-wallet VZ-WALLET --symbol USDC --amount 1000000 \
  --source-chain ethereum --dest-chain polygon --dest-address 0xDest...

# Mint / Burn (requires issuer authorization)
python tools/vz_mtls_client.py stablecoin mint --symbol USDC --amount 10000000 --to 0xAddr... --auth-code AUTH123
python tools/vz_mtls_client.py stablecoin burn --symbol USDC --amount 5000000 --from-wallet VZ-WALLET --auth-code AUTH456

# Price / Reserves
python tools/vz_mtls_client.py stablecoin price --symbol USDT --quote USD
python tools/vz_mtls_client.py stablecoin reserves --symbol USDT
```

#### Vault Operations
```bash
# List vaults
python tools/vz_mtls_client.py vault list

# Check balance
python tools/vz_mtls_client.py vault balance --id VZ-USD-VAULT

# Treasury transfer (LICK-signed)
python tools/vz_mtls_client.py vault transfer \
  --from VZ-USD-VAULT --to TARGET-VAULT --amount 50000000 --currency USD
```

---

## 7. Vault Portfolio Summary

| Asset | Amount | Type | Sentinel | LICK | KoreChain |
|---|---|---|---|---|---|
| USD (fiat) | 50,000,000,000.00 | SOVEREIGN_INSTITUTIONAL | Tier A | Required | Anchored |
| USDT ERC-20 | 25,000,000,000.00 | SOVEREIGN_INSTITUTIONAL | Tier A | Required | Anchored |
| BTC | 5,000.00000000 | SOVEREIGN_INSTITUTIONAL | Tier A | Required | Anchored |

USDT Contract: `0xdAC17F958D2ee523a2206206994597C13D831ec7`

---

## 8. Supported Currencies

| Currency | Type | Rails |
|---|---|---|
| USD | Fiat | SWIFT, Fedwire, CHIPS |
| EUR | Fiat | SWIFT, SEPA, TARGET2 |
| ZAR | Fiat | SAMOS RTGS, EFT |
| USDT | Stablecoin (ERC-20) | KoreNet Liquidity Bridge |
| USDC | Stablecoin (ERC-20) | KoreNet Liquidity Bridge |
| BTC | Cryptocurrency | KoreChain, native chain |
| ETH | Cryptocurrency | KoreChain, EVM |
| BNB | Cryptocurrency | KoreChain, BSC |
| SOL | Cryptocurrency | KoreChain, Solana |

---

## 9. Payment Rails

| Rail | Header Value | Use Case |
|---|---|---|
| SWIFT | `x-krpt-route: swift` | International wire transfers |
| CHAPS | `x-krpt-route: chaps` | UK same-day high-value |
| BACS | `x-krpt-route: bacs` | UK batch payments |
| FPS | `x-krpt-route: fps` | UK Faster Payments |
| SEPA | `x-krpt-route: sepa` | Eurozone payments |
| SAMOS RTGS | `x-krpt-route: samos` | ZA real-time gross settlement |
| Fedwire | `x-krpt-route: fedwire` | US high-value |
| ACH | `x-krpt-route: ach` | US batch / debit |

---

## 10. Fail-Closed Guarantees

| Condition | Response |
|---|---|
| Missing mTLS certificate | `401 mtls_required` |
| Expired JWT | `401 token_expired` |
| JWT `mtls_cert_sha256` mismatch | `401 mtls_binding_mismatch` |
| Missing or invalid LICK signature | `401 lick_signature_invalid` |
| LICK timestamp outside 5-min window | `401 lick_timestamp_expired` |
| Duplicate LICK nonce | `401 lick_nonce_replay` |
| Sentinel Tier-A anomaly detected | Tenant frozen; 4-Signatory Quorum required |

---

## 11. Rotation & Renewal Schedule

| Asset | Cadence | How |
|---|---|---|
| Client certificate | <= 365 days | Raise CSR; KoreNet re-signs under same CA |
| OAuth client secret | 90 days | `POST /oauth2/clients/{client_id}/rotate` |
| Pre-issued JWT | Not rotated | Use OAuth access tokens in production |
| LICK HMAC key | Per KoreChain epoch | Automatic rotation via Sentinel |
| Vault signing keys | Per KoreChain epoch | Automatic rotation via Sentinel |

---

## 12. Support Contacts

| Channel | Address |
|---|---|
| Onboarding | onboarding@korenet.cloud |
| Technical | dev-support@korenet.cloud |
| Security / Abuse | security@korenet.cloud |
| Emergency | emergency@korenet.cloud |
| Settlement Identity | bryan@korenet.cloud |

---

*Digitally signed by: BW Maiden, Governor, Kore Society Sovereign DAO Cooperative, General Benjii*
*KoreNet Omega Ultra Sovereign Edition v7.7.7*
*Kore Collective (Pty) Ltd · 2020/118214/07 · The 4one7 Movement NPO · #NotOnMyContinent*
