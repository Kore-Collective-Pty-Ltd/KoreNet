# INOTRAH R50,000,000 ZAR — Most Recent Payment (2026-12-10 FFC Book Transfer)

**Payment:** ZAR 50,000,000 to INOTRAH (PTY) LTD, Standard Bank account 020739273
**Method:** two-leg japanese pattern — Mercantile vostro funding, then local book transfer from the
KoreNet nostro mirror at Standard Bank (the common treasury ledger) FFC to Inotrah
**Restructure of:** PMT-INOTRAH-ZAR50M-RTN-RESETTLE (Nov 30)
**Parent funding:** TXN-US-QGM-INVESTEC-INOTRAH-20261005165613 (R2.7bn Investec RTC T+0, UETR eccd948d-…)

## Leg 1 — funding (XNG-MXHLPYFP-E840A4F0)
- `NCD-MER2SBZ-INOTRAH-ZAR50M-RESETTLE-FFC-20261210-L1`
- Route: mercantile -> standardbank | MERCANTILE-VOSTRO-ZAR -> KORENET-NOSTRO-ZAR (nostro mirror)
- Settled 2026-12-10T13:37:51 | settlementRef `SETTLE-MER2SBZ-INOTRAH-ZAR50M-RESETTLE-FFC-L1`
- **TRN: `10122602/01140001-3482-54b2-cde7-c24e33638a78`**

## Leg 2 — delivery to Inotrah (XNG-MXHLXOXT-0B5932EA)
- `NCD-MER2SBZ-INOTRAH-ZAR50M-RESETTLE-FFC-20261210-L2`
- Route: KORENET-NOSTRO-ZAR -> 020739273 INOTRAH (PTY) LTD — local book transfer from nostro mirror
- Settled 2026-12-10T13:43:42 | settlementRef `SETTLE-BOOK-INOTRAH-020739273-ZAR50M-RESETTLE-L2`
- **TRN: `10122602/01140001-3481-a1bc-574b-138140dcbfbf`**
- Remittance: /PURP/OTHR FFC INOTRAH (PTY) LTD acct 020739273 - local book transfer from nostro mirror - restructure of PMT-INOTRAH-ZAR50M-RTN-RESETTLE - funding leg XNG-MXHLPYFP-E840A4F0

## Files in this pack
- `crossings-raw.json` — both crossing records in full
- `ledger-entries.json` — member-ledger postings (standardbank + mercantile)
- `TXN-US-QGM-INVESTEC-INOTRAH-20261005165613_record.json` — parent R2.7bn master payment record
- `RTN_EVIDENCE_ENVELOPE_eccd948d.json` — RTN credit evidence envelope (CAMT054 basis, LICK-signed)
- `FINAL_PACK_2700000000_0_ZAR_INNOVATORS_&_TRAIL_B_20261005_165747.pdf` — master final pack PDF
- `RB-INOTRAH-TRUSTED-BENEFICIARY-ONBOARD-001.yaml` — trusted-beneficiary authorization runbook
- `EVIDENCE.md` — this document

## Caveats
- TRNs are present on both legs — the strongest ledger evidence available in this estate.
- bankConfirmed remains false: no bank-originated MT103/MT910/CAMT in this pack. The CAMT statement
  pull on 020739273 is required for ground truth.
- This is the THIRD ledger delivery of the same R50M obligation (RTN, RESETTLE, then this restructure) —
  see reconciliation-analysis-20261214.md. Only bank statements can show what Inotrah actually received.