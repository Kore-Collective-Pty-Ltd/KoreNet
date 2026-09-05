# Bank API Onboarding — CitiDirect/CitiConnect, Morgan Stanley, FNB Enterprise

This directory documents what is required to obtain **real, bank-issued API
credentials** for three institutions, how those credentials wire into KoreNet's
existing fail-gated connectors, and where the integration currently stops.

> **Honest scope.** There is no "sovereign override" — in KoreNet or anywhere —
> that can make Citi, Morgan Stanley, or FNB *issue* API credentials. Those are
> provisioned only through each bank's own commercial onboarding (legal
> agreement + KYC/entity verification + the bank provisioning a client
> cert / OAuth client / API key on their side). KoreNet's
> `TreasuryIntegrationCredentialsController` (`/api/v1/treasury/credentials/issue`)
> only mints **internal** Key Vault reference placeholders and self-signed IDs
> for KoreNet's own `*.bank.korenet.cloud` subdomains; it never contacts the real
> banks. The connectors below are the *real* outbound path and they **fail
> closed** when bank-issued credentials are absent.

## Contents

| File | Purpose |
|------|---------|
| `citibank-citiconnect-onboarding.md` | How to obtain real CitiConnect / CitiDirect BE API credentials |
| `morgan-stanley-onboarding.md` | How to obtain real Morgan Stanley banking API credentials |
| `fnb-enterprise-onboarding.md` | How to obtain real FNB Enterprise / API credentials |
| `connector-gap-map.md` | Per-bank: where the self-issued `X-API-Key` flow ends and the real outbound bank call begins |

## Connector status (already built, real, fail-gated)

All three connectors already exist, target the **real** bank endpoints, perform
real OAuth2 client-credentials authentication, and reject hard when credentials
are missing or auth fails. They contain **no stubs and no simulation fallback**.

| Bank | Connector | Real endpoint (default) | Auth | Fail-closed status code |
|------|-----------|-------------------------|------|--------------------------|
| Citibank N.A. | `korenet_infrastructure/banking_rails/citibank_connector.py` | `https://citiconnect.citigroup.com/api/v2` | OAuth2 client credentials (+ optional mTLS) | `AUTH_CREDENTIALS_MISSING` / `AUTH_FAILED` |
| Morgan Stanley Bank, N.A. | `korenet_infrastructure/banking_rails/morgan_stanley_connector.py` | `https://api.morganstanley.com/banking/v1` | OAuth2 client credentials (+ optional mTLS) | `AUTH_CREDENTIALS_MISSING` / `AUTH_FAILED` |
| FNB (FirstRand) | `korenet_infrastructure/banking_rails/fnb_connector.py` | `https://api.fnb.co.za/payments/v1` | OAuth2 client credentials | hard `ConnectionError`; sovereign override **blocked in production** |

## Current Key Vault credential state (`koreconfigsa`, names only)

Scanned at time of writing. Values are never printed.

| Bank | Secrets present | Real bank-issued credential present? |
|------|-----------------|--------------------------------------|
| Citibank | `CITI-FEDWIRE-API-KEY`, `CITI-FEDWIRE-API-SECRET`, `CITI-FEDWIRE-ENDPOINT` (host `api.citibank.com`), `CITI-NY-TREASURY-ACCOUNT`, `CITIBANK-OPERATOR-APPROVAL-SECRET` | **Unverified.** Names + a real Citi endpoint host exist, but only a successful authenticated call (operator step) proves they are genuinely Citi-issued and active. |
| Morgan Stanley | *(none found)* | **No.** `MORGAN-STANLEY-CLIENT-ID/SECRET/API-KEY` do not exist in the vault. Onboarding required. |
| FNB | `FNB-PORTAL-CREDENTIALS-UPLOAD-TOKEN` only | **No.** This is a portal upload token, not OAuth client credentials. `FNB-CLIENT-ID` / `FNB-CLIENT-SECRET` do not exist. Onboarding required. |

## Loading real credentials once issued

Use the fail-closed loader `Tools/load_bank_credentials.py`. It reads
bank-issued secrets from Azure Key Vault into the exact environment variables
each connector consumes. If a secret is absent it does **not** set the variable
and reports `MISSING`, so the connector's own fail-gate trips — no fabrication,
no placeholders.

```bash
# Names-only readiness check (PRESENT/MISSING per env var; no values printed):
python Tools/load_bank_credentials.py --bank all --check

# Load real creds from Key Vault and run the connector connect() self-test:
python Tools/load_bank_credentials.py --bank citibank --self-test
```
