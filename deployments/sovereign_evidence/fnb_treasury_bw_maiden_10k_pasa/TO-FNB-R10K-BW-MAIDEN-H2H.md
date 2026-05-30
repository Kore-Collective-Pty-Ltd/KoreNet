# To: First National Bank � KoreNet R10,000 ZAR RTC (H2H)

**From:** Kore Collective / KoreNet Operations  
**Date:** 2026-05-26  
**Purpose:** Complete host-to-host settlement for an already-booked KoreNet treasury payment (ledger SETTLED; bank rail pending).

---

## Payment instruction (domestic ZAR RTC)

| Field | Value |
|--------|--------|
| **Amount** | ZAR 10,000.00 |
| **Settlement** | T+0 / RTC (BankservAfrica) |
| **Debtor (sender)** | Kore Collective Pty Ltd |
| **Debtor account** | 62792142095 |
| **Debtor bank** | FNB (FIRNZAJJ), branch 250655 |
| **Creditor (beneficiary)** | BW Maiden |
| **Creditor account** | 63143136273 |
| **Creditor bank** | FNB (FIRNZAJJ), branch 250655 |
| **Reference** | KC-FNB-BW-MAIDEN-10K-PASA-T0 |
| **KoreNet Kore ID** | KORE-FNB-10K-A0EAD0FBFF |
| **UETR** | 2e95ab24-459c-4914-b281-b3f828af3b89 |
| **KoreNet correlation** | SOV-FNB-BW-10K-A75CC6F02774 |

Please confirm which **FNB API product** applies for this **domestic FNB?FNB RTC** payment (we do not require cross-border ISO20022 if a domestic instant API is the correct subscription).

---

## KoreNet API credentials request

Register KoreNet on the **FNB Integration Channel** and provide:

1. **client_id** and **client_secret** (OAuth2 client credentials)
2. Confirmed **API base URL** (production)
3. Confirmed **scope** for domestic RTC / ISO20022 as applicable
4. Webhook signing secret for pain.002 / pacs.002 (optional at go-live)

**Secure credential return (preferred):**  
FNB relationship team uploads via KoreNet portal (one-time upload token from KoreNet operator):

- Portal: `https://elite.korenet.cloud/fnb-credentials`
- Operator will supply upload token separately (not in this document)

**Alternative:** FNB provisions credentials directly into KoreNet Azure Key Vault `koreconfigsa`:

- `FNB-CLIENT-ID`
- `FNB-CLIENT-SECRET`
- `FNB-API-BASE-URL` (e.g. `https://api.fnb.co.za`)

---

## KoreNet technical endpoints (for FNB integration team)

| Item | URL |
|------|-----|
| Integration pack (JSON) | `https://api.korenet.cloud/api/v1/fnb/portal/integration` |
| FNB portal (operator) | `https://fnb.korenet.cloud` (DNS may use `https://elite.korenet.cloud` interim) |
| ISO20022 initiate | `POST https://api.korenet.cloud/api/v1/fnb/iso20022/initiate` |
| pain.002 webhook | `POST https://api.korenet.cloud/api/v1/fnb/iso20022/inbound/pain002` |
| pacs.002 webhook | `POST https://api.korenet.cloud/api/v1/fnb/iso20022/inbound/pacs002` |
| FNB OAuth token URL | `https://api.fnb.co.za/auth/oauth2/token` |
| FNB registration | https://www.fnb.co.za/integration-channel/index.html |

**Webhook header:** `X-FNB-Webhook-Secret` (value agreed out of band)

---

## KoreNet status

- Internal ledger: **SETTLED**, **glPosted=true** for UETR above.
- FNB H2H: **pending** � awaiting FNB OAuth credentials on production API.
- PayShap RTC submit path: production backend flag `PAYSHAP_PRODUCTION_BACKEND_UNAVAILABLE` (separate KoreNet ops item).

---

## Contact

KoreNet operator: bryan@korenet.cloud  
Do not send client secrets by email; use the secure portal or Key Vault provisioning above.
