================================================================================
INVESTEC BANK - KORE COLLECTIVE TREASURY ONBOARDING BUNDLE
================================================================================

Bundle ID: KORE-INV-ONBOARD-20260420_103232
Generated: 2026-04-20T10:32:32.788804+00:00
Generator: generate_investec_onboarding_kore_treasury_bundle.py

Entities onboarded: 10
  - Kore Collective Pty Ltd (Sovereign Treasury, IVESZAJJXXX) + 5 sub-accounts
    + 15 correspondent accounts (one per covered region)
  - NOMFC (Foundation, IVESZAJJXXX) + 4 foundation sub-accounts
  - Individuals on Investec Bank Limited ZA (IVESZAJJXXX):
      * Bryan Wayne Maiden
      * Francis Hendrika van Heerden
      * Andile Nhyonyha (NEW)
      * David A Ford
      * Jonathan Gumbi
      * Thabiso Morrison Mokoena
      * King Sikhoma (NEW)
  - Zaheer Sheikh on Investec Bank plc London (IVESGB2XXXX)

Authentication Stack (per entity):
  - ALL 27 LICK variants (HMAC-SHA256)
  - ALL 17 UV variants + Omnivision scopes
  - mTLS SuperAdmin Universal certificate
  - Sovereign-Quantum-Quantum-Handshake (QKD-BB84, 256-bit)
  - JWT SuperAdmin
  - Sovereign Authority seal (2-of-2 multi-sig)

Dispatch Channels (per entity):
  - Email envelope
  - MT199 SWIFT free-format
  - KoreNet event bus (CloudEvents)

Per-Entity Artifacts (in Entities/<Entity_Slug>/):
  - Welcome_Pack.txt
  - Core.json
  - KoreOne_Card.json        (Mastercard BIN 555555 / Black Infinity)
  - Credit_Line.json
  - Available_Balance.json   (APO SPENDABLE)
  - KYC_Linkage.json
  - Authentication_Stack.json
  - Sub_Accounts.json         (treasury & foundation only)
  - Correspondent_Accounts.json (treasury only)
  - Dispatch_Email.json
  - Dispatch_MT199.txt
  - Dispatch_EventBus.json

Master Files:
  - MASTER_MANIFEST.json
  - ALL_LOGIN_CREDENTIALS_MASTER.json
  - vault_pairings_all.json
  - vault_pairings_insert.sql
  - sub_accounts_all.json
  - correspondent_accounts_all.json
  - Welcome_Packs/ (aggregated welcome packs)

KYC Source:
  - docs/kyc/KoreCollective/kore_collective_kyc_comprehensive.json

================================================================================
NOTE
================================================================================
Andile Nhyonyha, King Sikhoma, and Zaheer Sheikh are marked as new onboardings
with KYC documents pending physical attachment by compliance (kyc_ref ends with
'.pending'). All other entities link to existing KYC/ID artifacts in the repo.

================================================================================
