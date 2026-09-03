# Morgan Stanley — Banking API Onboarding

**Goal:** obtain real, Morgan Stanley-issued API credentials so
`korenet_infrastructure/banking_rails/morgan_stanley_connector.py` can
authenticate and submit ISO 20022 `pacs.008` instructions.

> Credentials are issued **by Morgan Stanley**, not by KoreNet. The repo's own
> `deployments/sovereign_evidence/morgan_stanley_credentials/RETRIEVAL_GUIDE.md`
> already records that the expected MS secrets were **not** found in the vaults
> and that an "Operator must create or locate MS-specific secrets before
> production internet banking."

---

## 1. What KoreNet integrates against

| Item | Value |
|------|-------|
| Connector | `korenet_infrastructure/banking_rails/morgan_stanley_connector.py` |
| Default API base | `https://api.morganstanley.com/banking/v1` (override: `MORGAN_STANLEY_API_BASE_URL`) |
| Default OAuth URL | `https://api.morganstanley.com/oauth2/token` (override: `MORGAN_STANLEY_AUTH_URL`) |
| Auth model | OAuth2 client-credentials **+ optional mTLS** |
| Message format | ISO 20022 `pacs.008` (MT103 hard-blocked at the connector) |
| BIC | `MSNYUS33` |

Morgan Stanley does not run a broad public open-banking API like a retail bank.
API access is provisioned per institutional relationship through the bank's
**Treasury / Institutional Securities** technology onboarding, and the precise
endpoints/scopes are defined by MS during that process. Treat the default URLs
above as overridable placeholders that MS will confirm or replace.

## 2. What Morgan Stanley issues during onboarding

1. **Institutional API enablement** for the entity and the account
   (treasury nostro account, e.g. `9401238847` referenced in the retrieval
   guide).
2. **OAuth2 client credentials** — `client_id` + `client_secret`.
3. **API key** for the MS API gateway.
4. **mTLS client certificate** (if MS mandates it for payment initiation) —
   submit a CSR; MS returns the signed cert + CA bundle.
5. **Confirmed production base/auth URLs and scopes.**

## 3. Onboarding steps (operator / treasury, not the agent)

1. Engage your **Morgan Stanley coverage / Relationship Manager** (the retrieval
   guide lists bank officer Abbas Baqueri and RM mailbox
   `wealth.management@morganstanley.com`) and request **banking API** access for
   the institutional account.
2. Complete MS's institutional onboarding/KYC for the entity and authorised
   signatories; specify the services needed (payment initiation `pacs.008`,
   status `pacs.002`, reporting).
3. Agree the auth model (OAuth2, and whether mTLS is mandatory). Submit a CSR if
   mTLS is required.
4. Validate in MS's **UAT/sandbox** with the issued non-prod credentials and
   the UAT base URL.
5. On UAT sign-off, MS issues **production** credentials and confirms the
   production base/auth URLs.

## 4. Where to store the issued credentials (Azure Key Vault `koreconfigsa`)

| Connector env var | Key Vault secret name(s) | Notes |
|-------------------|--------------------------|-------|
| `MORGAN_STANLEY_CLIENT_ID` | `MORGAN-STANLEY-CLIENT-ID` | OAuth2 client id |
| `MORGAN_STANLEY_CLIENT_SECRET` | `MORGAN-STANLEY-CLIENT-SECRET` | OAuth2 client secret |
| `MORGAN_STANLEY_API_KEY` | `MORGAN-STANLEY-API-KEY` | gateway key |
| `MORGAN_STANLEY_API_BASE_URL` | *(env override; confirm with MS)* | optional |
| `MORGAN_STANLEY_AUTH_URL` | *(env override; confirm with MS)* | optional |
| `MORGAN_STANLEY_MTLS_CLIENT_CERT_PATH` | *(file path; cert from secret store)* | if mTLS |
| `MORGAN_STANLEY_MTLS_CLIENT_KEY_PATH` | *(file path)* | if mTLS |
| `MORGAN_STANLEY_OPERATOR_APPROVAL_SECRET` | `MORGAN-STANLEY-OPERATOR-APPROVAL-SECRET` | operator approval HMAC |

### Current vault state (names only)

**None of the Morgan Stanley credential secrets exist** in `koreconfigsa`
(`MORGAN-STANLEY-CLIENT-ID`, `-CLIENT-SECRET`, `-API-KEY` are absent). This is
the hard blocker: until MS issues credentials and they are stored here, the
connector will return `AUTH_CREDENTIALS_MISSING`.

> Note: an older bootstrap (`scripts/morgan_stanley/bootstrap_pappas_gfo36_env.py`)
> falls back to mapping `MORGAN_STANLEY_*` from `CITI-FEDWIRE-API-KEY/SECRET`.
> That is a **cross-wiring of Citi credentials into the MS connector** and must
> not be treated as real MS access — MS will reject Citi credentials. The loader
> in `tools/load_bank_credentials.py` does **not** do this; it only maps genuine
> `MORGAN-STANLEY-*` secrets.

## 5. Validate (operator)

```bash
python tools/load_bank_credentials.py --bank morgan_stanley --self-test
```

`CONNECTED` is the only honest proof. Until then, MS remains **not integrated**.
