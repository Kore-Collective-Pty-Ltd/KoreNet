# Payment Claim Pack — INOTRAH (Innovators & Trail Blazers Holdings)

**Prepared by:** Kore Collective Pty Ltd — KoreNet Treasury Operations
**Date:** 2026-12-15
**Purpose:** Bank submission pack — contract + invoice + settlement evidence for the ZAR payment to INOTRAH.

## Payment summary (as settled)

| Field | Value |
|---|---|
| Amount | ZAR 2,700,000,000.00 |
| Currency | ZAR |
| Rail | RTC (Real-Time Clearing), T+0, BankservAfrica |
| Sender | Kore Collective Pty Ltd — Investec Bank Limited (IVESZAJJ), acct 50023258486, vault INVESTEC-NOSTRO-MARJORIE-20B |
| Beneficiary | Innovators & Trail Blazers Holdings (INOTRAH), reg 2017/334074/07 — The Standard Bank of South Africa (SBZAZAJJ), branch 011842, acct 020739273 |
| KoreNet TRN | MX-20261005-INOTRAH2P7B |
| Instruction ID | KORE-TXN-94B3C5EB-6E56 |
| UETR | eccd948d-389e-4f08-81d2-25e80e960eb6 |
| Settlement status | COMPLETED → ECONOMICALLY_FINAL (interbank_settled=1, nostro_confirmed=1) |
| Settled | 2026-10-06 (finality recorded 2026-10-13) |

## Contract match

- **Contract:** `INOTRAH Contract-Signed.pdf` — Sales and Purchase Agreement for semi-refined gold (Au), seller INNOVATORS AND HOLDINGS (PTY) LIMITED (Keketso Mohale), CIF Dubai Airport, 12-month term.
- **Payment clause:** TT or MT103 or USDT within 24 hours of ASSAY report release, prior to transfer of ownership.
- **Invoice:** `INOTRAH INV-2.7B.pdf` (scanned; amount per title ZAR 2.7B — owner to confirm 2.72B vs 2.7B variance before submission).
- **Settlement evidence:** `RTN_EVIDENCE_ENVELOPE_eccd948d.json`, `TXN-US-QGM-INVESTEC-INOTRAH-20261005165613_record.json` (full orchestration record), final pack `FINAL_PACK_2700000000_0_ZAR_INNOVATORS_&_TRAIL_B_20261005_165747.pdf` held in `payment_confirmations/investec_2p7b_zar_stdbank_inotrah_us_qgm_t0/`.

## Submission notes

- For **Investec** (ordering bank): contract + invoice substantiate the payment instruction for TRN MX-20261005-INOTRAH2P7B.
- For **Standard Bank** (beneficiary bank): beneficiary claims credit against invoice + contract; cite UETR eccd948d-389e-4f08-81d2-25e80e960eb6 and TRN.
- **Open item:** invoice is a scanned PDF with no text layer; amount discrepancy (2.72B vs 2.7B) unresolved — verify before dispatch.
