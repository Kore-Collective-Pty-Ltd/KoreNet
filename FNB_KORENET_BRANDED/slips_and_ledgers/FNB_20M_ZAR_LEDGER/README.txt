FIRST NATIONAL BANK - 20 MILLION ZAR LEDGER DEPOSIT PACKAGE
===============================================================================

This package contains the deposit instruction and ledger documentation for the
R 20,000,000.00 (TWENTY MILLION ZAR) ledger deposit to the newly onboarded
Pro Hamms (Pty) Ltd FNB Gold Business Account, funded from the FNB Treasury
Account.

Generated: 5 November 2026 07:15:16 UTC
Kore ID:   KORE-LEDGER-DEP-FNB-20261105-FC16B3D9
UETR:      06c1d32e-806f-463c-9d54-0b43f64013d3

PACKAGE CONTENTS:
===============================================================================

1. FNB_Ledger_Deposit_Certificate_20M_ZAR.txt
   - Ledger deposit certificate (debit + credit sides, ledger effect,
     onboarding evidence and governance requirements)

2. FNB_Deposit_Instructions_20M_ZAR.txt
   - How to deposit the funds (primary: FNB transfer from the treasury
     account; secondary: RTGS/EFT, SWIFT)
   - KoreNet posting rules (reserve / commit / release, leg ordering)

3. deposit_instruction.json
   - Machine-readable instruction envelope (payload + record metadata)

4. FNB_Account_Confirmation_ProHamms_63084167189.pdf
   - Onboarding evidence: FNB account confirmation letter (electronic stamp),
     verification reference VODSBSVBKP6Q, dated 2026-11-04

5. onboarding_record.json
   - Onboarding record for BEN-FNB-63084167189
   - Registry entry: config/accounts/beneficiaries/fnb-63084167189-pro-hamms.yaml

TRANSACTION:
===============================================================================

Debit:   FNB Treasury Account 62890547123  (SOV-FIRNZAJJ-62890547123,
         FNB-TREASURY-ZAR / GL-FNB-CR-001, vault FIRNZAJJ_CORRIDOR)
Credit:  Pro Hamms (Pty) Ltd 63084167189 (ends 7189)
         FNB Gold Business Account, branch 251505 Pine Crest, SWIFT FIRNZAJJ
         vault FNB-ZAR-VAULT-PRO-HAMMS-630841
Amount:  ZAR 20,000,000.00
Ref:     LEDGER-DEPOSIT-FNB-20M-PROHAMMS
Mode:    MANUAL settlement - human-placed legs in FNB channel, dual approval,
         KoreNet records outcome only (no bank instruction transmitted)

===============================================================================
