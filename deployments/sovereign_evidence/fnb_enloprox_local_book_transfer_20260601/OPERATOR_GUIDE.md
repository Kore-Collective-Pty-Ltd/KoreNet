# FNB Local Book Transfer Runbook — ENLOPROX Treasury Funding

Generated: 2026-06-01T00:00:00Z  
Correlation: `SOV-FNB-ENLOPROX-LBT-20260601`

## Scope

This pack defines a gated runbook proposal for a one-time local book transfer to ENLOPROX (PTY) LTD.

- **Runbook ID:** `RB-FNB-ENLOPROX-LOCAL-BOOK-TRANSFER-29900000-20260601`
- **Amount:** `R29,900,000.00`
- **Currency:** `ZAR`
- **Rail:** `LOCAL_BOOK_TRANSFER`
- **Settlement:** `T+0 IMMEDIATE`
- **Purpose:** `Fuel Investment`
- **Reference:** `TEST / FUEL INVESTMENT`

## Beneficiary

- **Entity:** ENLOPROX (PTY) LTD
- **Registration Number:** 2011 / 010916 / 07
- **Account Type:** Gold Business Account
- **Account Number:** 62791811998
- **Status:** Active Account (open and transacting)
- **Branch Code:** 220629
- **Branch:** Umhlanga Crescent 501
- **SWIFT:** FIRNZAJJ
- **Date Opened:** 22 Nov 2018

## Verification Element

- FNB Electronic Stamp
- Reference Number: `OD5Z3XWTW4P`

## Confirmation Gate (Exact Match Required)

`CONFIRM RUNBOOK EXECUTION: RB-FNB-ENLOPROX-LOCAL-BOOK-TRANSFER-29900000-20260601`

## Fail-Closed Controls

1. PNR preflight must return `state=Armed` and `killSwitchArmed=false`.
2. Exact confirmation phrase must match runbook ID.
3. One-time only; no rollover, no extension.
4. Execution is valid only if all post-conditions are met:
   - payment execution confirmed;
   - credit posting confirmed;
   - funds immediately usable;
   - no restrictions/holds.

## Evidence Artifacts Required After Execution

1. Execution manifest with UTC timestamp and correlationId.
2. Bank confirmation proving credit posting and immediate usability.
3. Settlement/reconciliation proof.
4. Exception payloads (if any).

## Important

This folder does **not** execute funds. It provides a runbook proposal and operator controls. Live execution requires an approved, registered runbook and the exact confirmation phrase above.
