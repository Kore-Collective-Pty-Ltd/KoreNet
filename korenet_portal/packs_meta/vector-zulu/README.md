# KoreNet Rails — Vector Zulu Welcome Pack

**Kore Collective (Pty) Ltd**
Registration: 2020/118214/07
Issued: April 20, 2026
Expires: April 20, 2027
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

Tenant identity:

| Field | Value |
|---|---|
| Tenant | vector-zulu |
| Display name | Vector Zulu |
| Rails subdomain | **vector.korenet.cloud** |
| Rails URL | https://vector.korenet.cloud |
| API URL | https://api.korenet.cloud |
| OAuth URL | https://auth.korenet.cloud |

---

## 2. Authentication layers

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

## 3. Certificate bundle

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

## 4. OAuth 2.0 (client credentials)

```bash
curl -X POST "https://auth.korenet.cloud/oauth2/token" \
     --cert certificates/vector-zulu-client.crt \
     --key  certificates/vector-zulu-client.key \
     --cacert certificates/korenet-issuing-ca.crt \
     -u "$VECTOR_ZULU_CLIENT_ID:$VECTOR_ZULU_CLIENT_SECRET" \
     -d "grant_type=client_credentials&scope=rails:read rails:write"
```

Returns:

```json
{
  "access_token": "eyJ…",
  "token_type": "Bearer",
  "expires_in": 900,
  "scope": "rails:read rails:write"
}
```

---

## 5. Bearer JWT (pre-issued, 365-day)

A 365-day tenant-bound JWT is included for bootstrapping. Use it as
`Authorization: Bearer <JWT>`. It carries these claims:

- `iss`: https://auth.korenet.cloud
- `aud`: https://api.korenet.cloud, https://vector.korenet.cloud
- `sub`: tenant:vector-zulu
- `tenant`: vector-zulu
- `client_id`: vz_6cd7b8d0c8a74feee1c64e3774d3f664
- `scope`: rails:read rails:write transfers:read transfers:write vault:read vault:write ledger:read sentinel:read kip:submit
- `mtls_required`: true
- `mtls_cert_sha256`: 48:3C:2E:16:3A:D5:D7:93:6D:F0:F7:16:39:19:09:75:F6:57:2C:94:0B:76:1D:04:DD:5A:78:54:82:AB:74:49

The `mtls_cert_sha256` claim binds the JWT to this specific client certificate.
Using the JWT with any other certificate is rejected fail-closed.

---

## 6. Rails endpoint (`https://vector.korenet.cloud`)

All requests require mTLS + Bearer JWT. Base path: `/api/v1`.

```bash
# Health
curl --cert $VECTOR_ZULU_CERT --key $VECTOR_ZULU_KEY --cacert $VECTOR_ZULU_CA \
     -H "Authorization: Bearer $VECTOR_ZULU_JWT" \
     $VECTOR_ZULU_RAILS_URL/api/v1/health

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

Every request is LICK-signed server-side, Sentinel-monitored (Tier-B),
and the resulting UETR is anchored to KoreChain.

---

## 7. Fail-closed guarantees

- Missing mTLS → `401 mtls_required`
- Expired JWT → `401 token_expired`
- JWT `mtls_cert_sha256` mismatch → `401 mtls_binding_mismatch`
- Any Sentinel Tier-A anomaly → the whole tenant is frozen until cleared
  by the 4-Signatory Quorum (Maiden / Governor / Kore Society DAO / General Benjii).

---

## 8. Rotation & renewal

| Asset | Rotation cadence | How |
|---|---|---|
| Client certificate | ≤ 365 days | Raise a CSR; KoreNet re-signs under the same CA. |
| OAuth client secret | 90 days | `POST https://auth.korenet.cloud/oauth2/clients/{client_id}/rotate` |
| Pre-issued JWT | Not rotated; use OAuth access tokens for production | — |

---

## 9. Support

- Onboarding: onboarding@korenet.cloud
- Technical: dev-support@korenet.cloud
- Security / abuse: security@korenet.cloud
- Emergency: emergency@korenet.cloud

— Kore Collective (Pty) Ltd · The 4one7 Movement NPO · #NotOnMyContinent
