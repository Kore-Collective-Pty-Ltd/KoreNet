# Standard Bank — Dual-Rail (Sandbox + Production) Onboarding

> Status: onboarding runbook. Both rails are **fail-closed** and require the
> Standard Bank tenant's credentials to be **captured** before they operate.
> Production stays **ready-but-not-transmitting** until explicitly armed — no
> money moves until a live SWIFT/ISO 20022 gateway is deliberately wired and the
> production rail is armed through the governed runbook path.

KoreNet **hosts the Standard Bank tenant**. Standard Bank connects _into_ KoreNet's
rails; the credentials, mTLS certificate, and JWT described here are the ones
**KoreNet issues to the Standard Bank tenant** so it can authenticate to those
rails. (Credentials for calling the real upstream `api.standardbank.co.za` can
only be issued by Standard Bank and are captured separately via the same portal
endpoint once Standard Bank provides them.)

The tenant hosts live on the per-bank `*.bank.korenet.cloud` domain and are
**modelled on the `tenant.korenet.cloud` tenant-platform**: same nginx hardening,
wildcard TLS (`wildcardcloudcert-fullchain`), and `/api/v1` + `/healthz` +
`/readyz` path structure, routed to the shared `tenant-platform` control-plane
service. See `services/tenant-platform/standardbank-tenant.yaml`.

---

## 1. The two rails

| Rail | Host | KV alias prefix (`koreconfigsa`) | Transmit posture |
|------|------|----------------------------------|------------------|
| **Sandbox** | `sandbox.standardbank.bank.korenet.cloud` | `STANDARD-BANK-SANDBOX-*` | Armed (safe, non-production) |
| **Production** | `standardbank.bank.korenet.cloud` | `STANDARD-BANK-*` | Ready, **not transmitting** until armed |

Both rails resolve their credentials independently through
`StandardBankApiCredentialResolver` and are guarded by
`EnsureOAuthConfigured(configuration, rail)` — each rail throws (fail-closed)
until **its own** `CLIENT-ID`, `CLIENT-SECRET`, and `API-KEY` are captured.

Tenant ingress lives in `services/tenant-platform/standardbank-tenant.yaml`
(modelled on the `tenant-platform` ingress).

---

## 2. Credential capture (required for BOTH rails)

Capture is confirmation-phrase gated and audited. Each rail is captured once.

**Endpoint:** `POST /api/v1/standardbank/h2h/credentials`
**Status:** `GET /api/v1/standardbank/h2h/credentials/status` (now reports both rails)
**Confirmation phrase (exact):** `CONFIRM STANDARD BANK PORTAL CREDENTIALS`

Request body (repeat once per rail):

```json
{
  "rail": "sandbox",
  "clientId": "<issued client id>",
  "clientSecret": "<issued client secret>",
  "apiKey": "<issued api key>",
  "baseUrl": "https://sandbox.standardbank.bank.korenet.cloud",
  "confirmationPhrase": "CONFIRM STANDARD BANK PORTAL CREDENTIALS"
}
```

```json
{
  "rail": "production",
  "clientId": "<issued client id>",
  "clientSecret": "<issued client secret>",
  "apiKey": "<issued api key>",
  "baseUrl": "https://standardbank.bank.korenet.cloud",
  "confirmationPhrase": "CONFIRM STANDARD BANK PORTAL CREDENTIALS"
}
```

On success the values are written to `koreconfigsa` as:

- Sandbox: `STANDARD-BANK-SANDBOX-CLIENT-ID`, `-CLIENT-SECRET`, `-API-KEY`, `-API-BASE-URL`
- Production: `STANDARD-BANK-CLIENT-ID`, `-CLIENT-SECRET`, `-API-KEY`, `-API-BASE-URL`

`status.bothRailsConfigured == true` means both rails have captured credentials.

---

## 3. Credential / cert / token issuance (privileged — run via the script)

The issuance of KoreNet-side material is performed by
`Scripts/Provision-StandardBankDualRails.ps1`. It is **dry-run by default**;
pass `-Execute` to make changes. It never prints secret values and writes an
audit line for every mutation.

It issues:

1. **OAuth client credentials** — a KoreNet-issued `client_id` + high-entropy
   `client_secret` + `api_key` for each rail, stored under the alias prefixes
   above. (If Standard Bank supplies their own, pass them in instead.)
2. **One mTLS client certificate valid for BOTH rails** — a single cert whose
   Subject Alternative Names include `standardbank.bank.korenet.cloud` **and**
   `sandbox.standardbank.bank.korenet.cloud`, stored as the Key Vault
   certificate `standardbank-tenant-mtls` (PFX + public cert alias).
3. **One JWT valid for BOTH rails** — signed with the KoreNet RS256 signing key,
   `aud` covering both rail hosts, bounded expiry. Registered so the auth
   service can re-issue on expiry rather than relying on a static long-lived
   token.

All three land in `koreconfigsa`. See the script header for exact aliases.

---

## 4. M365 user linked to a KoreNet user

The script provisions (in **our** KoreNet / Kore Collective Entra tenant — we
cannot create users inside a real external Standard Bank Microsoft tenant):

- An Entra/M365 user representing the Standard Bank operator identity
  (`UserPrincipalName` supplied at run time).
- A linked KoreNet platform user with the **same** login identity, so a single
  credential drives both the M365 sign-in and the KoreNet portal.

The M365 user is created **without** a stored plaintext password: it uses a
forced-reset temporary password delivered out of band, and the linked KoreNet
user federates to the same Entra identity. No sign-in secret is persisted in the
repo or logs.

---

## 5. Doctrine & safety

- **Fail-closed:** neither rail operates without its captured credentials.
- **No auto-arm of production:** the production rail does not transmit until it
  is armed through the governed runbook path (confirmation phrase + PNR
  preflight). This script does **not** arm production.
- **Auditable:** every capture and every issuance emits an audit event with a
  `correlationId`; secrets are never logged.
- **Reversible:** KV secrets, the mTLS cert, and the Entra user can all be
  revoked/deleted; the sandbox rail is fully non-production.
- **Secrets:** only ever in `koreconfigsa` via Workload Identity — never in
  code, manifests, or env values.
