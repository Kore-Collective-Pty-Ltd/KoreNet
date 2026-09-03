# Manual Payments Hold Card — Template (`local-manual-payment`)

A **read-only, non-fabricating** record-display card. It is a documentation /
runbook-role artifact only — **it does not execute, authorize, or move funds.**

- **Status:** Purple Light (Hold)
- **Mode:** Manual Record Only
- **Logging:** LICK Logging Reference
- **Title label:** "10MM" is a caption only — **not** an authoritative amount.

## Files

| File | Purpose |
|---|---|
| `index.html` | The card markup (banners, record grid, flow, boundaries). |
| `style.css` | Presentation only. |
| `app.js` | **Inert** renderer — reads `runbook.json` and displays it. No payment/network/authorization code paths. |
| `runbook.json` | The record data. All authoritative fields are `SOURCE REQUIRED` placeholders. |
| `deployment-card.txt` | Plain-text summary of the card and its boundaries. |
| `DEPLOYMENT_BOUNDARY.md` | Full statement of what this package is and is not. |
| `README.md` | This file. |

## Non-fabrication rule (mandatory)

Do **not** enter any monetary figure, account reference, approver identity, or
receipt/audit/correlation/LICK ID unless it is copied verbatim from the actual
approved-workflow source record. Fields left as `SOURCE REQUIRED` render as
missing and must not be invented, estimated, or autocompleted.

To populate real values, edit only the `record` object in `runbook.json`, using
the approved-workflow source record as the sole source.

## Run locally (static, read-only)

Any static file server works. For example:

```bash
cd local-manual-payment
python3 -m http.server 8080
```

Then open <http://localhost:8080>.

The page only reads the bundled `runbook.json` over same-origin; it contacts no
external endpoint and can move no money.

## What this is not

Not payment execution · not bank connectivity · not SWIFT execution · not
credential storage · not payroll execution · not transaction authorization ·
not proof of funds · not a signed or armed artifact. Actual payment/payroll
execution remains solely under the existing approved financial workflow.
