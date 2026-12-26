# INOTRAH R50,000,000 ZAR — Payment Evidence Pack

**Beneficiary:** INOTRAH (PTY) LTD / INNOVATORS AND TRAILBLAZERS HOLDINGS (reg 2017/334074/07)
**Beneficiary account:** 020739273 — The Standard Bank of South Africa (SBZAZAJJ), branch 011842
**Origin funding:** KORE COLLECTIVE PTY LTD / Investec nostro (INFINITY_FUND), ref parent TXN-US-QGM-INVESTEC-INOTRAH-20261005165613 (R2.7bn RTC T+0, UETR eccd948d-389e-4f08-81d2-25e80e960eb6)
**Assembled:** 2026-12-14 — node-desk crossing book, ledger-level evidence

## Settlement chain (all SETTLED in node-desk crossing book)

### XNG-MX3E3VZ5-A706CBF8 — `KORE-INVE-MASTERVAULT-FNBNOSTRO-50M-ZAR-INOTRAH-20261130`
- Route: investec -> investec | rail internal | unified
- Amount: ZAR 50,000,000
- Created 2026-11-30T14:55:21 / settled 2026-11-30T14:55:25
- Settlement ref: `SETTLE-KORE-INVE-MASTERVAULT-FNBNOSTRO-50M-ZAR-INOTRAH-20261130`
- Debit account: SOV-IVESZAJJ-M-TREASURY | Credit: SOV-FIRNZAJJ-NOSTRO-ZAR (FNB ZAR NOSTRO AT INVESTEC)
- Remittance: ZAR 50,000,000 master vault to FNB nostro at Investec - further credit to INOTRAH (PTY) LTD beneficiary account 020739273 Standard Bank SBZAZAJJ - internal nostro crossing

### XNG-MX3E6W74-0361F78B — `PMT-INOTRAH-ZAR50M-RTN-20261130`
- Route: investec -> standardbank | rail rtn | unified
- Amount: ZAR 50,000,000
- Created 2026-11-30T14:57:42 / settled 2026-11-30T14:57:55
- Settlement ref: `SETTLE-PMT-INOTRAH-ZAR50M-RTN-20261130`
- Debit account: SOV-FIRNZAJJ-NOSTRO-ZAR | Credit: 020739273 (INOTRAH (PTY) LTD / INNOVATORS AND TRAILBLAZERS HOLDINGS)
- Remittance: ZAR 50,000,000 onward credit - FNB nostro at Investec to INOTRAH (PTY) LTD beneficiary account 020739273 Standard Bank SBZAZAJJ - funded by crossing XNG-MX3E3VZ5-A706CBF8

### XNG-MX3JLBNF-EC77F61B — `PMT-INOTRAH-ZAR50M-RTN-RESETTLE`
- Route: investec -> standardbank | rail rtn | unified
- Amount: ZAR 50,000,000
- Created 2026-11-30T17:28:53 / settled 2026-11-30T17:28:58
- Settlement ref: `SETTLE-PMT-INOTRAH-ZAR50M-RTN-RESETTLE-20261130`
- Debit account: SOV-FIRNZAJJ-NOSTRO-ZAR | Credit: 020739273 (INOTRAH (PTY) LTD - INNOVATORS AND TRAILBLAZERS HOLDINGS)
- Remittance: RESETTLE: R50M to INOTRAH (PTY) LTD Standard Bank 020739273 - re-dispatch through remediated path

### XNG-MXHLPYFP-E840A4F0 — `NCD-MER2SBZ-INOTRAH-ZAR50M-RESETTLE-FFC-20261210-L1`
- Route: mercantile -> standardbank | rail internal | unified
- Amount: ZAR 50,000,000
- Created 2026-12-10T13:37:15 / settled 2026-12-10T13:37:51
- Settlement ref: `SETTLE-MER2SBZ-INOTRAH-ZAR50M-RESETTLE-FFC-L1`
- **TRN: `10122602/01140001-3482-54b2-cde7-c24e33638a78`** (linked 2026-12-10T13:38:23)
- Debit account: MERCANTILE-VOSTRO-ZAR | Credit: KORENET-NOSTRO-ZAR (KoreNet nostro mirror at Standard Bank FFC INOTRAH)
- Remittance: /PURP/OTHR Route funding MERCANTILE-VOSTRO-ZAR -> KORENET-NOSTRO-ZAR - Vostro Mercantile to nostro mirror FFC INOTRAH - restructure of PMT-INOTRAH-ZAR50M-RTN-RESETTLE

### XNG-MXHLXOXT-0B5932EA — `NCD-MER2SBZ-INOTRAH-ZAR50M-RESETTLE-FFC-20261210-L2`
- Route: standardbank -> standardbank | rail internal | unified
- Amount: ZAR 50,000,000
- Created 2026-12-10T13:43:16 / settled 2026-12-10T13:43:42
- Settlement ref: `SETTLE-BOOK-INOTRAH-020739273-ZAR50M-RESETTLE-L2`
- **TRN: `10122602/01140001-3481-a1bc-574b-138140dcbfbf`** (linked 2026-12-10T13:43:58)
- Debit account: KORENET-NOSTRO-ZAR | Credit: 020739273 (INOTRAH (PTY) LTD)
- Remittance: /PURP/OTHR FFC INOTRAH (PTY) LTD acct 020739273 - local book transfer from nostro mirror - restructure of PMT-INOTRAH-ZAR50M-RTN-RESETTLE - funding leg XNG-MXHLPYFP-E840A4F0

## Honest evidence caveats

1. All evidence above is **ledger-level** (node-desk crossing book). bankConfirmed=false — no bank-originated
   confirmation exists in this pack. The CAMT/statement pull for account 020739273 is the ground-truth step.
2. The R50M appears **three times** as delivery-style credits (RTN-20261130, RTN-RESETTLE, and the Dec 10 FFC
   restructure L2). Reconciliation analysis flags this as redelivery of one obligation, but only bank statements
   can prove what the beneficiary actually received.
3. This folder also contains the parent R2.7bn transaction record, RTN evidence envelope, final pack PDF,
   and the trusted-beneficiary onboarding runbook (the contractual authorization artifact).

## Files in this pack
- `crossings-raw.json` — full raw crossing records for the R50M chain
- `TXN-US-QGM-INVESTEC-INOTRAH-20261005165613_record.json` — original parent payment record (source contract data)
- `RTN_EVIDENCE_ENVELOPE_eccd948d.json` — RTN rail evidence envelope, UETR eccd948d
- `FINAL_PACK_2700000000_0_ZAR_INNOVATORS_&_TRAIL_B_20261005_165747.pdf` — original final pack PDF
- `RB-INOTRAH-TRUSTED-BENEFICIARY-ONBOARD-001.yaml` — trusted beneficiary onboarding runbook (contract/authorization)
- `EVIDENCE.md` — this document