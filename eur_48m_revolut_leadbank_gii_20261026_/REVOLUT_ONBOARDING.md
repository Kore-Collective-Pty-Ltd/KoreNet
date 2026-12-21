# Revolut Business API — Onboarding

Production access is a manual, approval-gated process run inside the
Revolut Business web app. There is no headless path — a human with
"API & Integrations / Manage API" permission does each step.

Base URLs: sandbox `https://sandbox-b2b.revolut.com`, production `https://b2b.revolut.com`.

## 1. Prerequisites

- Revolut Business account for KORE COLLECTIVE PTY LTD, fully verified.
- User with permissions: API & Integrations → Manage Integrations / Manage API.
- For EUR 48.25M: a named account manager / prior limits discussion —
  default API limits are far below this band.

## 2. Generate the API certificate (operator machine)

```bash
openssl genrsa -out private_key.pem 2048
openssl req -new -x509 -key private_key.pem -out publiccert.cer -days 730 \
  -subj "/CN=KoreCollective-Business-API"
```

- `private_key.pem` → store in `koreconfigsa` as `revolut-private-key-pem` (never in repo).
- `publiccert.cer` → pasted into the console in step 3.

## 3. Register the application

Revolut Business web app → gear icon → **APIs → Business API → API Certificates → Add API certificate**:

- paste full `publiccert.cer` contents (incl. BEGIN/END lines)
- set OAuth redirect URI (e.g. `https://localhost` or your callback domain — the
  domain must match the `iss` used in the client assertion)
- console issues a **client_id** → store as `koreconfigsa:revolut-client-id`

## 4. Consent + tokens

1. Build client assertion JWT (RS256, `aud=https://revolut.com`,
   `iss=<redirect domain>`, `sub=<client_id>`) — `revolut_client.build_client_assertion`.
2. Open `build_consent_url()` output in browser → approve in Business app →
   redirect returns `?code=...`.
3. `client.exchange_code(code)` → `access_token` + `refresh_token`.
   Store both in `koreconfigsa` (`revolut-access-token`, `revolut-refresh-token`).
4. Record the EUR source account id from `GET /accounts` →
   `koreconfigsa:revolut-eur-account-id`.

## 5. Sandbox first

Repeat 2–4 against sandbox (`REVOLUT_ENV=sandbox`) and run
`execute_transfer.py --dry-run` + a nominal `--execute` to a test
counterparty before any production attempt.

## 6. Amount-band reality check

- `POST /pay` at EUR 48.25M will sit in **compliance review** — that is the
  control working, not a fault. Pre-clear via your Revolut manager with the
  compliance pack.
- International transfer to a US Lead Bank account: confirm currency
  handling (EUR→USD) and fee option (`OUR` recommended so the beneficiary
  receives the full amount).
- API payment limits are per-account and configurable only by Revolut —
  raise before execution day, not during.
