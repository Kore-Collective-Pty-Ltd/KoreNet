# KoreNet Rails — Investec Bank Limited Welcome Pack

**Kore Collective (Pty) Ltd** · Registration: **2020/118214/07**
Portal: https://korenet.cloud · Issued: April 20, 2026 · Expires: April 20, 2027
Classification: **SOVEREIGN · INSTITUTIONAL GRADE · LICK-SIGNED · FAIL-CLOSED**

---

## 1. Tenant identity

| Field | Value |
|---|---|
| Tenant ID | `investec` |
| Display name | Investec Bank Limited |
| Type | Investment Bank |
| Rails subdomain | **investec.korenet.cloud** |
| Portal | https://korenet.cloud |
| Rails URL | https://investec.korenet.cloud |
| API URL | https://api.korenet.cloud |
| OAuth URL | https://auth.korenet.cloud |
| SWIFT | INVLZAJJ |
| Branch | 580105 |
| Jurisdiction | SARB |
| Regulatory tier | TIER_1_INSTITUTIONAL |
| Weekly limit | 500000000.00 |

## 2. What is in this pack

- `WELCOME_LETTER.pdf` — KoreNation-branded welcome letter, 4-signatory seal.
- `README.md` · `INSTRUCTIONS.md` · `QUICK_START.md` — integration guides.
- `CREDENTIALS.txt` — flat, env-var-friendly summary of every credential.
- `client_config.yaml` — machine-readable tenant config.
- `certificates/` — mTLS CA + client cert/key/PEM/PFX/fullchain.
- `openapi_docs/` — core KoreNet specs + tenant rails spec.

## 3. Three-layer authentication

Every request to `investec.korenet.cloud` must satisfy all three:

1. **mTLS** — present the X.509 client certificate (chain to KoreNet Issuing CA G1).
2. **OAuth 2.0** — mint short-lived tokens with `grant_type=client_credentials`.
3. **JWT Bearer** — `Authorization: Bearer <token>`. Bound to the client cert via `mtls_cert_sha256`.

Missing any layer → `401` fail-closed.

## 4. Scopes granted

```
rails:read rails:write transfers:read transfers:write vault:read ledger:read sentinel:read kip:submit vault:write vault:pair treasury:read treasury:write nostro:read nostro:write compliance:read
```

## 5. Portal access

Sign in at **https://korenet.cloud** using your tenant-administrator credentials to manage:

- Certificate rotation (CSR upload, revocation).
- OAuth `client_secret` rotation.
- Scope / role administration (within granted tier).
- Sentinel event stream (Tier-B).
- KIP envelope history and audit bundles.
- Vault pairing and read-only vault telemetry.



## 6. Quick start

```bash
# Load env vars from the pack
source <(grep '^export ' CREDENTIALS.txt)

# Health check (mTLS + Bearer)
curl --cert $CERT --key $KEY --cacert $CA \
     -H "Authorization: Bearer $JWT" \
     $RAILS_URL/api/v1/health
```

(See `QUICK_START.md` for the 5-minute path and `INSTRUCTIONS.md` for the deep
integration guide including rotation, fail-closed matrix, and OpenAPI surface.)

## 7. Fail-closed

| Condition | HTTP | Body |
|---|---|---|
| No mTLS | 401 | `mtls_required` |
| Unknown client cert | 401 | `client_cert_unknown` |
| Expired client cert | 401 | `client_cert_expired` |
| Missing/expired JWT | 401 | `token_expired` |
| JWT ↔ cert mismatch | 401 | `mtls_binding_mismatch` |
| Scope insufficient | 403 | `insufficient_scope` |
| Sentinel Tier-A anomaly | 423 | `tenant_frozen` |

## 8. Support

- Portal: https://korenet.cloud
- Onboarding: onboarding@korenet.cloud
- Technical: dev-support@korenet.cloud
- Security / abuse: security@korenet.cloud
- Emergency (24/7): emergency@korenet.cloud

— Kore Collective (Pty) Ltd · The 4one7 Movement NPO · #NotOnMyContinent
