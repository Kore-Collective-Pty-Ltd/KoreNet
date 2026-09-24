# Global Bank of Commerce Antigua - KoreNet Welcome Pack

## Current status

This pack declares the proposed Omega777 quantum-sovereign tenant for Global Bank of Commerce, Ltd. (`GBCLAGAG`). It is **not evidence of a bank agreement, funded account, active rail, shared BIN, or completed deployment**.

## Proposed platform

- Production portal: `gbc-antigua.korenet.cloud`
- Isolated non-settling sandbox: `sandbox.gbc-antigua.korenet.cloud`
- Seven vault purposes: cards, payroll, institutional, reserve, insurance, bonds, perpetual sovereign
- Reporting currencies: USD, ZAR, EUR, GBP
- M0-M4 calculation: exact-decimal KCM2 calculator with source lineage
- Trading, KCM1 and KCM2: shared read-only datasource catalogue
- Bank orchestrator, RunVault and edge server: declared but unprovisioned

## Funding boundary

Each vault carries a requested allocation of 500,000,000 in each reporting currency. Every booked balance remains zero. Requested allocations are excluded from M0-M4 and customer balances until bank evidence, maker-checker approval and ledger posting are complete.

## Issuing boundary

KoreOne shared-BIN issuance is requested but inactive. No BIN is recorded, no card is issued, and no activation can occur until the external program agreement and credential aliases are verified.

## Required bank inputs

1. Executed onboarding and data-processing agreements.
2. Authoritative H2H and sandbox base URLs.
3. Workload-identity compatible client credentials and mTLS certificate.
4. SWIFT/ECCB RTGS/ECACH enablement confirmation.
5. Shared-BIN sponsorship and program identifier.
6. Opening-balance evidence for each vault/currency.
7. Named maker/checker and bank operations contacts.

Secrets belong in Azure Key Vault. Do not place credentials or account data in this pack.
