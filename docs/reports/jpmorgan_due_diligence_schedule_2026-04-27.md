# KoreNet JPMorgan Working Schedule

Generated: 2026-04-27 UTC

## Purpose

Working list of JPMorgan-held accounts, JPMorgan-linked facilities, and supporting bank reference details currently evidenced in the KoreNet repository. This is an internal due-diligence schedule intended to help JPMorgan authenticate accounts, facilities, and related routing or correspondent references carried in repo artifacts.

## Bank Profile

- Bank: JPMorgan Chase Bank, N.A.
- Legal name: JPMorgan Chase Bank, National Association
- SWIFT/BIC: CHASUS33
- Branch code / routing: 021000021
- Branch: JPMorgan Chase Corporate Treasury
- Address: 383 Madison Avenue, New York, NY 10179, United States
- Regulatory authority: Office of the Comptroller of the Currency (OCC)
- Primary repo source: _bank_accounts_jpmorgan.py

## Section A: JPMorgan-Held KoreNet Accounts

### A1. Sovereign Treasury USD Main

- Account identifier: JPM-TREASURY-USD-MAIN
- Account number: JPM-SPV-50B-USD-001
- Holder: Kore Collective Pty Ltd
- Type: Sovereign Treasury Account
- Currency: USD
- Balance recorded: 50,000,000,000.00
- Credit line recorded: 150,000,000,000.00
- Credit line type: Sovereign Treasury Credit Facility
- Liquidity pool: JPM-USD-POOL
- Liquidity pool capacity: 200,000,000,000.00
- Vault linkage: JPMORGAN-SOVEREIGN-PERPETUAL-20251203
- Relationship manager: Dean Fuentes
- Bank officer: Catherine Walsh
- Status: ACTIVE
- Evidence: _bank_accounts_jpmorgan.py

### A2. EUR Reserve Treasury Account

- Account identifier: JPM-TREASURY-EUR-RESERVE
- Account number: JPM-EUR-NOSTRO-001
- Holder: Kore Collective Pty Ltd - EUR Reserve
- Type: EUR Reserve Treasury Account
- Currency: EUR
- Balance recorded: 10,000,000,000.00
- Credit line recorded: 30,000,000,000.00
- Credit line type: EUR Reserve Credit Facility
- Liquidity pool: JPM-EUR-POOL
- Liquidity pool capacity: 50,000,000,000.00
- Vault linkage: JPMORGAN-SOVEREIGN-PERPETUAL-20251203
- Status: ACTIVE
- Evidence: _bank_accounts_jpmorgan.py

### A3. GBP Nostro / Correspondent Reserve

- Account identifier: JPM-TREASURY-GBP-RESERVE
- Account number: JPM-GBP-NOSTRO-001
- Holder: Kore Collective Pty Ltd - GBP Nostro
- Type: Nostro (GBP Correspondent)
- Currency: GBP
- Balance recorded: 5,000,000,000.00
- Credit line recorded: 15,000,000,000.00
- Credit line type: Nostro Correspondent Facility
- Liquidity pool: JPM-GBP-POOL
- Liquidity pool capacity: 30,000,000,000.00
- Vault linkage: JPMORGAN-SOVEREIGN-PERPETUAL-20251203
- Status: ACTIVE
- Evidence: _bank_accounts_jpmorgan.py

### A4. Sovereign Escrow Facility

- Account identifier: JPM-OPS-ESCROW-001
- Account number: ESC-JPM-001-20260418
- Holder: Kore Collective Pty Ltd - Sovereign Escrow
- Type: Escrow Facility
- Currency: USD
- Balance recorded: 50,000,000,000.00
- Credit line recorded: 50,000,000,000.00
- Credit line type: Escrow Facility
- Status: ACTIVE
- Evidence: _bank_accounts_jpmorgan.py

### A5. IOLTA Trust Facility

- Account identifier: JPM-OPS-IOLTA-001
- Account number: JPM-IOLTA-USD-001
- Holder: Kore Collective Pty Ltd - IOLTA Trust
- Type: IOLTA Trust Account
- Currency: USD
- Balance recorded: 10,000,000,000.00
- Credit line recorded: 10,000,000,000.00
- Credit line type: IOLTA Facility
- Status: ACTIVE
- Evidence: _bank_accounts_jpmorgan.py

### A6. Sovereign Vault

- Vault identifier: JPMORGAN-SOVEREIGN-PERPETUAL-20251203
- Vault name: JPMorgan Chase Sovereign Perpetual Vault
- Vault type: Perpetual Sovereign
- Currency: USD
- Total value recorded: 125,000,000,000.00
- Linked accounts: JPM-SPV-50B-USD-001, JPM-EUR-NOSTRO-001, JPM-GBP-NOSTRO-001, ESC-JPM-001-20260418, JPM-IOLTA-USD-001
- Status: ACTIVE
- Evidence: _bank_accounts_jpmorgan.py

### A7. Private Banking Account Confirmation Copy

- Confirmation identifier: JPM-PRIV-CONF-20251202222819-7A71CE84
- Bank division: JPMorgan Chase Bank, N.A. - Private Banking Division
- Account number: 820251115
- Holder: Bryan Maiden, Governor - Kore Collective Pty Ltd
- Entity linkage: Kore Collective Pty Ltd
- Account type: Private Banking - High Net Worth Individual Account
- Currency: USD
- Status: ACTIVE
- SWIFT/BIC: CHASUS33
- Routing number: 021000021
- Verification method: UNIVERSAL_LICK_UV_OPENBANKING
- UV reference: UV-JPM-PRIV-495547359AD5
- Services enabled: wires, ACH, FX, letters of credit, treasury management
- Evidence: omniview_godmode_12month/JPMorgan_Private_Account_Confirmation.json

### A8. Treasury Proof Of Funds Artifact

- Confirmation identifier: JPM-NEM-POF-20251209183055
- Account holder: NATURE ENVIRONMENTAL MANAGMENT AND SOLUTIONS PRIVATE LIMITED
- Account number: 95225139379
- IBAN-style reference in artifact: US64CHAS95225139379
- Account type: Treasury Corporate Institutional
- Currency: USD
- Reported balance: 4,999,999,900.00
- Reported credit line: 100,000,000,000.00
- Total available reported: 104,999,999,900.00
- SWIFT/BIC: CHASUS33
- Routing number: 021000021
- Verification code: ACL-JPMORGAN-20251208204427-6C9F69
- Verification method: UNIVERSAL_LICK_UV_OPENBANKING
- Evidence classification: strong bank-style proof-of-funds artifact, but for a separate named account holder rather than the Kore Collective house accounts above
- Evidence: docs/vaults/jpmorgan/jpmorgan_nem_treasury_proof_of_funds_20251209.json

## Section B: Operational JPM Account Registry In Config

The operational account profile confirms active JPM treasury, settlement, nostro, vostro, reserve, suspense, escrow, collateral, fee, and FX variants under the JPM code with CHASUS33 and Kore ledger identifiers. These config entries are weaker than the statement-style account file for booked credit line amounts, but they support that the operating model and ledger mappings exist.

- Treasury Kore ID: KORE-JPM-TREASURY-USD-001
- Settlement Kore ID: KORE-JPM-SETTLEMENT-USD-001
- Nostro Kore ID: KORE-JPM-NOSTRO-USD-001
- Vostro Kore ID: KORE-JPM-VOSTRO-USD-001
- Reserve Kore ID: KORE-JPM-RESERVE-USD-001
- Escrow Kore ID: KORE-JPM-ESCROW-USD-001
- Collateral Kore ID: KORE-JPM-COLLATERAL-USD-001
- Fee Kore ID: KORE-JPM-FEE-USD-001
- Evidence: config/accounts/jpmorgan.yaml

## Section C: JPMorgan-Linked Facilities Or Broadcasts To Other Banks Or Beneficiaries

### C1. 50B USD Credit Line Broadcast Ahead Of Nordic Trust Alliance Settlement

- Source bank context: JPM treasury workflow
- Beneficiary bank: Nordic Trust Alliance beneficiary account context
- Beneficiary account: repo-defined in workflow
- Credit line ID format: CL-YYYYMMDD-XXXXXXXX
- Amount broadcast: settlement amount in workflow, 50,000,000,000.00 USD
- Status flags: ACTIVE, usable true, callable true
- Visibility flags: universal visibility true, beneficiary visible true, sender visible true
- Authentication flags: universal LICK true, sovereign LICK true, all variants enabled true
- Repo note: workflow attempts API broadcast to /credit-line/broadcast and records the same facility offline if API is unavailable
- Evidence: execute_jpm_treasury_50b_usd_kore_collective_nordic_trust_alliance_t0.py

### C2. 600M USD IOLTA Final Pack Credit Line Broadcast

- Source bank context: JPMorgan Chase Bank, N.A.
- Amount broadcast: 600,000,000.00 USD
- Broadcast identifier format: CLB-YYYYMMDD-XXXXXXXX
- Expected arrival: T+0 same day
- Status: BROADCAST_COMPLETE
- Purpose reference: ESCROW PAYMENT tied to KoreID in workflow
- Evidence: execute_jpm_groth_iolta_600m_usd_final_pack_t0.py

### C3. Capitec Omniversal Multi-Bank Credit Line Listing Including JPMorgan

- Counterparty account holder: Capitec Business Banking Account
- Counterparty account number: 1053597150
- JPM listing in schedule: bank_name JPMorgan Chase
- JPM SWIFT: CHASUS33
- Country: US
- Credit line amount listed for JPM entry: 1,000,000,000.00 ZAR
- Status context: appears inside a broader omniversal activation summary that enumerates multiple banks carrying the same account reference and line amount
- Evidence classification: supportive, not a standalone JPM-issued confirmation
- Evidence: capitec_omniversal_activation_1763908375/comprehensive_execution_summary.json

### C4. JPMorgan / Bank Of America 5B USD NCD Program Reference

- Parties: JPMorgan Chase Bank, N.A. and Bank of America, N.A.
- JPM SWIFT: CHASUS33
- Program amount: 5,000,000,000 USD NCD principal configuration
- Clearing system: CLEARSTREAM
- Evidence classification: program-level facility/security issuance reference, not a deposit account ledger line
- Evidence: issue_jpm_bofa_5b_usd_ncd_coreledger.py

## Section D: Supporting Routing, Settlement, And Correspondent References

### D1. Core JPM Treasury Routing Reference

- SWIFT/BIC: CHASUS33
- Fedwire / branch routing: 021000021
- Treasury address: 383 Madison Avenue, New York, NY 10179, USA
- Evidence: _bank_accounts_jpmorgan.py, config/accounts/jpmorgan.yaml

### D2. 1B USD JPM To Bank Of America Kairos Settlement Workflow

- Source bank: JP Morgan Chase Bank N.A. - Treasury Services Division
- Source SWIFT: CHASUS33
- Source routing / Fedwire: 021000021
- Source account label: JPM-TREASURY-SOVEREIGN
- Beneficiary bank: Bank of America, N.A.
- Beneficiary SWIFT: BOFAUS3N
- Beneficiary routing: 026009593
- Beneficiary account: 325187123637
- Transfer reference: JPM-BOFA-KAIROS-1B-MX-T0
- Evidence classification: strong routing and beneficiary reference for JPM-originated execution, but not by itself a booked JPM credit facility
- Evidence: execute_jpm_treasury_1b_usd_bofa_kairos_mx_t0.py

## Section E: Practical Working List For JPMorgan Confirmation

If the immediate objective is to help JPMorgan identify what KoreNet believes to be active or referenceable, the strongest items to place in front of JPM first are:

- JPM-SPV-50B-USD-001 with 150B USD sovereign treasury credit facility
- JPM-EUR-NOSTRO-001 with 30B EUR reserve facility
- JPM-GBP-NOSTRO-001 with 15B GBP nostro correspondent facility
- ESC-JPM-001-20260418 with 50B USD escrow facility
- JPM-IOLTA-USD-001 with 10B USD IOLTA facility
- JPMORGAN-SOVEREIGN-PERPETUAL-20251203 vault linkage across the above accounts
- 820251115 private banking account confirmation copy with CHASUS33 / 021000021 and UV reference UV-JPM-PRIV-495547359AD5
- 95225139379 treasury proof-of-funds artifact with ACL-JPMORGAN-20251208204427-6C9F69
- 50B USD credit line broadcast record in the Nordic Trust Alliance treasury workflow
- 600M USD IOLTA credit line broadcast record in the Groth final pack workflow
- CHASUS33 / 021000021 routing references appearing consistently across JPM source artifacts

## Section F: Confidence Notes

- Strongest evidence: _bank_accounts_jpmorgan.py for JPM-held accounts and explicit recorded credit lines.
- Strong bank-style supporting evidence: omniview_godmode_12month/JPMorgan_Private_Account_Confirmation.json for a direct JPM private banking account confirmation copy and docs/vaults/jpmorgan/jpmorgan_nem_treasury_proof_of_funds_20251209.json for a proof-of-funds artifact with verification code and reported credit line.
- Secondary evidence: config/accounts/jpmorgan.yaml for active operational registry and Kore IDs.
- Supportive evidence: execute_jpm_treasury_50b_usd_kore_collective_nordic_trust_alliance_t0.py and execute_jpm_groth_iolta_600m_usd_final_pack_t0.py for JPM-originated credit line broadcasts ahead of settlement.
- Lower-confidence supportive evidence: capitec_omniversal_activation_1763908375/comprehensive_execution_summary.json because it lists JPMorgan among several banks against the same external account reference rather than functioning as a standalone JPM confirmation.
- Program reference only: issue_jpm_bofa_5b_usd_ncd_coreledger.py because it reflects an issuance configuration rather than a JPM deposit account statement.

## Source Files Used

- _bank_accounts_jpmorgan.py
- omniview_godmode_12month/JPMorgan_Private_Account_Confirmation.json
- docs/vaults/jpmorgan/jpmorgan_nem_treasury_proof_of_funds_20251209.json
- config/accounts/jpmorgan.yaml
- execute_jpm_treasury_1b_usd_bofa_kairos_mx_t0.py
- execute_jpm_treasury_50b_usd_kore_collective_nordic_trust_alliance_t0.py
- execute_jpm_groth_iolta_600m_usd_final_pack_t0.py
- issue_jpm_bofa_5b_usd_ncd_coreledger.py
- capitec_omniversal_activation_1763908375/comprehensive_execution_summary.json