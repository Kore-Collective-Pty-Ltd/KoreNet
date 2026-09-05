# US Bank — Technical Integration

**Tenant:** `usbank` · **Host:** `usbank.bank.korenet.cloud` · **Version:** v777

> Integration reference for connecting US Bank to KoreNet. Endpoints under
> `usbank.bank.korenet.cloud` are provisioned by the gated runbook (doc 06); external
> bank endpoints are placeholders the operator verifies.

---

## 1. Endpoints (tenant plane)

| Surface | URL | Auth |
|---|---|---|
| Tenant portal | `https://usbank.bank.korenet.cloud/` | Entra + M365 SSO, Conditional Access |
| Tenant API (REST) | `https://usbank.bank.korenet.cloud/api/v1` | JWT (`aud korenet-fleet`, RS256) + mTLS |
| Health / readiness | `https://usbank.bank.korenet.cloud/healthz` · `/readyz` | none (liveness only) |
| Webhooks (inbound) | `https://usbank.bank.korenet.cloud/api/v1/webhooks/<source>` | HMAC-verified + mTLS |
| MCP (bank plane) | `https://mcp-bank.korenet.cloud/mcp` | mTLS + JWT + LICK |

Ingress follows the existing `<tenant>.bank.korenet.cloud` pattern with TLS 1.3
termination + WAF; plain HTTP is tunnel-only, never public.

## 2. Transport & security posture

- **mTLS** on every service-to-service hop (min TLS 1.3, client cert required; issuing CA
  in Key Vault, per-tenant cert via Workload Identity).
- **JWT** RS256, issuer `https://auth.korenet.cloud`, audience `korenet-fleet` (signing
  key in Key Vault).
- **LICK-HMAC** signature on tool/API calls (`X-Kore-LICK-Signature` / `-Timestamp` /
  `-Nonce`), anti-replay.
- **Correlation:** every request carries `X-Correlation-Id` (+ `X-Causation-Id`);
  propagated end-to-end via W3C TraceContext.

## 3. Message contracts (ISO 20022)

| Flow | Message | Direction |
|---|---|---|
| Payment initiation | `pacs.008.001.08` | US Bank → KoreNet → rail |
| Payment status | `pacs.002` | rail → KoreNet → US Bank |
| Statement/reporting | `camt.05x` | rail → KoreNet → US Bank |

`MT103` is hard-blocked at the connector; use `pacs.008`. All amounts use exact decimal
money (no rounding); validation failures fail explicitly.

## 4. Integration channels

1. **API channel (recommended):** REST/JSON + OAuth2 client-credentials to the bank,
   optionally mTLS, via the `usbank` banking-rails connector.
2. **File/host-to-host (optional):** PGP-signed/encrypted ISO 20022 over SFTP/AS2, if the
   bank mandates it.

Connector location: `korenet_infrastructure/banking_rails/usbank_connector.py` (created
during the gated build step, following the CitiConnect connector pattern — fail-closed,
no sovereign-override fabrication in production).

## 5. Environment variables (values come from Key Vault — doc 05)

| Env var | Purpose |
|---|---|
| `USBANK_API_BASE_URL` | Bank API base (verified) |
| `USBANK_AUTH_URL` | Bank OAuth2 token endpoint |
| `USBANK_CLIENT_ID` / `USBANK_CLIENT_SECRET` | OAuth2 client credentials (bank-issued) |
| `USBANK_API_KEY` | Bank API gateway key (if applicable) |
| `USBANK_MTLS_CLIENT_CERT_PATH` / `_KEY_PATH` / `USBANK_TLS_CA_BUNDLE` | mTLS material |
| `USBANK_MTLS_REQUIRED` | `1` to mandate mTLS on payment initiation |
| `USBANK_OPERATOR_APPROVAL_SECRET` | operator approval HMAC (gated execution) |

Never set these inline. They are loaded from Key Vault `koreconfigsa` by
`Tools/load_bank_credentials.py` (fail-closed: sets nothing if a secret is absent).

## 6. Validation (operator self-test)

```bash
# Loads creds from Key Vault (fail-closed), runs the connector connect() self-test.
# CONNECTED only on a real authenticated call to the bank; AUTH_FAILED if rejected;
# AUTH_CREDENTIALS_MISSING if absent. The agent never asserts CONNECTED itself.
python Tools/load_bank_credentials.py --bank usbank --self-test
```

## 7. Observability

OTel spans + `correlationId`/`causationId` on every hop; metrics (performance/cost/
security) export to App Insights → Grafana/Fabric; dashboards surface in the tenant
portal + Teams. Errors route to the mapped topics (payment/settlement/compliance/infra/
vault) — never suppressed.
