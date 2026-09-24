# KoreNet Omega 30 #33 — Settlement Reconciliation Intelligence

**SHADOW-MODE**, read-only / propose-only settlement reconciliation. Given a
snapshot of nostro/vostro accounts — each with its **our-book** entries and the
**counterparty bank statement** entries — it matches by reference, classifies
breaks and unmatched items, ages them, and PROPOSES (never posts) remediation.
**It posts no correcting entry and moves no money.**

## What it does

| Signal | Rule (exact `Decimal`) |
|---|---|
| Amount break | both sides present, `|our − their| > tolerance` (material if `≥ materialBreak`) |
| Date break | both sides present, value dates differ |
| Unmatched (our) | reference on our books only |
| Unmatched (their) | reference on the statement only |
| Aging | unmatched item age → `stale` (≥ `staleDays`) / `critical` (≥ `criticalDays`) |

Account status: `RECONCILED` / `BREAKS` / `CRITICAL` (any unmatched item past the
critical age). `allReconciled` is true only when every account matches cleanly.

## Propose-only runbooks (posts nothing, moves no money)

| Runbook | Trigger |
|---|---|
| `RB-RECON-INVESTIGATE-BREAK-001` | material amount break or any date break |
| `RB-RECON-CHASE-UNMATCHED-001` | unmatched item not yet stale |
| `RB-RECON-ESCALATE-STALE-001` | unmatched item past the critical age |
| `RB-RECON-WRITE-OFF-REVIEW-001` | immaterial amount break (write-off review) |

Each proposal carries `CONFIRM RUNBOOK EXECUTION: <id>`. The service posts no
ledger entry — the runbook executor (confirmation phrase + PNR preflight) and a
**human operations officer** decide.

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` · `/readyz` | liveness / readiness |
| POST | `/api/v1/recon/analyze` | analyze a supplied snapshot → LICK-signed report |
| GET | `/api/v1/recon/report` | analyze the live upstream snapshot |
| POST | `/api/v1/recon/accounts` | per-account reconciliation detail |
| POST | `/graphql` | GraphQL query surface |

## MCP tools (`mcp-recon-intelligence-server`)

`recon_getReport`, `recon_analyze`, `recon_accounts` — all SHADOW-MODE /
READ-ONLY / PROPOSE-ONLY.

## Doctrine

- **SHADOW-MODE: posts nothing, moves no money, executes nothing.** Detects and
  proposes; humans decide.
- LICK-signed (`NO_SIGNATURE_NO_TRUST`, fail-closed if key not provisioned).
- Exact `Decimal` for all amounts.
- `correlationId` everywhere; errors → `korenet-settlement-errors`.
- Secrets from Azure Key Vault via Workload Identity only.
- Inbound RS256 JWT verification, fail-closed when `RECON_AUTH_ENFORCE=true`.

## Configuration

See [.env.example](../../../services/omega30/recon-intelligence/.env.example) for
the full knob set (`RECON_AMOUNT_TOLERANCE`, `RECON_STALE_DAYS`,
`RECON_CRITICAL_DAYS`, `RECON_MATERIAL_BREAK`).

## Test / lint

```bash
cd services/omega30/recon-intelligence
pip install -r requirements.txt pytest black isort
black --check recon tests && isort --check-only --profile black recon tests
RECON_LICK_ALLOW_DEV_KEY=true PYTHONPATH=$PWD pytest tests/ -q
```
