# Citibank — CitiConnect / CitiDirect BE API Onboarding

**Goal:** obtain real, Citi-issued API credentials so
`korenet_infrastructure/banking_rails/citibank_connector.py` can authenticate
to Citi and submit ISO 20022 `pacs.008` instructions.

> Credentials are issued **by Citi**, not by KoreNet. No KoreNet endpoint,
> override, or `credentials/issue` call can create them.

---

## 1. What KoreNet integrates against

| Item | Value |
|------|-------|
| Product | CitiConnect® API (Treasury & Trade Solutions) / CitiDirect BE |
| Connector | `korenet_infrastructure/banking_rails/citibank_connector.py` |
| Default API base | `https://citiconnect.citigroup.com/api/v2` (override: `CITIBANK_API_BASE_URL`) |
| Default OAuth URL | `https://citiconnect.citigroup.com/oauth2/token` (override: `CITIBANK_AUTH_URL`) |
| Auth model | OAuth2 client-credentials **+ optional mutual TLS (mTLS)** client certificate |
| Message format | ISO 20022 `pacs.008.001.08` (MT103 is hard-blocked at the connector) |
| BIC / ABA | `CITIUS33` / `021000089` |

CitiConnect supports both **API channel** (REST/JSON + OAuth2, optionally mTLS)
and **file/host-to-host** (PGP-signed/encrypted ISO 20022 over SFTP or AS2).
KoreNet's connector targets the API channel.

## 2. What Citi issues during onboarding

1. **CitiConnect Programme registration** for the legal entity (here: Kore
   Collective Pty Ltd, entity ID `2020/118214/07`) against the Citi account.
2. **OAuth2 client credentials** — a `client_id` and `client_secret`.
3. **API key** (CitiConnect API gateway key).
4. **mTLS client certificate** — Citi signs a CSR you submit; you receive the
   client cert + the Citi CA bundle to trust. (Required when
   `CITIBANK_MTLS_REQUIRED=1`.)
5. **PGP key exchange** (only if you also enable the file channel).

## 3. Onboarding steps (operator / treasury, not the agent)

1. Engage your **Citi TTS Relationship Manager / Implementation Manager** for the
   account behind `CITI-NY-TREASURY-ACCOUNT` and request **CitiConnect API**
   enablement for the entity.
2. Complete Citi's **CitiConnect onboarding pack**: entity KYC, authorised
   signatories, the accounts to expose, and the services (Payments Initiation /
   `pacs.008`, Reporting, Payment Status `pacs.002`).
3. Choose the **API channel** and indicate whether mTLS is mandated (recommended
   for payment initiation). Generate a CSR on hardware/HSM where possible and
   submit it; Citi returns the signed client certificate and CA bundle.
4. Citi provisions **UAT (sandbox)** first: `client_id`, `client_secret`,
   `api_key`, UAT base URL. Validate end-to-end in UAT.
5. After UAT sign-off, Citi issues **production** credentials and the production
   base URL.

## 4. Where to store the issued credentials (Azure Key Vault `koreconfigsa`)

Store **values** in Key Vault only (never in the repo or chat). The connector
reads the env vars below; `Tools/load_bank_credentials.py` maps the Key Vault
secret names to those env vars.

| Connector env var | Key Vault secret name(s) | Notes |
|-------------------|--------------------------|-------|
| `CITIBANK_CLIENT_ID` | `CITIBANK-CLIENT-ID` | OAuth2 client id |
| `CITIBANK_CLIENT_SECRET` | `CITIBANK-CLIENT-SECRET` | OAuth2 client secret |
| `CITIBANK_API_KEY` | `CITIBANK-API-KEY` (fallback `CITI-FEDWIRE-API-KEY`) | CitiConnect gateway key |
| `CITIBANK_API_BASE_URL` | `CITI-FEDWIRE-ENDPOINT` | optional base URL override |
| `CITIBANK_MTLS_CLIENT_CERT_PATH` | *(file path; cert from KV/secret store)* | required if mTLS |
| `CITIBANK_MTLS_CLIENT_KEY_PATH` | *(file path)* | required if mTLS |
| `CITIBANK_TLS_CA_BUNDLE` | *(file path; Citi CA)* | required if mTLS |
| `CITIBANK_OPERATOR_APPROVAL_SECRET` | `CITIBANK-OPERATOR-APPROVAL-SECRET` | operator approval HMAC |

### Current vault state (names only)

`CITI-FEDWIRE-API-KEY`, `CITI-FEDWIRE-API-SECRET`, `CITI-FEDWIRE-ENDPOINT`
(host `api.citibank.com`), `CITI-NY-TREASURY-ACCOUNT`, and
`CITIBANK-OPERATOR-APPROVAL-SECRET` exist. The endpoint host is a real Citi
domain, but **only a successful authenticated call to Citi proves the
key/secret are genuinely Citi-issued and active** — that is the operator's
validation step (Section 5), not something the agent can or will assert.

## 5. Validate (operator)

```bash
# Loads creds from Key Vault (fail-closed; sets nothing if absent), then runs
# the connector connect() self-test. connect() returns False with
# AUTH_CREDENTIALS_MISSING if creds absent, AUTH_FAILED if Citi rejects them,
# and CONNECTED on real success.
python Tools/load_bank_credentials.py --bank citibank --self-test
```

A `CONNECTED` status here is the **only** honest proof the credentials are real
and live. Anything short of a real OAuth2 token from Citi is treated as failure.
