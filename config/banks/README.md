# KoreNet Bank Expansion Layer

Config-only architecture for adding new bank integrations without code changes.

## Overview

The Bank Expansion Layer enables adding new bank integrations through configuration files only. No code modifications are required to onboard a new bank.

## Directory Structure

```
config/banks/
├── _schema.yaml          # BankProfile schema definition
├── README.md             # This file
├── fnb.yaml              # First National Bank (South Africa)
├── capitec.yaml          # Capitec Bank (South Africa)
├── absa.yaml             # ABSA Bank (South Africa)
├── nedbank.yaml          # Nedbank (South Africa)
├── standard-bank.yaml    # Standard Bank (South Africa)
├── hsbc-germany.yaml     # HSBC Germany
├── barclays.yaml         # Barclays Bank UK
├── lloyds.yaml           # Lloyds Bank UK
├── qnb.yaml              # Qatar National Bank
├── citibank.yaml         # Citibank N.A.
├── bank-of-america.yaml  # Bank of America
├── jpmorgan.yaml         # JPMorgan Chase
└── abn-amro.yaml         # ABN AMRO Bank

Infrastructure/helm/overlays/
├── values-fnb.yaml
├── values-capitec.yaml
├── values-absa.yaml
├── values-nedbank.yaml
├── values-standard-bank.yaml
├── values-hsbc-germany.yaml
├── values-barclays.yaml
├── values-lloyds.yaml
├── values-qnb.yaml
├── values-citibank.yaml
├── values-bank-of-america.yaml
├── values-jpmorgan.yaml
└── values-abn-amro.yaml
```

## BankProfile Schema

Each bank configuration file must include the following sections:

### Core Identification
- `bankCode`: Unique identifier (e.g., FNB, ABSA, JPM)
- `bankName`: Full legal name
- `swiftCode`: SWIFT/BIC code

### Jurisdiction
- `country`: ISO 3166-1 alpha-2 code
- `regulator`: Primary regulatory body
- `region`: EMEA, APAC, AMERICAS, AFRICA
- `timezone`: IANA timezone
- `complianceFrameworks`: Applicable frameworks (FATF, Basel III, etc.)

### Ledger Model
- `type`: NOSTRO_VOSTRO, CORRESPONDENT, DIRECT, HYBRID
- `accountingStandard`: IFRS, GAAP, LOCAL
- `baseCurrency`: ISO currency code
- `supportedCurrencies`: List of supported currencies
- `reconciliationMode`: REAL_TIME, EOD, T+1, T+2
- `ledgerSyncTargets`: Target ledgers (ULL, UBL, CoreLedger, etc.)

### Debit Source
- `primarySource`: VAULT, NOSTRO, TREASURY, CORRESPONDENT
- `fallbackSource`: Backup source
- `prefundingRequired`: Boolean
- `minimumBalance`: Minimum balance requirement
- `overdraftAllowed`: Boolean
- `overdraftLimit`: Maximum overdraft amount

### Credit GL Guidance
- `defaultCreditGL`: Default General Ledger code
- `glMappings`: Transaction type to GL code mappings
- `postingRules`: Rules for posting with approval thresholds

### Prohibited Routes
- `blockedCountries`: ISO country codes
- `blockedBanks`: SWIFT codes of blocked banks
- `blockedTransactionTypes`: Blocked transaction types
- `sanctionsLists`: Active sanctions lists
- `highRiskJurisdictions`: High-risk country codes

### Posting SLA
- `domesticPayments`: SLA for domestic payments
- `internationalPayments`: SLA for international payments
- `settlementWindows`: Available settlement windows

### Sentinel Thresholds
- `transactionLimits`: Single, daily, weekly, monthly limits
- `alertThresholds`: Tier 1-4 alert thresholds
- `velocityLimits`: Transaction velocity limits
- `krptTriggers`: KRPT trigger conditions

### Artefact Wording
- `bankLetterhead`: Path to letterhead template
- `legalDisclaimer`: Legal disclaimer text
- `paymentConfirmationTemplate`: Payment confirmation template
- `mt103Template`: MT103 SWIFT message template
- `complianceCertificateTemplate`: Compliance certificate template
- `brandingGuidelines`: Colors, logo, fonts

### Payment Rails
- List of supported payment rails with:
  - `type`: SWIFT, RTGS, EFT, ACH, SEPA, FASTER_PAYMENTS, etc.
  - `enabled`: Boolean
  - `priority`: Routing priority
  - `maxAmount`: Maximum transaction amount
  - `fees`: Fixed and percentage fees

### Integration
- `apiEndpoint`: KoreNet API endpoint
- `vaultType`: INSTITUTIONAL, RETAIL, TREASURY, CORRESPONDENT
- `complianceLevel`: TIER_1_INSTITUTIONAL, TIER_2_CORPORATE, TIER_3_RETAIL
- `multiSigThreshold`: Multi-signature requirement
- `lickVariant`: LICK authentication variant

## Adding a New Bank

1. Create a new YAML file in `config/banks/` following the schema
2. Create a corresponding Helm overlay in `Infrastructure/helm/overlays/`
3. Deploy using the overlay:

```bash
helm upgrade --install korenet ./korenet-umbrella \
  -f overlays/values-<bank>.yaml
```

## Supported Banks

### South Africa (SARB Regulated)
| Bank | Code | SWIFT | Currency |
|------|------|-------|----------|
| First National Bank | FNB | FIRNZAJJ | ZAR |
| Capitec Bank | CAPITEC | CABLZAJJ | ZAR |
| ABSA Bank | ABSA | ABSAZAJJ | ZAR |
| Nedbank | NEDBANK | NEDSZAJJ | ZAR |
| Standard Bank | STANDARD_BANK | SBZAZAJJ | ZAR |

### Eswatini (CBE / FSRA Regulated)
| Bank | Code | SWIFT | Currency | Status |
|------|------|-------|----------|--------|
| SBS Bank Eswatini | SBS_SZ | SBSWSZMB | SZL | Onboarding |

### International
| Bank | Code | SWIFT | Currency | Regulator |
|------|------|-------|----------|-----------|
| HSBC Germany | HSBC_DE | TUBDDEDD | EUR | BaFin |
| Barclays | BARCLAYS | BARCGB22 | GBP | FCA |
| Lloyds | LLOYDS | LOYDGB2L | GBP | FCA |
| QNB | QNB | QNBAQAQA | QAR | QCB |
| Citibank | CITI | CITIUS33 | USD | OCC |
| Bank of America | BOFA | BOFAUS3N | USD | OCC |
| JPMorgan Chase | JPM | CHASUS33 | USD | OCC |
| ABN AMRO | ABN_AMRO | ABNANL2A | EUR | DNB |

## Compliance Frameworks by Region

### South Africa
- FATF, Basel III, FICA, POPIA, NCA

### United Kingdom
- FATF, Basel III, UK_GDPR, FCA_RULES, PSD2, MLR2017

### European Union
- FATF, Basel III, GDPR, MiFID II, PSD2, AML5D

### United States
- FATF, Basel III, BSA_AML, OFAC, DODD_FRANK, SOX, FCPA

### Middle East (Qatar)
- FATF, Basel III, QCB_REGULATIONS, MENAFATF, GCC_AML
