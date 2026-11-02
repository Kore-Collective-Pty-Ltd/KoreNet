# T Touch Telecoms — Credentials Sheet

**This sheet lists identifiers and how each secret reaches you. It contains no
secret values.** Secrets go to your nominated operator over the secure channel
agreed at wizard enrolment, after provisioning. They are never emailed and
never placed in this pack.

## Identifiers (not secret)

| Item | Value |
|---|---|
| Tenant slug | `ttouch` |
| Application ID | `TENANT-TTOUCH` |
| Subject claim | `tenant:ttouch` |
| API base URL | `https://ttouch.korenet.cloud` |
| Admin host | `https://ttouch-admin.korenet.cloud` (enabled at provisioning) |
| JWT issuer | `https://auth.korenet.cloud` |
| JWT audience | `api.korenet.cloud` |
| OAuth scope | `api://korenet-production/.default` |
| JWT algorithm | RS256 |
| TLS | 1.3 minimum, client certificate required |
| Onboarding wizard | `https://banks.korenet.cloud/` |
| Provisioning runbook | `RB-TTOUCH-TENANT-ONBOARD-001` |

## Secrets you will receive

| Credential | How it is issued | Where KoreNet keeps it |
|---|---|---|
| mTLS client certificate | Signed from **your** CSR; your private key stays on your systems | Key Vault `koreconfigsa`: `ttouch-mtls-client-cert`, `ttouch-mtls-client-ca` |
| Tenant OAuth client ID + secret | Released to your operator over the secure channel after provisioning | Key Vault `koreconfigsa`: `TTOUCH-RAILS-CLIENT-ID`, `TTOUCH-RAILS-CLIENT-SECRET` |
| LICK signing key + canonical-string spec | Released over the secure channel after provisioning | Key Vault `koreconfigsa` (per-tenant LICK key) |

Status today: **not yet issued.** Provisioning and secure-channel setup happen
first.

## Your obligations

- Store every secret in your own vault or HSM, never in code, config files,
  tickets or email.
- Give each person their own identity; no shared logins.
- If a credential may have been exposed, rotate it first and tell us second
  (playbook PB-6 in the onboarding pack).
