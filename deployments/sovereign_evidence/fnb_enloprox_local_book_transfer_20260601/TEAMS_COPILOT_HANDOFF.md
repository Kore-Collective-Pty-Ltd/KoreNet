# Teams + Copilot Handoff (No External Console)

Correlation: `SOV-FNB-ENLOPROX-LBT-20260601`

## Root blocker confirmed

The runbook executor currently lists only these registered runbooks:

- `RB-EMERGENCY-PAYROLL-NEW-RUN-T0` (disabled for execution)
- `RB-EMERGENCY-PAYROLL-OVERRIDE-BATCH` (disabled for execution)
- `RB-GLOBAL-VAULT-SYNC-PAIRING-001`
- `RB-GODMODE-ORCH-DRYVERIFY-001`
- `RB-GODMODE-ORCH-PRODVERIFY-002`

`RB-FNB-ENLOPROX-LOCAL-BOOK-TRANSFER-29900000-20260601` is **not registered**, so execution cannot proceed yet.

## What to post in Teams (copy/paste)

```text
REQUEST: Register and execute runbook
CorrelationId: SOV-FNB-ENLOPROX-LBT-20260601
RunbookId: RB-FNB-ENLOPROX-LOCAL-BOOK-TRANSFER-29900000-20260601
Settlement: T+0 IMMEDIATE
Rail: LOCAL_BOOK_TRANSFER
Amount: ZAR 29,900,000.00
Purpose: Fuel Investment
Reference: TEST / FUEL INVESTMENT
Destination: ENLOPROX (PTY) LTD / 62791811998 / Gold Business Account / FIRNZAJJ
Verification: FNB Electronic Stamp / OD5Z3XWTW4P

Required preflight:
- state=Armed
- killSwitchArmed=false

Required confirmation phrase:
CONFIRM RUNBOOK EXECUTION: RB-FNB-ENLOPROX-LOCAL-BOOK-TRANSFER-29900000-20260601

Required completion evidence:
1) payment execution
2) credit posting
3) immediate usability
4) no holds/restrictions
```

## File to attach in Teams or Copilot

Attach this JSON file:
`runbook_registration_request.json`

## After registration

As soon as runbook registration is confirmed, execution from Copilot can be retried immediately with the same confirmation phrase.
