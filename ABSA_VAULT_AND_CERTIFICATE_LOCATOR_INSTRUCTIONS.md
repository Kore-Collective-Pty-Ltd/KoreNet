# ABSA Vault & Certificate Locator — Instructions

**Prepared by:** Kore Collective Pty Ltd (Reg: 2020/118214/07)  
**Platform:** KoreNet Sovereign Settlement Stack v7.7.7  
**Date:** 10 June 2026  
**Classification:** Confidential — Authorised ABSA Personnel Only

---

## 1. Vault Overview

All ABSA-issued certificates and instruments are anchored to a single sovereign vault:

| Vault ID | Vault Name | Status |
|----------|-----------|--------|
| **ABSA-SOVEREIGN-VAULT** | ABSA Sovereign Perpetual Vault | ACTIVE |

This vault is the master custodian for all certificates, instruments, and account linkages issued through the ABSA–KoreNet corridor.

---

## 2. Accounts Linked to the Vault

The following ABSA accounts are paired to `ABSA-SOVEREIGN-VAULT`:

| Account # | Holder | Type | Currency |
|-----------|--------|------|----------|
| **4110296083** | Kore Collective Pty Ltd | Sovereign Treasury | ZAR |
| **4116542552** | Kore Collective Pty Ltd | Cheque Account | ZAR |
| **4104081883** | Superposition Consulting | Cheque Account | ZAR |
| **4073903162** | Marjorie Bingham Trust | Cheque Account | ZAR |
| **4051895797** | Dr LI Strydom | Cheque Account | ZAR |
| **4121267084** | Z Botha | Cheque Account | ZAR |
| **4025102221** | Strategic Five Pty Ltd | Cheque Account | ZAR |
| **38034561114** | Dawn Ford | Cheque Account | ZAR |

---

## 3. ABSA-Issued Certificates & Instruments (14 Total)

All instruments are registered in the KoreNet ISIN Registry and physically stored in the `absa_v777_complete_packs/` archive:

| Ref | Certificate / Instrument | ISIN | Currency | Status |
|-----|--------------------------|------|----------|--------|
| ABSA-I001 | Sovereign Perpetual Vault Certificate | ISIN-ABSA-PERP-001 | ZAR | Active |
| ABSA-I002 | ABSA NCD 5-Year Corporate | ISIN-ABSA-NCD5Y-002 | ZAR | Active |
| ABSA-I003 | ABSA Sovereign Surety Bond | ISIN-ABSA-SSB-003 | ZAR | Active |
| ABSA-I004 | ABSA Fixed-Rate NCD 350B EUR | ISIN-ABSA-NCD350B-004 | EUR | Active |
| ABSA-I005 | ABSA-Barclays Corridor Certificate | ISIN-ABSA-BARC-005 | GBP | Active |
| ABSA-I006 | ABSA USD Sovereign NCD | ISIN-ABSA-USDNCD-006 | USD | Active |
| ABSA-I007 | ABSA Institutional Vault Certificate | ISIN-ABSA-IVC-007 | ZAR | Active |
| ABSA-I008 | ABSA 500M EUR NCD — 5-Year Zero | ISIN-ABSA-500MEUR-008 | EUR | Active |
| ABSA-I009 | Mercedes DQS NCD 500M EUR | ISIN-ABSA-MDQS500M-009 | EUR | Active |
| ABSA-I010 | Mercedes DQS NCD 1B EUR | ISIN-ABSA-MDQS1B-010 | EUR | Active |
| ABSA-I011 | 350B EUR NCD Comprehensive | ISIN-ABSA-350BEUR-011 | EUR | Active |
| ABSA-I012 | ABSA Bank Uganda NCD 26B EUR | ISIN-ABSA-UG26B-012 | EUR | Active |
| ABSA-I013 | ABSA Kenya NCD 38M USD | ISIN-ABSA-KE38M-013 | USD | Active |
| ABSA-I014 | ABSA Kenya NCD 48M USD | ISIN-ABSA-KE48M-014 | USD | Active |

---

## 4. How to Locate — Step-by-Step

### Method A: KoreNet Explorer (Recommended)

1. Navigate to **https://explorer.korenet.cloud**
2. In the search bar, enter:
   - Vault ID: `ABSA-SOVEREIGN-VAULT`  
   - Or any ISIN: e.g. `ISIN-ABSA-PERP-001`
3. The explorer will show the vault with all linked certificates, accounts, and settlement history

### Method B: KoreNet API (Programmatic)

```
GET https://api.korenet.cloud/api/v1/vault/ABSA-SOVEREIGN-VAULT
Authorization: Bearer <token>
```

Returns: vault metadata, linked accounts, active instruments, and certificate ISINs.

For a specific certificate:
```
GET https://api.korenet.cloud/api/v1/isin/ISIN-ABSA-PERP-001
```

### Method C: KoreNet CRM Portal

1. Navigate to **https://crm.korenet.cloud**
2. Go to **Vaults** → Filter by bank: `ABSA`
3. Click **ABSA-SOVEREIGN-VAULT**
4. Under the **Instruments** tab, all 14 certificates are listed with PDF download links

### Method D: ABSA Corporate Banking Portal

1. Log in to ABSA Online Business
2. Navigate to **Transaction History** for any of the linked accounts above
3. Cross-reference using:
   - Account numbers (4110296083, 4116542552, etc.)
   - Payment references (ABSA-P001 through ABSA-P059)

### Method E: Direct Vault Portal

1. Navigate to **https://absa-vault.korenet.cloud**
2. Authenticate with ABSA corporate credentials
3. The vault dashboard shows all certificates, their ISINs, and download links

---

## 5. Certificate PDF Pack Location

All generated certificate PDFs are bundled in the **ABSA Master Pack**:

```
absa_v777_complete_packs/
├── ABSA_MASTER_COMPLETE_v7.7.7_20260610_124854.zip    ← Full archive
├── ABSA_Proof_of_Settlement_Summary_20260610.pdf      ← Settlement proof
├── ABSA_SUMMARY_SHEET_v7.7.7_20260610.pdf             ← Summary overview
├── payments/
│   ├── ABSA-P001_Dr_Li_Strydom_PayPack_v7.7.7.pdf
│   ├── ... (59 payment packs)
│   └── ABSA-P059_Mqwayi_FNB_via_ABSA_E2E_PayPack_v7.7.7.pdf
└── instruments/
    ├── ABSA-I001_ABSA_Sovereign_Perpetual_Vault_InstrumentPack_v7.7.7.pdf
    ├── ... (14 instrument certificates)
    └── ABSA-I014_ABSA_Kenya_NCD_48M_USD_InstrumentPack_v7.7.7.pdf
```

The master ZIP (`ABSA_MASTER_COMPLETE_v7.7.7_*.zip`) contains everything — download this single file for the full pack.

---

## 6. Verification & Authenticity

Each certificate contains:
- **LICK signature** (cryptographic proof of ledger anchoring)
- **UV broadcast hash** (universal verification broadcast)
- **4-signatory digital notarization** (multi-party attestation)
- **UETR** (Universal End-to-End Transaction Reference) for payment-linked certificates

To verify any certificate's authenticity:
```
GET https://api.korenet.cloud/api/v1/lick/verify?isin=ISIN-ABSA-PERP-001
```

---

## 7. Key Contacts

| Role | Contact |
|------|---------|
| KoreNet Operations | ops@korenet.cloud |
| ABSA Relationship Manager | Francois Venter |
| ABSA Bank Officer | Zanele Khumalo |
| ABSA Corporate Banking | 0860 040 302 |
| SWIFT GPI Tracker | gpi.swift.com |

---

## 8. Quick Reference Card

| What You Need | Where to Go | What to Search |
|---------------|-------------|----------------|
| All vault certificates | explorer.korenet.cloud | `ABSA-SOVEREIGN-VAULT` |
| Specific certificate by ISIN | api.korenet.cloud/api/v1/isin/{ISIN} | ISIN-ABSA-XXX-NNN |
| Payment proof for a specific payment | CRM → Payments → ABSA filter | ABSA-P001 to ABSA-P059 |
| Full download pack (ZIP) | absa_v777_complete_packs/ | ABSA_MASTER_COMPLETE_v7.7.7_*.zip |
| Verify LICK signature | api.korenet.cloud/api/v1/lick/verify | ISIN or UETR |
| Account balances & statements | ABSA Online Business | Account numbers above |

---

*Generated by KoreNet Sovereign Settlement Stack v7.7.7 — Kore Collective Pty Ltd*
