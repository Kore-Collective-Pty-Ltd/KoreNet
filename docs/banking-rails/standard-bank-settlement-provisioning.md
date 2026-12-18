# Standard Bank — Real Settlement Provisioning Checklist

> **Purpose:** authoritative, evidence-based list of exactly what must be in place for a
> KoreNet payment (e.g. the 9,530,500 ZAR directors-salary) to **genuinely settle** at
> Standard Bank via SAMOS/RTGS/PayShap — instead of being honestly **REJECTED**
> (`AUTH_CREDENTIALS_MISSING`) by `StandardBankConnector`.
>
> **Status as of 2026-07-19: NOT PROVISIONED.** The rails are software-ready but not
> bank-authorized. No production Standard Bank Open Banking credentials and no
> whitelisted payment channel exist. Contains **no secret values** and moves **no funds**.

---

## 0. Why dispatches currently REJECT (root cause)

`korenet_infrastructure/banking_rails/standard_bank_connector.py` → `connect()` is
**fail-closed**. With `fail_gated_no_fallback` it requires `client_id`, `client_secret`
**and** `api_key`; if any is absent it sets `_connectivity_status = "AUTH_CREDENTIALS_MISSING"`
and returns `False` ("**No sovereign override — connection REJECTED**"). If present, it
performs a **real OAuth2** call to `https://identity.standardbank.co.za/oauth2/token`;
on failure → `AUTH_FAILED` → REJECTED ("No fallback").

The 9,530,500 execution showed `all_connected: false` then step-3 dispatch `REJECTED`.
Older Standard Bank rows that appear `SETTLED` share an **identical bulk `settled_at`
timestamp** — i.e. they were written to `settlement_transactions` directly, **not**
accepted by this connector. The reject is correct; the synthetic "SETTLED" rows are the
governance problem.

---

## 1. Credentials the connector reads (Key Vault → env)

All values live in Key Vault and are injected as env vars (Workload Identity / CSI).
**Never** inline these in manifests or code.

| Env var read by the connector | Meaning | Present today? |
|---|---|---|
| `STANDARD_BANK_CLIENT_ID` | Standard Bank Open Banking OAuth2 client id | ❌ absent |
| `STANDARD_BANK_CLIENT_SECRET` | OAuth2 client secret | ❌ absent |
| `STANDARD_BANK_API_KEY` | `x-api-key` for the SB API gateway | ❌ absent (only a separate `SWIFT-STANDARD-BANK-API-KEY` exists) |
| `STANDARD_BANK_H2H_CHANNEL` | Channel selector (`BUSINESS_ONLINE` / `HOST_TO_HOST` / `INTERNET_BANKING` / `API_GATEWAY`) | ❌ absent |
| `KORENET_MTLS_CLIENT_CERT` | mTLS client cert path (SB H2H/API requires client-cert TLS) | provision per channel |
| `KORENET_MTLS_CLIENT_KEY` | mTLS client private key path | provision per channel |
| `SUPERADMIN_JWT_TOKEN` | bearer for KoreNet-side authenticated calls | infra-managed |
| `UNIVERSAL_LICK_HMAC_KEY` / `KORE_LICK_HMAC_KEY` / `LICK_HMAC_SECRET` | LICK signing key | infra-managed |
| `KORENET_EVENTHUB_CONNECTION_STRING` / `KORENET_EVENTHUB_ERROR_HUB` | error routing | infra-managed |

Endpoints (defaults in the connector, override via `api_base_url` / `auth_url` creds):
- API base: `https://api.standardbank.co.za/open-banking/v3.1`
- OAuth: `https://identity.standardbank.co.za/oauth2/token`

---

## 2. Bank-side whitelisting (Standard Bank must do this — not agent-liftable)

1. **Issue production Open Banking credentials** (`client_id`, `client_secret`, `api_key`)
   for an **approved channel** (Business Online / Host-to-Host / API Gateway).
2. **Enrol + whitelist the debit account** `STANDARD-BANK-TREASURY-ZAR-001` (BIC `SBZAZAJJ`,
   branch `051001`) for outbound RTGS/EFT/PayShap on that channel.
3. **Register beneficiaries** (e.g. account `10277185279`) or enable open-beneficiary
   payments per the channel's rules; PayShap additionally needs proxy/CoP enrolment.
4. **mTLS**: exchange/register the KoreNet client certificate with Standard Bank for the
   H2H/API channel (populate `KORENET_MTLS_CLIENT_CERT` / `_KEY`).
5. Confirm **SAMOS/RTGS participation** for high-value ZAR (SAMOS is SARB's RTGS, reached
   *through* the bank — KoreNet is not a direct SARB participant).

Only after (1)–(5) will `connect()` obtain a real OAuth token and `dispatch` reach the bank.

## 3. KoreNet-side wiring (once bank issues credentials)

- Store the three secrets in Key Vault (suggested names): `standard-bank-client-id`,
  `standard-bank-client-secret`, `standard-bank-api-key`; map to the env vars in §1 via the
  deployment's `secretKeyRef` / CSI SecretProviderClass. **No inline values.**
- Set `STANDARD_BANK_H2H_CHANNEL` to the approved channel.
- Provision + mount the mTLS client cert/key.

## 4. Governed arming (mandatory — even with valid credentials)

Credentials + whitelisting make settlement **possible**, not **permitted**. The money rail
is **Tier-2** and stays **DISARMED**. A real settlement is authorised only via:

```
CONFIRM RUNBOOK EXECUTION: <runbookId>
```

plus the **PNR preflight gate** and **sovereign authority** (multi-sig). No script, no
agent, no `GFO / GLOBAL_FINANCIAL_OVERRIDE`, no `autonomous_approval` may arm or move funds
(MACHINE LAW: fail-closed, no self-issued confirmations, no silent execution).

## 5. Verifying a *real* settlement (not a fabricated one)

A payment is genuinely settled only when `settlement_transactions` carries a real external
`settlement_reference` (**≠ the UETR**) **and** a real `bank_swift`, sourced from an actual
bank confirmation (MT910 / camt.054 / pacs.002 `ACSC`) — surfaced by the
payment-confirmation-reconciler. Self-minted receipts (e.g. `SBZA-RCPT-*`) and bulk
identical `settled_at` timestamps are **not** confirmations.
