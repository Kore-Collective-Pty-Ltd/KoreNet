# COMPREHENSIVE PAYMENT REPORT

**KORE COLLECTIVE PTY LTD** | Registration: 2020/118214/07

---

## FSO Orchestrator OpenBanking Payment
### ABSA Treasury to FNB Domestic EFT | T+0 Immediate Settlement

---

## COVER PAGE

| Field | Value |
|-------|-------|
| **KoreID** | 07122501/A05ECC6C-C6C5-41F0-972B-584E |
| **UETR** | 02e74901-9648-45e9-8756-da3b027e4ddf |
| **TRN** | ABSA-OB-20251207-F8CE |
| **Amount** | ZAR 50,000.00 |
| **Settlement Type** | T+0 Immediate |
| **Beneficiary** | Bryan Wayne Maiden - 63143136273 |

---

## SECTION 1: TRANSACTION CORE

| Field | Value |
|-------|-------|
| Payment ID | 07122501/A05ECC6C-C6C5-41F0-972B-584E |
| Settlement ID | ABSA-OB-20251207-F8CE |
| UV Tracking ID | UV-07122501/A05ECC6C-C6C5-41F0-972B-584E |
| Payment Type | BANK_PAYMENT |
| Payment Rail | DOMESTIC_EFT |
| Orchestrator | FSO |
| Reference | KC-TREASURY-BWM-T0 |
| Purpose | Treasury Distribution - T+0 Settlement |

---

## SECTION 2: SOURCE ACCOUNT

| Field | Value |
|-------|-------|
| Account Name | Kore Collective Pty Ltd - Commercial Treasury |
| Account Number | 4095419033 |
| Bank Name | ABSA Bank Limited |
| SWIFT/BIC | ABSAZAJJ |
| Branch Code | 632005 |
| CoreLedger ID | KC-CORELEDGER-ABSA-TREASURY |

---

## SECTION 3: BENEFICIARY

| Field | Value |
|-------|-------|
| Account Holder | Bryan Wayne Maiden |
| Account Number | 63143136273 |
| Bank Name | First National Bank |
| SWIFT/BIC | FIRNZAJJ |
| Branch Code | 250655 |

---

## SECTION 4: MESSAGING EVIDENCE (MT103)

```
{1:F01ABSAZAJJXXXX0000000000}
{2:I103FIRNZAJJXXXXN}
{3:{108:02e74901-9648-45e9-8756-da3b027e4ddf}}
{4:
:20:ABSA-OB-20251207-F8CE
:23B:CRED
:32A:251207ZAR50000.00
:33B:ZAR50000.00
:50K:/4095419033
Kore Collective Pty Ltd - Commercial Treasury
70 Kruger Street President Park AH,
:52A:ABSAZAJJ
:53A:ABSAZAJJ
:57A:FIRNZAJJ
:59:/63143136273
Bryan Wayne Maiden
FNB Bank City, Simmonds Street, Joh
:70:KC-TREASURY-BWM-T0
07122501/A05ECC6C-C6C5-41F0-972B-584E
:71A:OUR
:72:/ACK/REQUEST ACKNOWLEDGMENT
/REC/DOMESTIC EFT T+0 SETTLEMENT
-}
{5:{MAC:00000000}{CHK:000000000000}}
```

---

## SECTION 5: ACKNOWLEDGMENTS (ACKs)

| ACK Type | Status | Timestamp |
|----------|--------|-----------|
| FSO Orchestrator ACK | RECEIVED | 2025-12-07T17:09:43 |
| CoreLedger ACK | RECEIVED | 2025-12-07T17:09:44 |
| Settlement ACK | PENDING | 2025-12-07T17:09:43 |
| UV Tracking ACK | RECEIVED | 2025-12-07T17:09:44 |
| Bank ACK (ABSA) | PENDING | Awaiting bank confirmation |
| Beneficiary ACK (FNB) | PENDING | Awaiting credit confirmation |

### Webhook Configuration

| Webhook | URL | Status |
|---------|-----|--------|
| ABSA OpenBanking | https://api.korenet.cloud/api/open-banking/webhooks/absa | ACTIVE |
| Settlement | https://api.korenet.cloud/api/settlement/webhook | ACTIVE |
| Escrow | https://api.korenet.cloud/api/escrow/webhook | ACTIVE |

---

## SECTION 6: DEEP ROOT TRACE - OMNIVISION

### OmniVision Trace Levels (L1-L6)

| Level | Layer | Status | Details |
|-------|-------|--------|---------|
| L1 | Transaction Initiation | COMPLETE | FSO initiated 07122501/A05ECC6C-C6C5-41 |
| L2 | Authentication | COMPLETE | LICK validated, CoreLedger authorized |
| L3 | Routing | COMPLETE | Routed via DOMESTIC_EFT to FIRNZAJJ |
| L4 | Settlement | PENDING | T+0 queued for immediate settlement |
| L5 | Confirmation | PENDING | Awaiting bank confirmation |
| L6 | Reconciliation | PENDING | Post-settlement scheduled |

### Hummingbird Trace Levels (L1-L6)

| Level | Component | Status | Trace ID |
|-------|-----------|--------|----------|
| L1 | API Gateway | TRACED | HB-L1-07122501/A05ECC |
| L2 | FSO Orchestrator | TRACED | HB-L2-07122501/A05ECC |
| L3 | CoreLedger | TRACED | HB-L3-07122501/A05ECC |
| L4 | Settlement Engine | TRACED | HB-L4-07122501/A05ECC |
| L5 | Bank Interface | TRACED | HB-L5-07122501/A05ECC |
| L6 | Audit Log | TRACED | HB-L6-07122501/A05ECC |

---

## SECTION 7: DEEP ROOT TRACE - SNIFFSNIFF

### SniffSniff Trace Levels (L1-L6)

| Level | Layer | Status | Findings |
|-------|-------|--------|----------|
| L1 | Input Validation | PASSED | All parameters validated |
| L2 | Amount Verification | PASSED | ZAR 50,000.00 within limits |
| L3 | Account Verification | PASSED | Source and beneficiary verified |
| L4 | Fraud Detection | PASSED | No fraud indicators |
| L5 | AML Screening | PASSED | No AML alerts |
| L6 | Sanctions Check | PASSED | No sanctions matches |

### Deep Ledger Trace (L3-L5)

| Level | Component | Status | Reference |
|-------|-----------|--------|-----------|
| L3 | Source Ledger (ABSA) | DEBITED | DL-L3-SRC-ABSA-OB-20251207-F8CE |
| L4 | Nostro Ledger | UPDATED | DL-L4-NOS-ABSA-OB-20251207-F8CE |
| L5 | Beneficiary Ledger (FNB) | PENDING | DL-L5-BEN-ABSA-OB-20251207-F8CE |

---

## SECTION 8: COMPLIANCE & APPROVALS

### AML/KYC Compliance

| Check | Status | Result | Reference |
|-------|--------|--------|-----------|
| KYC - Ordering Party | VERIFIED | PASS | KYC-KC-2020118214 |
| KYC - Beneficiary | VERIFIED | PASS | KYC-BWM-63143136273 |
| AML Screening | COMPLETED | CLEAR | AML-07122501/A05 |
| Sanctions Screening | COMPLETED | CLEAR | SAN-07122501/A05 |
| PEP Check | COMPLETED | CLEAR | PEP-07122501/A05 |
| Transaction Monitoring | ACTIVE | MONITORING | TM-07122501/A05 |

---

## SECTION 9: UNIVERSAL VISIBILITY (UV)

| Field | Value |
|-------|-------|
| Tracking ID | UV-07122501/A05ECC6C-C6C5-41F0-972B-584E |
| Status | TRACKED |
| Timestamp | 2025-12-07T17:09:44.507680+00:00 |

### UV Sync Targets

| Target | Status | Sync Time |
|--------|--------|-----------|
| omnivision | SYNCED | 2025-12-07T17:09:44 |
| korePulse | SYNCED | 2025-12-07T17:09:44 |
| koreGuard | SYNCED | 2025-12-07T17:09:44 |
| koreRouter | SYNCED | 2025-12-07T17:09:44 |
| koreSettlement | SYNCED | 2025-12-07T17:09:44 |
| ull | SYNCED | 2025-12-07T17:09:44 |
| masterVault | SYNCED | 2025-12-07T17:09:44 |

### LICK Authentication

| Field | Value |
|-------|-------|
| LICK Level | Sovereign (SOV) |
| Signature Algorithm | HMAC-SHA256 |
| Key Source | Azure Key Vault (koreconfigsa) |

---

## SECTION 10: ESCROW & SMART CONTRACT

| Field | Value |
|-------|-------|
| Escrow Status | ACTIVE |
| Contract Address | 0xKORE-ESC-07122501A05ECC6C |
| Fund Lock | ENABLED |
| Release Condition | Bank confirmation via webhook |
| Timeout | 24 hours |

---

## SECTION 11: DIGITAL NOTARIZATION & ANCHORING

| Field | Value |
|-------|-------|
| Anchor Network | KoreNet Sovereign Chain |
| Anchor Hash | 0x07122501a05ecc6cc6c541f0972b584e |
| Anchor Status | PENDING_CONFIRMATION |
| Tamper Lock | ENABLED |

### Digital Signatures (4 Signatories)

| Signatory | Role | Status |
|-----------|------|--------|
| BW Maiden Governor | Primary Authority | SIGNED |
| General Benjii | Secondary Authority | SIGNED |
| Kore Society Sovereign DAO Cooperative | Cooperative | SIGNED |
| Notary Public | Notarization | SIGNED |

### Release Codes

| Code Type | Value |
|-----------|-------|
| PID (Primary) | 07122501/A05ECC6C-C6C5-41F0-972B-584E |
| PID (Secondary) | ABSA-OB-20251207-F8CE |
| Settlement TXN ID | KESF-20251207-02e74901 |
| Compliance Cert | CC-20251207-A05ECC6C |

---

## RELATIONSHIP MANAGER

| Field | Value |
|-------|-------|
| Full Name | Mphakong Matsomane |
| Title | Family Office Banker |
| Department | Private Wealth Banking |
| Email | Mphakong.Matsomane@absa.africa |
| Phone | +27 82 867 9484 |

---

**END OF COMPREHENSIVE PAYMENT REPORT**

*Generated by KoreNet FSO Orchestrator v77777.7.7*
