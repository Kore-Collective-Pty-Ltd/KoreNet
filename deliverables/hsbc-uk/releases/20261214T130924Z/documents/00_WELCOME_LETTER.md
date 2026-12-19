# Welcome to USettle — HSBC UK Bank PLC

**KoreNation | KORE COLLECTIVE — USETTL Node Desk** · issued 20261214T130924Z

Dear HSBC UK Bank PLC onboarding team,

Welcome to **USettle**, the universal settlement consortium operated on KoreNet
rails. This pack onboards **HSBC UK Bank PLC** (bank node `hsbc-uk`, SWIFT
`HBUKGB4B`, jurisdiction GB, United Kingdom) as a
**ADMITTED** member — Admitted member — UK corridor.

Your first tenant user is **hsbc-uk@korenet.cloud** on portal **https://hsbc-uk.korenet.cloud**.

This pack contains:

| Item | Path |
|---|---|
| User JWT (sandbox, RS256) | `credentials/jwt/hsbc-uk_sandbox.jwt` |
| LICK HMAC-SHA256 signing key | `credentials/lick/lick_key.json` |
| mTLS client certificate + issuing CA | `credentials/mtls/` |
| USETTL agreement | `documents/02_USETTL_AGREEMENT.md` |
| Pairing manifest | `manifest/pairing-manifest.json` |
| Instructions | `documents/01_INSTRUCTIONS.md` |
| Requirements (H2H evidence) | `documents/03_REQUIREMENTS.md` |
| Runbooks | `documents/04_RUNBOOKS.md` |
| Nostro/vostro details (LISAZAJJ) | `documents/05_NOSTRO_VOSTRO_LISAZAJJ.md` |
| Rails config (sandbox + production) | `rails/` |
| Rails credential-capture page | `onboarding/rails-capture.html` |
| Sandbox quickstart | `sandbox/SANDBOX.md` |

Sandbox credentials activate nothing in production and move no funds.
Production credentials issue separately through Key Vault / Workload Identity
once sandbox acceptance completes.

*Prepared by the KoreNet engineering workspace on behalf of KoreNation /
Kore Collective.*
