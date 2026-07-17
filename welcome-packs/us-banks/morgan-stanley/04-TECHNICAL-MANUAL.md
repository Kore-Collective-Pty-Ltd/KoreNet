# Morgan Stanley Bank, N.A. — Technical Manual

> KoreNet Sovereign Rails · Kore Collective (Pty) Ltd · Reg 2020/118214/07
Classification: SOVEREIGN · INSTITUTIONAL GRADE · LICK-SIGNED · FAIL-CLOSED
SECURITY / INFRASTRUCTURE — no secrets in this pack; all credentials are Key Vault pulls.

## 1. Endpoints
| Purpose | URL |
|---|---|
| Portal | `https://korenet.cloud` |
| Tenant hub | `https://tenant.korenet.cloud` |
| Rails (tenant) | `https://morgan-stanley.korenet.cloud` |
| KoreNet API | `https://api.korenet.cloud` |
| OAuth 2.0 | `https://auth.korenet.cloud` |
| Token URL | `https://auth.korenet.cloud/oauth2/token` |
| JWKS | `https://auth.korenet.cloud/.well-known/jwks.json` |
| Sandbox | `https://sandbox.morgan-stanley.korenet.cloud` |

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
     --cert certificates/morgan-stanley-client.crt --key certificates/morgan-stanley-client.key \
     --cacert certificates/korenet-issuing-ca.crt \
     -u "$MORGAN_STANLEY_CLIENT_ID:$MORGAN_STANLEY_CLIENT_SECRET" \
     -d "grant_type=client_credentials&scope=rails:read rails:write transfers:read transfers:write vault:read"

# 2) Tenant rails health (mTLS + Bearer)
curl --cert certificates/morgan-stanley-client.crt --key certificates/morgan-stanley-client.key \
     --cacert certificates/korenet-issuing-ca.crt \
     -H "Authorization: Bearer $JWT" \
     "https://morgan-stanley.korenet.cloud/api/v1/rails/health"
```

## 4. Transfer / rail dispatch
- `POST /api/v1/transfers/initiate` — sovereign transfer (UETR + KoreId).
- Rail routing: `korenet_infrastructure/banking_rails/rail_routing.py` → `rail_dispatcher.py`.
- Connector: bank-specific under `korenet_infrastructure/banking_rails/` (BIC `MSTCUS33`, Fedwire/ACH/CHIPS/SWIFT_GPI).
- SWIFT_GPI is auto-upgraded to ISO 20022 `pacs.008`.

## 5. KIP (KoreNet Intelligence Package) & reconciliation
- Submit deep-root traces / post-settlement monitoring: scope `kip:submit`.
- Nostro reconciliation auto-matches MT950 / `camt.053`; breaks classified (timing/amount/reference) and aged.
- Proof-of-Reserves: `GET /proof-of-reserves`.

## 6. Zero-trust access
- `api.korenet.cloud` mTLS is `verify-client: optional`; the effective gate is the **IP allowlist**
  enforced by `Common.Fabric/Security/ZeroTrustMiddleware.cs` + `KoreNet.API/Controllers/ZeroTrustController.cs`.
- Register the bank's egress IP: `POST /api/v1/zero-trust/register-ip` (superadmin Bearer JWT or LICK headers),
  reachable via the .NET-backed bank hosts (e.g. `https://morgan-stanley.korenet.cloud/...`).

## 7. Environment variables
```bash
export MORGAN_STANLEY_TENANT="morgan-stanley"
export MORGAN_STANLEY_SUBDOMAIN="morgan-stanley.korenet.cloud"
export MORGAN_STANLEY_API_URL="https://api.korenet.cloud"
export MORGAN_STANLEY_OAUTH_URL="https://auth.korenet.cloud"
export MORGAN_STANLEY_CLIENT_ID="<from Key Vault>"
export MORGAN_STANLEY_CLIENT_SECRET="<from Key Vault>"
export MORGAN_STANLEY_CERT="certificates/morgan-stanley-client.crt"
export MORGAN_STANLEY_KEY="certificates/morgan-stanley-client.key"
export MORGAN_STANLEY_PFX="certificates/morgan-stanley-client.pfx"
export MORGAN_STANLEY_PFX_PASS="<from Key Vault>"
export MORGAN_STANLEY_CA="certificates/korenet-issuing-ca.crt"
export KORE_LICK_HMAC_KEY="<from Key Vault>"
```
