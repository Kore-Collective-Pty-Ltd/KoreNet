# KoreNet Rails — Vector Zulu LLC Welcome Pack

**Vector Zulu LLC** · KoreNet Sovereign Rails Tenant
_Issued by Kore Collective (Pty) Ltd_
Registration: 2020/118214/07
Issued: April 30, 2026
Expires: April 30, 2027
Classification: **SOVEREIGN · INSTITUTIONAL GRADE · LICK-SIGNED · FAIL-CLOSED**

---

## 1. What is in this pack

- `WELCOME_LETTER.pdf` — signed welcome letter from the KoreNet Onboarding desk.
- `INSTRUCTIONS.md` — step-by-step integration guide.
- `QUICK_START.md` — five-minute onboarding (env vars, curl).
- `CREDENTIALS.txt` — flat, env-var friendly summary of every credential.
- `client_config.yaml` — structured tenant configuration (machine-readable).
- `certificates/` — mTLS CA + client certificate/key/PEM/PFX.
- `openapi_docs/` — OpenAPI specifications for the rails surface.
- `vault_certificate.pdf` — master vault certificate covering all three vaults.

Tenant identity:

| Field | Value |
|---|---|
| Tenant | vector-zulu |
| Display name | Vector Zulu |
| Rails subdomain | **vector.korenet.cloud** |
| Rails URL | https://vector.korenet.cloud |
| API URL | https://api.korenet.cloud |
| KoreVault URL | https://vault.korenet.cloud/v1 |
| OAuth URL | https://auth.korenet.cloud |
| Admin Level | **FULL ADMIN** |
| Sentinel Tier | **A** |

---

## 2. Vault Portfolio

Vector Zulu holds a multi-asset sovereign institutional vault with the following
capitalization:

### 2.1 Fiat Vault — 50 Billion USD

| Field | Value |
|---|---|
| Amount | **USD 50,000,000,000.00** |
| Type | SOVEREIGN_INSTITUTIONAL |
| Status | ACTIVE |
| STP | Enabled |
| Escrow | Enabled |
| T+0 Settlement | Enabled |
| Infinity Features | Enabled |
| LICK Signing | Required |
| KoreChain Anchor | Yes |
| Sentinel Tier | A |

### 2.2 Digital Asset Vault — 25 Billion USDT ERC-20

| Field | Value |
|---|---|
| Amount | **USDT 25,000,000,000.00** |
| Token Standard | ERC-20 |
| Contract | `0xdAC17F958D2ee523a2206206994597C13D831ec7` |
| Type | SOVEREIGN_INSTITUTIONAL |
| Status | ACTIVE |
| T+0 Settlement | Enabled |
| LICK Signing | Required |
| KoreChain Anchor | Yes |
| Sentinel Tier | A |

### 2.3 Cryptocurrency Vault — 5,000 BTC

| Field | Value |
|---|---|
| Amount | **BTC 5,000.00000000** |
| Type | SOVEREIGN_INSTITUTIONAL |
| Status | ACTIVE |
| T+0 Settlement | Enabled |
| LICK Signing | Required |
| KoreChain Anchor | Yes |
| Sentinel Tier | A |

### 2.4 Total Portfolio Summary

| Asset | Amount |
|---|---|
| USD (fiat) | 50,000,000,000.00 |
| USDT ERC-20 (digital) | 25,000,000,000.00 |
| BTC (crypto) | 5,000.00000000 |

All three vaults are LICK-signed, KoreChain-anchored, Sentinel Tier-A
monitored, and enforce fail-closed on any validation failure.

---

## 3. Full Admin Access

Vector Zulu is provisioned with **FULL ADMIN** across the entire tenant.

### 3.1 Roles

| Role | Description |
|---|---|
| `superadmin` | Unrestricted tenant administration |
| `vault_admin` | Create, fund, withdraw, pair, dissolve vaults |
| `transfer_admin` | Execute, cancel, and manage all transfers |
| `ledger_admin` | Read, write, and reconcile ledger entries |
| `sentinel_admin` | Configure Sentinel rules and override alerts |
| `kip_admin` | Submit, approve, and reject KIP packs |
| `compliance_admin` | Manage AML/KYC, OFAC screening, regulatory reporting |
| `treasury_admin` | Treasury operations and nostro/vostro management |
| `crypto_admin` | Cryptocurrency custody, transfers, and signing |

### 3.2 Permissions

All `vault:*`, `transfer:*`, `ledger:*`, `sentinel:*`, `kip:*`, `rails:*`,
`compliance:*`, `treasury:*`, `crypto:*`, `blockchain:*`, and `admin:*`
permissions are granted. See `CREDENTIALS.txt` for the full list.

### 3.3 Multi-Signature Quorum

| Parameter | Value |
|---|---|
| Threshold | **2-of-4** signatories required |
| Signer 1 | General Benjii |
| Signer 2 | BW Maiden |
| Signer 3 | settlement.executor@korenet.vip |
| Signer 4 | vector-zulu-admin@korenet.cloud |

Sentinel Tier-A override requires the full **4-Signatory Quorum**:
Maiden / Governor / Kore Society DAO / General Benjii.

---

## 4. Authentication layers

The KoreNet Rails surface enforces **three** independent authentication layers.
All three must succeed. Any missing layer is rejected fail-closed with `401`.

1. **mTLS** — the client must present the X.509 certificate under `certificates/`
   signed by the KoreNet Issuing CA G1. Subject `CN=vector.korenet.cloud`.
2. **OAuth 2.0 client credentials** — used to mint short-lived access tokens
   at `https://auth.korenet.cloud/oauth2/token`.
3. **JWT Bearer token** — presented on every request as
   `Authorization: Bearer <JWT>`. A 365-day tenant-bound token is included for
   bootstrapping; rotate to short-lived OAuth access tokens for production.

See `CREDENTIALS.txt` for the actual values.

---

## 5. Certificate bundle

The `certificates/` directory contains:

| File | Purpose |
|---|---|
| `korenet-issuing-ca.crt` | KoreNet Issuing CA G1 (pin this on your side) |
| `vector-zulu-client.crt` | X.509 client certificate (4096-bit RSA) |
| `vector-zulu-client.key` | Private key |
| `vector-zulu-client.pem` | Concatenated cert + key (for `curl --cert`) |
| `vector-zulu-client.fullchain.pem` | Client + CA (for server-side validation) |
| `vector-zulu-client.pfx` | PKCS12 bundle (for Windows / .NET / Azure Key Vault) |

PFX passphrase is in `CREDENTIALS.txt` under **MTLS CLIENT CERTIFICATE**.

---

## 6. OAuth 2.0 (client credentials)

```bash
curl -X POST "https://auth.korenet.cloud/oauth2/token" \
     --cert certificates/vector-zulu-client.crt \
     --key  certificates/vector-zulu-client.key \
     --cacert certificates/korenet-issuing-ca.crt \
     -u "$VECTOR_ZULU_CLIENT_ID:$VECTOR_ZULU_CLIENT_SECRET" \
     -d "grant_type=client_credentials&scope=rails:read rails:write vault:admin admin:full"
```

Returns:

```json
{
  "access_token": "eyJ...",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "rails:read rails:write vault:admin admin:full"
}
```

---

## 7. Bearer JWT (pre-issued, 365-day)

A 365-day tenant-bound JWT is included for bootstrapping. Use it as
`Authorization: Bearer <JWT>`. It carries these claims:

- `iss`: https://auth.korenet.cloud
- `aud`: https://api.korenet.cloud, https://vector.korenet.cloud
- `sub`: tenant:vector-zulu
- `tenant`: vector-zulu
- `client_id`: vz_6cd7b8d0c8a74feee1c64e3774d3f664
- `role`: superadmin
- `roles`: superadmin, vault_admin, transfer_admin, ledger_admin, sentinel_admin, kip_admin, compliance_admin, treasury_admin, crypto_admin
- `scope`: rails:read rails:write transfers:read transfers:write vault:read vault:write vault:admin ledger:read ledger:write sentinel:read sentinel:write sentinel:admin kip:submit kip:approve compliance:read compliance:write treasury:read treasury:write crypto:custody crypto:transfer blockchain:anchor blockchain:verify admin:full
- `sentinel_tier`: A
- `mtls_required`: true
- `mtls_cert_sha256`: 48:3C:2E:16:3A:D5:D7:93:6D:F0:F7:16:39:19:09:75:F6:57:2C:94:0B:76:1D:04:DD:5A:78:54:82:AB:74:49

The `mtls_cert_sha256` claim binds the JWT to this specific client certificate.
Using the JWT with any other certificate is rejected fail-closed.

---

## 8. Rails endpoint (`https://vector.korenet.cloud`)

All requests require mTLS + Bearer JWT. Base path: `/api/v1`.

```bash
# Health
curl --cert $VECTOR_ZULU_CERT --key $VECTOR_ZULU_KEY --cacert $VECTOR_ZULU_CA \
     -H "Authorization: Bearer $VECTOR_ZULU_JWT" \
     $VECTOR_ZULU_RAILS_URL/api/v1/health

# List vaults
curl --cert $VECTOR_ZULU_CERT --key $VECTOR_ZULU_KEY --cacert $VECTOR_ZULU_CA \
     -H "Authorization: Bearer $VECTOR_ZULU_JWT" \
     $VECTOR_ZULU_VAULT_URL/vaults?tenant=vector-zulu

# Dispatch a transfer
curl --cert $VECTOR_ZULU_CERT --key $VECTOR_ZULU_KEY --cacert $VECTOR_ZULU_CA \
     -H "Authorization: Bearer $VECTOR_ZULU_JWT" \
     -H "Content-Type: application/json" \
     -X POST $VECTOR_ZULU_RAILS_URL/api/v1/transfers \
     -d '{
       "rail": "swift",
       "amount": { "value": "100.00", "currency": "USD" },
       "debtor":   { "iban": "ZA00KORE0000000000000" },
       "creditor": { "iban": "US00BANK0000000000000" },
       "uetr": "5f6d7e8f-1234-5678-9abc-def012345678"
     }'
```

Every request is LICK-signed server-side, Sentinel-monitored (Tier-A),
and the resulting UETR is anchored to KoreChain.

---

## 9. Fail-closed guarantees

- Missing mTLS -> `401 mtls_required`
- Expired JWT -> `401 token_expired`
- JWT `mtls_cert_sha256` mismatch -> `401 mtls_binding_mismatch`
- LICK signature missing/invalid -> `401 lick_signature_invalid`
- Any Sentinel Tier-A anomaly -> the whole tenant is frozen until cleared
  by the 4-Signatory Quorum (Maiden / Governor / Kore Society DAO / General Benjii).

---

## 10. Rotation & renewal

| Asset | Rotation cadence | How |
|---|---|---|
| Client certificate | <= 365 days | Raise a CSR; KoreNet re-signs under the same CA. |
| OAuth client secret | 90 days | `POST https://auth.korenet.cloud/oauth2/clients/{client_id}/rotate` |
| Pre-issued JWT | Not rotated; use OAuth access tokens for production | -- |
| Vault signing keys | Per KoreChain epoch | Automatic rotation via Sentinel |

---

## 11. Support

- Onboarding: onboarding@korenet.cloud
- Technical: dev-support@korenet.cloud
- Security / abuse: security@korenet.cloud
- Emergency: emergency@korenet.cloud

-- Kore Collective (Pty) Ltd · The 4one7 Movement NPO · #NotOnMyContinent
