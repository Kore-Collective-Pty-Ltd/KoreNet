# INOTRAH R500,000,000 ZAR — Common Treasury Account Evidence Pack

**Payment:** ZAR 500,000,000 local book transfer — ZA Treasury Standard Bank -> INOTRAH (PTY) LTD 020739273 (SBZAZAJJXXX)
**Posted to:** common treasury account (per crossing remittance evidence)
**Beneficiary:** INOTRAH (PTY) LTD / INNOVATORS AND TRAILBLAZERS HOLDINGS, reg 2017/334074/07
**Assembled:** 2026-12-14

## Settlement records

### XNG-MWQXL02V-75E347CC — `NCD-SBZ-BOOK-INOHRAH-ZAR500M-001`
- standardbank -> standardbank | rail internal | unified
- Created 2026-11-21T21:39:32 | matched 2026-11-21T21:39:38 | settled 2026-11-21T21:39:47
- Settlement ref `SETTLE-SBZ-INOTRAH-ZAR500M-001` | match ref `BOOK-LEG-INOTRAH-020739273-500M`
- Remittance: Local book transfer ZA Treasury Standard Bank to Inotrah 020739273 SBZAZAJJXXX - posted to common treasury account

### XNG-MX28F5RS-C5405640 — `NCD-SBZ-BOOK-INOHRAH-ZAR500M-TRN`
- fnb -> standardbank | rail rtn | unified
- Created 2026-11-29T19:28:23 | matched 2026-11-29T19:31:25 | settled 2026-11-29T19:31:37
- Settlement ref `SETTLE-SBZ-INOHRAH-ZAR500M-TRN` | match ref `POST-20261129193117-C6E7E4F0`
- Remittance: Resend via node desk - Kore Collective FNB 62792142095 to Inotrah Standard Bank 421058796 via RTN (FNBEXEC RJCT AG01; local book leg)

## Files
- `POP-03-SBZTreasury-Inotrah-ZAR500M.pdf` — node-desk proof of payment artifact (2026-11-21 evidence pack)
- `crossings-raw.json` — raw crossing records
- `EVIDENCE.md` — this document

## Caveats
- POP PDFs in the 2026-11-21 pack are node-desk generated artifacts, not bank-originated MT103/MT910.
  Ground truth requires the CAMT/statement pull on account 020739273.
- The same beneficiary account also carries R2.72bn x2 duplication (see reconciliation-analysis-20261214.md).