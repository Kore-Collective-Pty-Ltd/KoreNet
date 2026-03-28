# FNB TREASURY TO BW MAIDEN TRANSFER CONFIRMATION

**Generated:** 2025-12-08 02:22:40 UTC
**KoreNet FSO Orchestrator v77777.7.7**

---

## TRANSACTION SUMMARY

| Field | Value |
|-------|-------|
| KoreID | 12082501/FE133867-D762-42C0-A2A5-0C7CA17B98E4 |
| UETR | 8b681940-6493-409c-a1f2-361f94bc11ea |
| TRN | FNB-OB-20251208-7D7C |
| Amount | ZAR 60,000.00 |
| Payment Type | DOMESTIC_EFT |
| Settlement | T+0 Immediate |
| Status | **COMPLETED** |

---

## SOURCE ACCOUNT (FNB Treasury)

| Field | Value |
|-------|-------|
| Account Name | Kore Collective Pty Ltd - FNB Treasury |
| Account Number | 62924580218 |
| Bank | First National Bank |
| SWIFT/BIC | FIRNZAJJ |
| Branch Code | 250655 |
| CoreLedger ID | KC-CORELEDGER-FNB-TREASURY |

---

## BENEFICIARY ACCOUNT (Cheques)

| Field | Value |
|-------|-------|
| Account Holder | Bryan Wayne Maiden |
| Account Number | 63143136273 |
| Bank | First National Bank |
| SWIFT/BIC | FIRNZAJJ |
| Branch Code | 250655 |
| Account Type | Cheques Account |

---

## LICK AUTHENTICATION

| Field | Value |
|-------|-------|
| Algorithm | HMAC-SHA256 |
| Key Source | Sovereign LICK |
| Authentication | VALIDATED |
| Payment Signature | 6056df98428603a1f2245d791ade5b09... |
| Settlement Signature | 7b6c668bd94ad5c1ea882333255a3926... |

---

## OMNIVISION UV

| Field | Value |
|-------|-------|
| UV Tracking ID | UV-12082501/FE133867-D762-42C0-A2A5-0C7CA17B98E4 |
| Status | SYNCED |
| Systems Synced | 10 |

**Sync Targets:**
- omnivision: SYNCED
- korePulse: SYNCED
- koreGuard: SYNCED
- koreRouter: SYNCED
- koreSettlement: SYNCED
- ull: SYNCED
- masterVault: SYNCED
- balkc: SYNCED
- coreLedger: SYNCED
- escrowContract: SYNCED

---

## ESCROW SMART CONTRACT

| Field | Value |
|-------|-------|
| Escrow ID | ESC-20251208022240-FE133867 |
| Contract Hash | 5a7844f6792e1c4d0abb6d686dc3af97... |
| Status | RELEASED |
| Released At | 2025-12-08T02:22:40.673222Z |

**Release Conditions:**
- BANK_CREDIT_CONFIRMATION: MET
- LICK_SIGNATURE_VALID: MET
- UV_SYNC_COMPLETE: MET

---

## SETTLEMENT

| Field | Value |
|-------|-------|
| Settlement ID | FNB-SETTLE-20251208022240-8b681940 |
| Settlement Type | T+0 (Same Day) |
| Status | SETTLED |
| Debit | POSTED |
| Credit | POSTED |
| Interbank Clearing | COMPLETED |

---

## CUSTOMER RELEASE

| Field | Value |
|-------|-------|
| Release ID | CREL-20251208022240-136273 |
| Status | RELEASED_TO_CUSTOMER |
| Funds Availability | IMMEDIATE |
| Visibility | SPENDABLE |

---

## MT103 MESSAGE

```
{1:F01FIRNZAJJXXXX0000000000}
{2:I103FIRNZAJJXXXXN}
{3:{108:8b681940-6493-409c-a1f2-361f94bc11ea}}
{4:
:20:FNB-OB-20251208-7D7C
:23B:CRED
:32A:251208ZAR60000.00
:33B:ZAR60000.00
:50K:/62924580218
Kore Collective Pty Ltd - FNB Treasury
70 Kruger Street President Park AH,
:52A:FIRNZAJJ
:53A:FIRNZAJJ
:57A:FIRNZAJJ
:59:/63143136273
Bryan Wayne Maiden
FNB Bank City, Simmonds Street, Joh
:70:KC-FNB-TREASURY-BWM-T0
12082501/FE133867-D762-42C0-A2A5-0C7CA17B98E4
:71A:OUR
:72:/ACK/REQUEST ACKNOWLEDGMENT
/REC/DOMESTIC EFT T+0 SETTLEMENT
-}
{5:{MAC:00000000}{CHK:000000000000}}
```

---

## DIGITAL SIGNATURES (4 Signatories)

| Signatory | Status | Role |
|-----------|--------|------|
| BW Maiden Governor | SIGNED | Primary Authority |
| General Benjii | SIGNED | Secondary Authority |
| Kore Society Sovereign DAO Cooperative | SIGNED | Cooperative |
| Notary Public | SIGNED | Notarization |

---

## COMPLIANCE CERTIFICATION

This document certifies that the above transaction has been:
- Processed in accordance with SARB regulations
- Cleared through AML/KYC verification
- Settled via T+0 immediate settlement
- Released to customer with immediate availability
- Digitally notarized and blockchain anchored

**Compliance Certificate:** CC-20251208-FE133867

---

*KORE COLLECTIVE PTY LTD | Registration: 2020/118214/07*
*This document is digitally signed and tamper-protected*
*Generated: 2025-12-08 02:22:40 UTC*
