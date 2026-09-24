# FNB (First National Bank / FirstRand) — Enterprise API Onboarding

**Goal:** obtain real, FNB-issued API credentials so
`korenet_infrastructure/banking_rails/fnb_connector.py` can authenticate and
submit payment instructions.

> Credentials are issued **by FNB / FirstRand**, not by KoreNet.

---

## 1. What KoreNet integrates against

| Item | Value |
|------|-------|
| Connector | `korenet_infrastructure/banking_rails/fnb_connector.py` |
| Default API base | `https://api.fnb.co.za/payments/v1` (override: `FNB_API_BASE`) |
| Default OAuth URL | `https://api.fnb.co.za/oauth2/token` (override: `FNB_AUTH_URL`) |
| Auth model | OAuth2 client-credentials |
| BIC | `FIRNZAJJ` |
| Domestic rails | PASA EFT / RTC / PayShap (per `config/banks/fnb.yaml`) |

FNB exposes enterprise integration through **FNB Online Banking Enterprise™
(OBE) / Connect: Direct / host-to-host**, and developer/API programmes via the
FirstRand/FNB API ecosystem. The exact product depends on whether you need
host-to-host file submission or a REST API; confirm with your FNB Enterprise
banker which channel backs the `client_id`/`client_secret` they issue.

## 2. What FNB issues during onboarding

1. **Enterprise / API channel enablement** for the entity and the FNB account.
2. **OAuth2 client credentials** — `client_id` + `client_secret` (or the
   equivalent API consumer key/secret for the FNB developer programme).
3. **Channel configuration** — host-to-host profile or API consumer
   registration, with the confirmed base/auth URLs and scopes.

## 3. Onboarding steps (operator / treasury, not the agent)

1. Engage your **FNB Enterprise / Commercial banker** and request **API / host-
   to-host** enablement for the account. (The `FNB-PORTAL-CREDENTIALS-UPLOAD-
   TOKEN` already in the vault relates to portal credential upload, not API
   auth — clarify with FNB which product you are enabling.)
2. Complete FNB's enterprise onboarding/FICA for the entity and authorised
   users; specify the payment services and limits.
3. Register the API consumer / host-to-host profile and obtain
   `client_id` + `client_secret`. Confirm the production base/auth URLs.
4. Validate in FNB's sandbox/UAT if offered, then move to production.

## 4. Where to store the issued credentials (Azure Key Vault `koreconfigsa`)

| Connector env var | Key Vault secret name | Notes |
|-------------------|-----------------------|-------|
| `FNB_CLIENT_ID` | `FNB-CLIENT-ID` | OAuth2 client id |
| `FNB_CLIENT_SECRET` | `FNB-CLIENT-SECRET` | OAuth2 client secret |
| `FNB_API_BASE` | *(env override; confirm with FNB)* | optional |
| `FNB_AUTH_URL` | *(env override; confirm with FNB)* | optional |

### Current vault state (names only)

Only `FNB-PORTAL-CREDENTIALS-UPLOAD-TOKEN` exists — that is **not** an OAuth
client credential. `FNB-CLIENT-ID` / `FNB-CLIENT-SECRET` are **absent**, so the
connector cannot authenticate until FNB issues them and they are stored here.

### Production fail-gate note

`fnb_connector.py` blocks its "sovereign override" token path when
`ASPNETCORE_ENVIRONMENT=production` unless `KORENET_SOVEREIGN_OVERRIDE_ALLOWED`
is explicitly set — and that override does **not** authenticate to FNB, it only
governs an internal KoreNet path. Real money movement requires genuine FNB OAuth
credentials; the override is not a substitute and must stay off in production.

## 5. Validate (operator)

```bash
python tools/load_bank_credentials.py --bank fnb --self-test
```

A real OAuth2 token from `https://api.fnb.co.za/oauth2/token` is the only honest
proof of integration.
