# Welcome to USettle — Barclays Bank UK PLC

**KoreNation | KORE COLLECTIVE — USETTL Node Desk** · issued 20261214T130924Z

Dear Barclays Bank UK PLC onboarding team,

Welcome to **USettle**, the universal settlement consortium operated on KoreNet
rails. This pack onboards **Barclays Bank UK PLC** (bank node `barclays`, SWIFT
`BUKBGB22`, jurisdiction GB, United Kingdom) as a
**FOUNDING** member — Founding member — UK/European corridor.

Your first tenant user is **barclays@korenet.cloud** on portal **https://barclays.korenet.cloud**.

This pack contains:

| Item | Path |
|---|---|
| User JWT (sandbox, RS256) | `credentials/jwt/barclays_sandbox.jwt` |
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
