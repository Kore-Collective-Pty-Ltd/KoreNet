# First Republic Successor — Technical Manual

> KoreNet Sovereign Rails · Kore Collective (Pty) Ltd · Reg 2020/118214/07
Classification: SOVEREIGN · INSTITUTIONAL GRADE · LICK-SIGNED · FAIL-CLOSED
SECURITY / INFRASTRUCTURE — no secrets in this pack; all credentials are Key Vault pulls.

## 1. Endpoints
| Purpose | URL |
|---|---|
| Portal | `https://korenet.cloud` |
| Tenant hub | `https://tenant.korenet.cloud` |
| Rails (tenant) | `https://first-republic-successor.korenet.cloud` |
| KoreNet API | `https://api.korenet.cloud` |
| OAuth 2.0 | `https://auth.korenet.cloud` |
| Token URL | `https://auth.korenet.cloud/oauth2/token` |
| JWKS | `https://auth.korenet.cloud/.well-known/jwks.json` |
| Sandbox | `https://sandbox.first-republic-successor.korenet.cloud` |

## 2. Authentication (defence in depth)
- **OAuth 2.0** `grant_type=client_credentials` (client_id + client_secret) **AND**
- **mTLS client certificate** (4096-bit RSA, KoreNet Issuing CA G1) **AND**
- **LICK HMAC headers** on every state-changing call.
- Bearer JWT (HS256, kid `korenet-rails-hs256-g1`, iss `https://auth.korenet.cloud`).
- Scopes: `rails:read rails:write transfers:read transfers:write vault:read vault:write vault:pair ledger:read sentinel:read kip:submit transfers:bulk compliance:read`.

## 3. Quick test
```bash
# 1) Mint an OAuth access token (mTLS + client credentials)
curl -X POST "https://auth.korenet.cloud/oauth2/token" \
     --cert certificates/first-republic-successor-client.crt --key certificates/first-republic-successor-client.key \
     --cacert certificates/korenet-issuing-ca.crt \
     -u "$FIRST_REPUBLIC_SUCCESSOR_CLIENT_ID:$FIRST_REPUBLIC_SUCCESSOR_CLIENT_SECRET" \
     -d "grant_type=client_credentials&scope=rails:read rails:write transfers:read transfers:write vault:read"

# 2) Tenant rails health (mTLS + Bearer)
curl --cert certificates/first-republic-successor-client.crt --key certificates/first-republic-successor-client.key \
     --cacert certificates/korenet-issuing-ca.crt \
     -H "Authorization: Bearer $JWT" \
     "https://first-republic-successor.korenet.cloud/api/v1/rails/health"
```

## 4. Transfer / rail dispatch
- `POST /api/v1/transfers/initiate` — sovereign transfer (UETR + KoreId).
- Rail routing: `korenet_infrastructure/banking_rails/rail_routing.py` → `rail_dispatcher.py`.
- Connector: bank-specific under `korenet_infrastructure/banking_rails/` (BIC `FRBKUS6S`, Fedwire/ACH/CHIPS/SWIFT_GPI).
- SWIFT_GPI is auto-upgraded to ISO 20022 `pacs.008`.

## 5. KIP (KoreNet Intelligence Package) & reconciliation
- Submit deep-root traces / post-settlement monitoring: scope `kip:submit`.
- Nostro reconciliation auto-matches MT950 / `camt.053`; breaks classified (timing/amount/reference) and aged.
- Proof-of-Reserves: `GET /proof-of-reserves`.

## 6. Zero-trust access
- `api.korenet.cloud` mTLS is `verify-client: optional`; the effective gate is the **IP allowlist**
  enforced by `Common.Fabric/Security/ZeroTrustMiddleware.cs` + `KoreNet.API/Controllers/ZeroTrustController.cs`.
- Register the bank's egress IP: `POST /api/v1/zero-trust/register-ip` (superadmin Bearer JWT or LICK headers),
  reachable via the .NET-backed bank hosts (e.g. `https://first-republic-successor.korenet.cloud/...`).

## 7. Environment variables
```bash
export FIRST_REPUBLIC_SUCCESSOR_TENANT="first-republic-successor"
export FIRST_REPUBLIC_SUCCESSOR_SUBDOMAIN="first-republic-successor.korenet.cloud"
export FIRST_REPUBLIC_SUCCESSOR_API_URL="https://api.korenet.cloud"
export FIRST_REPUBLIC_SUCCESSOR_OAUTH_URL="https://auth.korenet.cloud"
export FIRST_REPUBLIC_SUCCESSOR_CLIENT_ID="<from Key Vault>"
export FIRST_REPUBLIC_SUCCESSOR_CLIENT_SECRET="<from Key Vault>"
export FIRST_REPUBLIC_SUCCESSOR_CERT="certificates/first-republic-successor-client.crt"
export FIRST_REPUBLIC_SUCCESSOR_KEY="certificates/first-republic-successor-client.key"
export FIRST_REPUBLIC_SUCCESSOR_PFX="certificates/first-republic-successor-client.pfx"
export FIRST_REPUBLIC_SUCCESSOR_PFX_PASS="<from Key Vault>"
export FIRST_REPUBLIC_SUCCESSOR_CA="certificates/korenet-issuing-ca.crt"
export KORE_LICK_HMAC_KEY="<from Key Vault>"
```
