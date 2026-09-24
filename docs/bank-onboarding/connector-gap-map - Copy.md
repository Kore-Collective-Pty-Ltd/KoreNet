# Connector Gap Map — where the self-issued flow ends and the real bank call begins

This explains, per bank, the boundary between **inbound KoreNet-self-issued
auth** (which is real but only protects KoreNet's own endpoints) and the
**outbound call to the real bank** (which requires bank-issued credentials).

---

## The two distinct auth surfaces

### A. Inbound — KoreNet self-issued `X-API-Key` (NOT a bank credential)

- `KoreNet.API/Middleware/BofaApiKeyAuthenticationMiddleware.cs` validates an
  inbound `X-API-Key` header for requests to KoreNet's **own** bank-branded
  subdomains (`*.bank.korenet.cloud`, `boa.korenet.cloud`, etc.).
- `KoreNet.API/Controllers/TreasuryIntegrationCredentialsController.cs`
  (`/api/v1/treasury/credentials/issue`) **mints these internal keys** — it
  returns Key Vault *reference placeholders* (e.g.
  `<KV:SOVEREIGN-…-API-KEY-ID>`) and locally generated ids
  (`RandomNumberGenerator.GetBytes(...)`). It contains no `HttpClient` and never
  contacts Citi, Morgan Stanley, or FNB.
- The "sovereign stack override" toggles (`KORENET_SOVEREIGN_STACK_OVERRIDE`,
  `KORENET_MTLS_SUPERADMIN_OVERRIDE`, FNB's `KORENET_SOVEREIGN_OVERRIDE_ALLOWED`)
  only add headers or govern internal paths. **They cannot make a real bank
  issue or accept credentials**, and FNB explicitly blocks its override in
  production.

> Net: everything on surface A is KoreNet authenticating callers **to itself**.
> It is not, and cannot become, authentication of KoreNet **to** a real bank.

### B. Outbound — the real bank connectors (require bank-issued credentials)

The connectors below are the real outbound path. They are already built, target
the real bank hosts, do real OAuth2 client-credentials auth (optionally mTLS),
and **fail closed** — no stub, no simulation fallback.

```
PaymentRequest
   │
   ▼
rail_dispatcher.py ──► <Bank>Connector.connect(credentials)
                           │  reads CLIENT_ID / CLIENT_SECRET / API_KEY
                           │  from env (← Key Vault via load_bank_credentials.py)
                           ▼
                   missing creds ─────► return False, status AUTH_CREDENTIALS_MISSING   ◄── current state
                           │
                   creds present
                           ▼
                   _authenticate() ──► POST <bank>/oauth2/token  (REAL bank call)
                           │
                   bank rejects ─────► AUTH_FAILED (hard reject)
                           │
                   bank issues token
                           ▼
                   initiate_payment() ──► POST <bank>/payments  (REAL pacs.008)
```

---

## Per-bank boundary + current blocker

| Bank | Connector entry where real call starts | What's present | The gap (blocker) |
|------|----------------------------------------|----------------|-------------------|
| **Citibank** | `citibank_connector.py` → `connect()` → `_authenticate()` POST to `citiconnect.citigroup.com/oauth2/token` | `CITI-FEDWIRE-API-KEY/SECRET/ENDPOINT` (host `api.citibank.com`), operator-approval secret | Whether those secrets are genuinely **Citi-issued and active** is unverified; proven only by a real `CONNECTED` auth. mTLS material not confirmed present. |
| **Morgan Stanley** | `morgan_stanley_connector.py` → `connect()` → `_authenticate()` POST to `api.morganstanley.com/oauth2/token` | nothing | **No MS credentials in the vault at all.** Full onboarding required. |
| **FNB** | `fnb_connector.py` → `connect()` → `_authenticate()` POST to `api.fnb.co.za/oauth2/token` | `FNB-PORTAL-CREDENTIALS-UPLOAD-TOKEN` only (not OAuth creds) | No `FNB-CLIENT-ID/SECRET`. Onboarding required. |

## What closes each gap (in order)

1. **Bank onboarding** → bank issues `client_id` / `client_secret` / `api_key`
   (+ mTLS cert if mandated). See the per-bank onboarding docs in this folder.
2. **Store** the issued values in Azure Key Vault `koreconfigsa` under the
   documented secret names.
3. **Load** them with `tools/load_bank_credentials.py` (fail-closed: it sets a
   connector env var only when the real secret exists; otherwise reports
   `MISSING` and the connector's own gate trips).
4. **Validate** with the connector self-test in each onboarding doc. A
   `CONNECTED` status (real OAuth2 token from the bank) is the only honest proof.
5. **Money movement** itself is then triggered by an authorised human operator
   through the gated runbook flow — per `AGENTS.md`, the agent does not execute,
   approve, or reverse payments/settlements.
