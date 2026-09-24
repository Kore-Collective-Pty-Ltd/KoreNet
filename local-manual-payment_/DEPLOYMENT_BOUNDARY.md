# DEPLOYMENT BOUNDARY — Manual Payments Hold Card (Template)

**Status:** Purple Light (Hold) · **Mode:** Manual Record Only · **Logging:** LICK Logging Reference

This package is a **read-only record/display template**. It is generated as a
non-fabricating scaffold: every authoritative financial value is a
`SOURCE REQUIRED` placeholder that MUST be populated from an approved-workflow
record before the card represents anything real.

## What this package IS

- A static, inert HTML/CSS/JS card that **displays** a manual-payment hold record.
- A documentation/runbook-role artifact, consistent with the KCM1 Payroll
  Readiness Runbook Correction (documentation + owner visibility only).
- A container for human-authored evidence, receipt, audit, and correlation IDs
  that already exist under an approved financial workflow.

## What this package IS NOT

- **NOT payment execution** — it cannot initiate, hold, release, or move funds.
- **NOT bank connectivity** — no bank, nostro, SWIFT, or rail integration.
- **NOT transaction authorization** — it authorizes nothing.
- **NOT payroll execution** — payroll runs only under the approved payroll workflow.
- **NOT proof of funds** — it is a record display, not evidence that any balance exists.
- **NOT credential storage** — no card numbers, PAN, CVV/CVC, PIN, track/chip, or
  sensitive authentication data may ever be placed in these files.
- **NOT a signed or armed artifact** — no LICK signature, arming, or go-live authority
  is conferred by this package.

## Non-fabrication rule (mandatory)

The title label "10MM" is a **caption only**. It is NOT an authoritative amount.
Do not enter any monetary figure, account reference, approver identity, receipt ID,
LICK reference, or correlation ID unless it is copied verbatim from the actual
approved-workflow source record. If the source record is unavailable, the field
stays `SOURCE REQUIRED` and the card remains a template.

## Approved flow this record documents (informational)

```
Human completes runbook
        ↓
Evidence captured
        ↓
Audit receipt generated
        ↓
Receipt reviewed
        ↓
Existing approved financial workflow used
```

Money movement, if any, happens **only** in the existing approved financial
workflow — never in this package.
