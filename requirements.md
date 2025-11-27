# Forced Credit Ecosystem-Wide Trace & Correction Requirements

## Objective
Perform a COMPLETE ecosystem-wide trace & correction of ALL forced credits across ALL KoreVaults.

## Vault Types to Scan
- Sovereign Vaults
- Reserve Vaults
- Callable Vaults
- Institutional Vaults
- Perpetual Operational Vaults
- Joint Escrow Vaults
- Hierarchical Vault Children
- Multi-Currency Vaults (ZAR, USD, EUR, GBP, AED, BWP, UGX, etc.)

## Parameters
- lookbackHours: 72
- banksToScan: Access Bank Botswana, Access Bank South Africa, FNB, ABSA, Investec, Emirates NBD, HSBC HK, Bank of China HK, Stanbic Uganda, Millennium BIM
- includeCurrencies: ZAR, USD, EUR, GBP, AED, BWP, UGX, XAF, XOF
- outputFolder: reports/bank_officer_letters/
- EXCLUSION: 4 transactions from HSBC HK to Bank of America

## For Each Forced Credit
1. Trace transaction path: Vault -> Universal Settlement -> Rails -> Bank -> Suspense/Common -> Customer Ledger -> Visibility
2. Diagnose where stuck
3. Fix automatically using Universal Settlement, OpenBanking (PSD2), Bank Core API Adapters
4. Apply LICK signatures: Sovereign LICK, Standard LICK, Universal LICK
5. Ensure funds become: Visible, Posted, Spendable
6. Generate Bank Officer Instruction Letter

## Classification States
- IN_VAULT_ONLY
- IN_UNIVERSAL_SETTLEMENT_PENDING_BANK
- IN_BANK_COMMON_OR_SUSPENSE
- ON_CUSTOMER_LEDGER_NOT_VISIBLE
- VISIBLE_AND_SPENDABLE
- BLOCKED_BY_COMPLIANCE

## Output Requirements
- Bank Officer Instruction Letters in reports/bank_officer_letters/
- Global JSON summary
- Markdown master report
- Must be idempotent (safe to re-run)
- Must not double-credit
- Must log all actions to KorePulse, KRPT, Universal Settlement audit
