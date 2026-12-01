# Sylvester — Credentials Sheet

**This sheet lists identifiers and how each secret reaches you. It contains no
secret values.** Secrets go to your nominated operator over the secure channel
agreed at wizard enrolment, after provisioning. They are never emailed and
never placed in this pack.

## Identifiers (not secret)

| Item | Value |
|---|---|
| Tenant slug | `sylvester` |
| Application ID | `TENANT-SYLVESTER` |
| Subject claim | `tenant:sylvester` |
| API base URL | `https://sylvester.korenet.cloud` |
| Admin host | `https://sylvester-admin.korenet.cloud` (enabled at provisioning) |
| Intra account | `SYLVESTER-INTRA-ZAR-001` (ZAR, declared unopened) |
| JWT issuer | `https://auth.korenet.cloud` |
| JWT audience | `api.korenet.cloud` |
| OAuth scope | `api://korenet-production/.default` |
| JWT algorithm | RS256 |
| TLS | 1.3 minimum, client certificate required |
| Onboarding wizard | `https://banks.korenet.cloud/` |
| Provisioning runbook | `RB-SYLVESTER-TENANT-ONBOARD-001` |

## Secrets you will receive

| Credential | How it is issued | Where KoreNet keeps it |
|---|---|---|
| mTLS client certificate | Signed from **your** CSR; your private key stays on your systems | Key Vault `koreconfigsa`: `sylvester-mtls-client-cert`, `sylvester-mtls-client-ca` |
| Tenant OAuth client ID + secret | Released to your operator over the secure channel after provisioning | Key Vault `koreconfigsa`: `SYLVESTER-RAILS-CLIENT-ID`, `SYLVESTER-RAILS-CLIENT-SECRET` |
| LICK signing key + canonical-string spec | Released over the secure channel after provisioning | Key Vault `koreconfigsa` (per-tenant LICK key) |

Status today: **not yet issued.** Provisioning and secure-channel setup happen
first.

## Your obligations

- Store every secret in your own vault or HSM, never in code, config files,
  tickets or email.
- Give each person their own identity; no shared logins.
- If a credential may have been exposed, rotate it first and tell us second
  (playbook PB-6 in the onboarding pack).
