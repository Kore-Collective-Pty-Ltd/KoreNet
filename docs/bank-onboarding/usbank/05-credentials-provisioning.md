# US Bank — Credentials Provisioning (Key Vault, gated)

**Tenant:** `usbank` · **Host:** `usbank.bank.korenet.cloud` · **Version:** v777

> ⚠️ **No secret values appear in this document, the repo, or chat.** This is the
> provisioning *procedure* and the Key Vault **secret-name map** only. Bank-issued
> credentials are issued **by US Bank**, not by KoreNet — no KoreNet endpoint, override,
> or `credentials/issue` call can mint them. Issuance is approval-gated (doc 06).

---

## 1. Credential classes

| Class | Issued by | Stored as | Never |
|---|---|---|---|
| KoreNet tenant identity (KoreID, LICK-HMAC key, mTLS cert) | KoreNet (gated) | Key Vault ref + Workload Identity | inline / in repo |
| JWT signing/validation material | KoreNet platform | Key Vault | inline |
| Bank API credentials (client id/secret, API key) | **US Bank** | Key Vault (values from the bank) | fabricated by KoreNet |
| Bank mTLS client cert | **US Bank** signs the CSR | Key Vault / secret store | committed |
| Operator approval secret (HMAC) | KoreNet (gated) | Key Vault | inline |

## 2. Key Vault secret-name map (`koreconfigsa`) — names only

| Connector env var | Key Vault secret name | Notes |
|---|---|---|
| `USBANK_CLIENT_ID` | `USBANK-CLIENT-ID` | OAuth2 client id (bank-issued) |
| `USBANK_CLIENT_SECRET` | `USBANK-CLIENT-SECRET` | OAuth2 client secret (bank-issued) |
| `USBANK_API_KEY` | `USBANK-API-KEY` | API gateway key (if applicable) |
| `USBANK_API_BASE_URL` | `USBANK-API-ENDPOINT` | base URL override (verified) |
| `USBANK_AUTH_URL` | `USBANK-AUTH-URL` | OAuth2 token endpoint |
| `USBANK_MTLS_CLIENT_CERT_PATH` | *(file path; cert from secret store)* | required if mTLS |
| `USBANK_MTLS_CLIENT_KEY_PATH` | *(file path)* | required if mTLS |
| `USBANK_TLS_CA_BUNDLE` | *(file path; US Bank CA)* | required if mTLS |
| `USBANK_OPERATOR_APPROVAL_SECRET` | `USBANK-OPERATOR-APPROVAL-SECRET` | operator approval HMAC |
| `USBANK-LICK-HMAC-KEY` | `agents/usbank/lick-hmac-key` | tenant LICK key (KoreNet-issued) |

> Current vault state: **none of these secrets are asserted to exist**. Presence and
> validity are confirmed by the operator during onboarding, not by this document.

## 3. Provisioning procedure (approval-gated)

1. **Approvals first.** Complete the approval chain in
   [06-onboarding-runbook.md](06-onboarding-runbook.md) (identity, security, treasury,
   legal as applicable). Nothing is written to Key Vault before approvals + evidence.
2. **Bank issues its credentials.** US Bank provisions client id/secret, API key, and
   signs your submitted CSR (generate the key on HSM/hardware where possible). KoreNet
   receives the client cert + the bank CA bundle to trust.
3. **Store in Key Vault (operator, gated).** Place the **values** into `koreconfigsa`
   under the secret names above using the platform secret-write path (Workload Identity /
   CSI). Never echo a secret; never commit one.
4. **Wire access.** Grant the tenant's Workload Identity least-privilege `get` on only
   its own secrets (RBAC/ABAC). No blanket vault access; never Global Admin.
5. **Rotate.** Certificates auto-rotate; LICK keys + bank secrets rotate on schedule.

## 4. Validation (operator — proves the creds are real)

```bash
# Fail-closed: loads only what exists in Key Vault, runs connect() self-test.
# CONNECTED only on a real authenticated call to US Bank.
python tools/load_bank_credentials.py --bank usbank --self-test
```

A `CONNECTED` result from a live authenticated call is the **only** proof the credentials
are genuine and active. The agent does not and will not assert connectivity itself.

## 5. Fail-closed behaviour

- Missing credentials → `AUTH_CREDENTIALS_MISSING`, connector returns `False` (does not
  fabricate a connection); routed to `korenet-vault-errors`.
- Rejected credentials → `AUTH_FAILED`; no sovereign-override in production (the
  banking-rails override gate is genuinely fail-closed in prod).
- All credential errors carry `correlationId` and are never silently suppressed.
