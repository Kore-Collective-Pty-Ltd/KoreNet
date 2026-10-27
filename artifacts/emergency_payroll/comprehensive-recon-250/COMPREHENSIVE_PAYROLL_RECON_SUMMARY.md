# Comprehensive Payroll Reconciliation - 250 Employees

**Generated:** 2026-06-20T13:17:16Z
**Correlation ID:** `PAYROLL-RECON-250-F92EBF86A768`

## Fleet summary

| Metric | Value |
|--------|-------|
| Employees | 250 |
| Payment SETTLED | 250 |
| M1 MATCHED | 250 |
| Exceptions | 0 |
| Credit lines issued | 250 |
| Token pairs issued (CLT-DISB + CLT-STAT) | 250 |
| M1 tokens issued | 250 |

## Totals by currency (net pay / M1)

- **CAD** net: 273,463.07 | M1 available: 273,463.07
- **EUR** net: 583,308.18 | M1 available: 583,308.18
- **GBP** net: 586,670.76 | M1 available: 586,670.76
- **USD** net: 3,697,359.45 | M1 available: 3,697,152.68
- **ZAR** net: 112,574,780.94 | M1 available: 112,574,780.94

## Vault pairing chain

- `FNB_ZAR_NOMFC_PRIMARY` - First National Bank
- `STANDBANK_ZAR_CORRIDOR` - Standard Bank
- `EMPLOYEE_ACCOUNT` - Beneficiary Bank

## Nostro positions

| Nostro ID | Vault | Account | BIC | Currency |
|-----------|-------|---------|-----|----------|
| NOSTRO-FNB-ZAR-PRIMARY | FNB_ZAR_NOMFC_PRIMARY | 62792142095 | FIRNZAJJ | ZAR |
| NOSTRO-STD-ZAR-001 | STANDBANK_ZAR_CORRIDOR | 421058796 | SBZAZAJJ | ZAR |

## Attestation references

- Settlement verification: `evidence/customer-visible-go-live/settlement-verification-v1.json`
- Beneficiary bank recon: `evidence/customer-visible-go-live/beneficiary-bank-recon-v1.json`
- Payroll settlement audit: `artifacts/emergency_payroll/payroll-settlement-audit-250.json`
- Sovereign liquidity recon: `evidence/sovereign-liquidity/phase-e-go-live-reconciliation-v1-*.json`

## Output paths

- Fleet JSON: `artifacts/emergency_payroll/comprehensive-recon-250/COMPREHENSIVE_PAYROLL_RECON_250.json`
- Per-employee: `artifacts/emergency_payroll/comprehensive-recon-250/employees/<Name_EMP-ID>/`
- Consolidated copies: `artifacts\emergency_payroll\consolidated-payroll-documents-250/<folder>/recon/`

