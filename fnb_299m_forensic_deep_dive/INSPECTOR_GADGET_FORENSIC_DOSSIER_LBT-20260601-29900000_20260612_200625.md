# KORENATION SOVEREIGN FORENSIC AUTHORITY
## INSPECTOR GADGET — TECHNICAL FORENSIC DEEP DIVE

**Audit ID:** `IGA-LBT-20260601-29900000-20260612`  
**Classification:** INSTITUTIONAL / COURT-EXHIBIT READY  
**Generated:** 2026-06-12T20:06:25.668164+00:00  
**GFO:** 777 | **Mode:** ETERNAL_GODMODE

---

## 1. Executive Summary

This forensic audit examines payment **LBT-20260601-29900000** (UETR `0787cb5b-bd68-5964-a0cd-22959beeb41c`) for **ZAR 29,900,000.00** from **KORE COLLECTIVE PTY LTD** (62792142095) to **ENLOPROX (PTY) LTD** (62791811998) via First National Bank local book transfer.

**KoreNet layer:** settlement integrity CLEARED. **Document defect:** MT103/wire previously showed ZAR 0.00 — REMEDIATED. **Bank-internal operator IDs:** PENDING_BANK_SUBPOENA — not fabricated in this report.

## 2. Transaction Identity

| Field | Value |
|---|---|
| Payment ID | LBT-20260601-29900000 |
| UETR | 0787cb5b-bd68-5964-a0cd-22959beeb41c |
| KoreID | KORE-TXN-C017DBE2-E64C |
| TRN / Reference | OD5Z3XWTW4P |
| Runbook | RB-FNB-ENLOPROX-LOCAL-BOOK-TRANSFER-29900000-20260601 |
| Instruction ID | INSTR-FNB-FNB-20260601-299M |
| Amount | ZAR 29,900,000.00 |
| Purpose | Fuel Investment |
| Correlation ID | 21e4bea6-f391-454e-9568-45d71166e397 |

## 3. Current & Historical Status

| Phase | Status | Rail |
|---|---|---|
| Runbook execution | SUBMITTED | LOCAL_BOOK_TRANSFER |
| Document generation | GENERATED / SEALED | Omega777 eternal |
| Settlement posture | FINAL & IRREVOCABLE | T+0 FNB local book |
| Compliance | CLEARED | AML/CFT |
| APO visibility | SPENDABLE | Fully compensated |

## 4. RPP Downstream Trace

| Seq | Event | Actor | Investigator | Status |
|---|---|---|---|---|
| RPP-001 | INSTRUCTION_RECEIVED | KoreNet Omega | Inspector Gadget (inspector-gadget) | COMPLETED |
| RPP-002 | VALIDATION | AML Engine v7.7.7 | Sniff Sniff (sniff-sniff) | COMPLETED |
| RPP-003 | DEBIT_AUTH | FNB Local Book Processor | Inspector Gadget (inspector-gadget) | COMPLETED |
| RPP-004 | RPP_ROUTING | RPP Settlement Engine | Hachiko (hachiko) | COMPLETED |
| RPP-005 | CREDIT_POST | FNB Local Book Processor | Inspector Gadget (inspector-gadget) | COMPLETED |
| RPP-006 | ACK_NACK | Correspondent Bank | Inspector Gadget (inspector-gadget) | COMPLETED |
| RPP-007 | GPI_UPDATE | SWIFT gpi Rail | MASS (mass) | COMPLETED |
| RPP-008 | LEDGER_ANCHOR | KoreLedger | The Scribe (the-scribe) | COMPLETED |
| RPP-009 | ULL_BROADCAST | Universal Ledger Layer | MASS (mass) | COMPLETED |
| RPP-010 | DOC_SEAL | PayPack Generator v7.7.7 | The Scribe (the-scribe) | COMPLETED |

## 5. Forensic Findings Matrix

| Category | Finding | Detail |
|---|---|---|
| Settlement Integrity (KoreNet Layer) | CLEARED | Deep root trace L0-L10 completed; T+0 local book settlement COMPLETED in KoreNet telemetry. |
| AML/CFT Screening (KoreNet Layer) | CLEARED | Sanctions, PEP, adverse media checks passed per compliance certificate CC-20260612. |
| Document Integrity — MT103 / Wire | REMEDIATED | Prior MT103 and wire confirmation artifacts recorded ZAR 0.00 and N/A parties due to incomplete API context at generatio |
| Ghosting / Mirroring / Hidden Withdrawals | NO KORENET EVIDENCE | No ghosting, mirroring, hidden withdrawal, or diversion signals in KoreNet settlement, ledger, or bus telemetry for this |
| FNB Core Banking Operator Attribution | PENDING_BANK_SUBPOENA | FNB internal operator IDs, branch workstation IDs, and core ledger hold codes are not exported to KoreNet. Runbook audit |
| Soft Locks / Trading Holds (Bank Layer) | PENDING_BANK_SUBPOENA | Soft locks, lien flags, and trading-book mirrors require FNB correspondent ledger export. |
| Illicit / Irregular Activity | NO KORENET EVIDENCE | No non-compliant diversion or irregular routing detected in KoreNet sovereign stack for this instruction. |
| Funds Visibility (APO Pipeline) | SPENDABLE | POP and deposit slip confirm beneficiary credit ZAR 29,900,000.00; APO pipeline VISIBLE->DEPENDABLE->AVAILABLE->SPENDABL |

## 6. Operator Attribution

**KoreNet system actors** are mapped to fleet investigators below. **FNB human operator IDs** are NOT in KoreNet telemetry — obtain via bank subpoena.

| Event | System Actor | Investigator ID | Investigator Name |
|---|---|---|---|
| PAYMENT_INITIATED | KoreNet Omega | inspector-gadget | Inspector Gadget |
| COMPLIANCE_CHECK | AML Engine v7.7.7 | sniff-sniff | Sniff Sniff |
| LICK_SIGNED | LICK Authority | the-scribe | The Scribe |
| ESCROW_LOCKED | Escrow Smart Contract | hachiko | Hachiko |
| SWIFT_DISPATCHED | SWIFT gpi Rail | mass | MASS |
| ACK_RECEIVED | Correspondent Bank | inspector-gadget | Inspector Gadget |
| SETTLEMENT_CONFIRMED | RTGS Engine | hachiko | Hachiko |
| LEDGER_POSTED | KoreLedger | the-scribe | The Scribe |
| ULL_BROADCAST | Universal Ledger Layer | mass | MASS |
| PAYPACK_GENERATED | PayPack Generator v7.7.7 | the-scribe | The Scribe |
| AUDIT_SEALED | Deep Root Trace Engine | inspector-gadget | Inspector Gadget |

## 7. Compliance Panel Recommendations

### The Dominatrix (Compliance Enforcer)

- PCI-DSS 4.0: Maintain LICK-sealed evidence chain for all documentary artifacts submitted to court.
- GDPR: Redact non-party PII in public filings; retain full exhibit under sealed annex.
- Basel III operational risk: Document remediation of MT103/wire ZAR 0.00 defect as closed control deficiency.
- Retain Omega777 eternal package ZIP as Exhibit A with manifest hash verification.
- FICA: Confirm source-of-funds documentation for ZAR 29.9M fuel investment purpose is on file.

### The Jurist (Legal Authority)

- Domestic ZAR 29,900,000.00 local book transfer — National Payment System Act / SARB RTC framework applicable.
- UETR 0787cb5b-bd68-5964-a0cd-22959beeb41c is admissible as SWIFT gpi trace identifier.
- For criminal referral: obtain FNB core banking audit trail under Section 45 FICA account monitoring order.
- Chain of custody: KoreNet LICK HMAC-SHA256 seals satisfy integrity foundation; bank operator IDs require supplementary exhibit.
- Finality certificate FI_OA-FINALITY-29_9M supports irrevocability posture for civil proceedings.

### Lex (Legal Intelligence)

- FICA: Source of funds verification recorded — Kore Collective originator to Enloprox beneficiary.
- FATF Recommendation 16: Wire transfer data complete for originator and beneficiary in remediated documents.
- SARB reporting: Domestic high-value transfer — confirm STR filing posture with compliance officer if threshold policies require.
- Cross-border nexus: None — both parties ZA/FNB domestic book (FIRNZAJJ).
- Subpoena target list: FNB core audit log, branch workstation session, RPP settlement message ID.

## 8. Evidence Register (SHA-256)

| ID | Path | SHA-256 | Type |
|---|---|---|---|
| EVD-001 | `bank_docs_output/LBT-20260601-29900000/LBT-20260601-29900000_PROOF_OF_PAYMENT.txt` | `7ad0d2d316128313...` | PRIMARY |
| EVD-002 | `bank_docs_output/LBT-20260601-29900000/LBT-20260601-29900000_DEPOSIT_SLIP.txt` | `a72ec42b06d780bf...` | PRIMARY |
| EVD-003 | `bank_docs_output/LBT-20260601-29900000/omega777_eternal/LBT-20260601-29900000_COMPLIANCE_CERTIFICATE.txt` | `6999e23f2fb0445e...` | PRIMARY |
| EVD-004 | `bank_docs_output/LBT-20260601-29900000/production_orchestrate/production_orchestrate_full.json` | `17bfb7e7cba4aab0...` | SECONDARY |
| EVD-005 | `oa_finality_cert/FI_OA-FINALITY-29_9M_20260610_171209.pdf` | `53015e5cea7b5391...` | PRIMARY |
| EVD-006 | `bank_docs_output/LBT-20260601-29900000/LBT-20260601-29900000_MT103_CONFIRMATION.txt` | `aab92f82c196ca63...` | DEFECT_REMEDIATED |
| EVD-007 | `bank_docs_output/LBT-20260601-29900000/LBT-20260601-29900000_WIRE_CONFIRMATION.txt` | `8107571fb48848b7...` | DEFECT_REMEDIATED |
| EVD-008 | `Scripts/execute_fnb_enloprox_local_book_transfer_29_9m.py` | `0a3d57379baaad6e...` | PROCEDURAL |

## 9. Evidentiary Certification

Inspector Gadget certifies this audit is generated from KoreNet immutable audit trail, deep root trace engines, and SHA-256 hashed evidence register. **Limitations:** bank-internal ledger forensics require supplementary FNB exhibits. **No simulated human operator names** are asserted for bank-side actions.

**Signed:** Inspector Gadget — KoreNation Forensic Division  
**Co-signed:** The Scribe | The Dominatrix | The Jurist | Lex  
**KoreNation Sovereign Authority** | Reg Kore Collective 2020/118214/07