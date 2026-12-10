FIRST NATIONAL BANK - 1 BILLION ZAR LEDGER DEPOSIT PACKAGE
===============================================================================

This package contains the deposit instruction and ledger documentation for the
R 1,000,000,000.00 (ONE BILLION ZAR) internal ledger deposit to the Kore
Collective Pty Ltd FNB Enterprise Online Account, funded from the FNB Treasury
Account.

Generated: 4 November 2026 23:22:53 UTC
Kore ID:   KORE-LEDGER-DEP-FNB-20261104-ACCCA1FA
UETR:      12028ff6-9c3d-4696-a9ba-eb2d4c067d98

PACKAGE CONTENTS:
===============================================================================

1. FNB_Ledger_Deposit_Certificate_1B_ZAR.txt
   - Official ledger deposit certificate (debit + credit sides, ledger effect,
     governance and evidence requirements)

2. FNB_Deposit_Instructions.txt
   - How to deposit the funds (primary: FNB internal book transfer from the
     treasury account; secondary: RTGS/EFT, SWIFT, branch)
   - KoreNet posting rules (reserve / commit / release, leg ordering)

3. deposit_instruction.json
   - Machine-readable instruction envelope (payload + record metadata)

TRANSACTION:
===============================================================================

Debit:   FNB Treasury Account 62890547123  (SOV-FIRNZAJJ-62890547123,
         FNB-TREASURY-ZAR / GL-FNB-CR-001, vault FIRNZAJJ_CORRIDOR)
Credit:  Kore Collective Pty Ltd 63193789155 (ends 9155)
         FNB Enterprise Online Account, branch 250655, SWIFT FIRNZAJJ
         vault FNB-ZAR-VAULT-TREASURY-627921
Amount:  ZAR 1,000,000,000.00
Ref:     LEDGER-DEPOSIT-FNB-1B
Mode:    MANUAL settlement - human-placed legs in FNB channel, dual approval,
         KoreNet records outcome only (no bank instruction transmitted)

NOTE: The onboarded Kore Collective FNB account on file is 63193789155
(ends 9155). No onboarded account ending 8195 exists in the registry; this pack
uses the formalised linked account per
config/accounts/beneficiaries/fnb-63193789155-kore-collective.yaml.

===============================================================================
