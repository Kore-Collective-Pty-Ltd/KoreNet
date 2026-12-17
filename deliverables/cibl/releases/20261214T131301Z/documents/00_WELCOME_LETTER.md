# Welcome to USettle — CIBL (Labuan)

**KoreNation | KORE COLLECTIVE — USETTL Node Desk** · issued 20261214T131301Z

Dear CIBL (Labuan) onboarding team,

Welcome to **USettle**, the universal settlement consortium operated on KoreNet
rails. This pack onboards **CIBL (Labuan)** (bank node `cibl`, SWIFT
`CIBLMYLB`, jurisdiction MY-LBN, Malaysia (Labuan IBFC)) as a
**ADMITTED** member — Labuan corridor member — offshore Asia settlement.

Your first tenant user is **CIBL@korenet.cloud** on portal **https://cibl.korenet.cloud**.

This pack contains:

| Item | Path |
|---|---|
| User JWT (sandbox, RS256) | `credentials/jwt/cibl_sandbox.jwt` |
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
