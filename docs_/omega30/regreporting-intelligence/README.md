# KoreNet Omega 30 #35 — Regulatory Reporting Intelligence

**SHADOW-MODE**, read-only / propose-only regulatory-reporting completeness &
timeliness surveillance. Given a reporting snapshot of obligations (each with its
filings across regulatory frameworks), it scores deterministic completeness and
timeliness findings and PROPOSES (never files or submits) remediation.
**It files no report, submits nothing to any regulator, executes nothing.**

## What it does

| Finding | Deterministic rule | Weight |
|---|---|---|
| Completeness shortfall | ≥ `completenessMinFilings` incomplete filings AND field ratio < `completenessMinRatio` | 35 |
| Coverage gap | missing jurisdictions ≥ `coverageMinJurisdictions` | 30 |
| Late submission | ≥ `latenessMinFilings` filings AND late ratio ≥ `latenessRatio` | 25 |
| Submission gap | declared `coverageGaps` ≥ `submissionGapThreshold` | 30 |

Known frameworks: **Basel III**, **Basel IV**, **CRS**, **FATCA**, **MiFIR**
(unrecognised codes fall back to `GENERIC`). The obligation **score** is the
capped weighted sum (0–100). Status: `CLEAR` / `MONITOR` (≥ `monitorScore`) /
`ALERT` (≥ `alertScore`). Reported values use exact `Decimal`; **no PII is
received or emitted** — only obligation labels, framework codes, filing
identifiers, and jurisdictions.

## Propose-only runbooks (files nothing, submits nothing)

| Runbook | Trigger |
|---|---|
| `RB-REG-PROPOSE-FILING-001` | `ALERT` obligation — draft the missing filing(s) for a reporting-officer review |
| `RB-REG-COMPLETENESS-REVIEW-001` | `MONITOR` obligation — open a field-completeness review |
| `RB-REG-LATE-SUBMISSION-001` | `late-submission` finding — escalate the timeliness breach for review |
| `RB-REG-COVERAGE-GAP-001` | `ALERT` obligation with a coverage-gap or submission-gap — open a jurisdiction-coverage remediation |

Each proposal carries `CONFIRM RUNBOOK EXECUTION: <id>`. A finding never triggers
a filing, submission, or block — the runbook executor (confirmation phrase + PNR
preflight) and a **human reporting officer** decide.

## API

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` · `/readyz` | liveness / readiness |
| POST | `/api/v1/reg/analyze` | analyze a supplied snapshot → LICK-signed report |
| GET | `/api/v1/reg/report` | analyze the live upstream snapshot |
| POST | `/api/v1/reg/obligations` | per-obligation completeness/timeliness assessment |
| POST | `/api/v1/reg/calendar` | flattened filing calendar (due/filed/late/missing) |
| POST | `/api/v1/reg/coverage` | jurisdiction-coverage gap report |
| POST | `/api/v1/reg/propose` | PROPOSE-ONLY runbook proposals |
| POST | `/graphql` | GraphQL query surface |

## MCP tools (`mcp-regreporting-intelligence-server`)

`reg_getReport`, `reg_analyze`, `reg_obligations`, `reg_calendar`,
`reg_coverage`, `reg_propose` — all SHADOW-MODE / READ-ONLY / PROPOSE-ONLY.

## Doctrine

- **SHADOW-MODE: files nothing, submits nothing, executes nothing.** Detects and
  proposes; humans decide.
- LICK-signed (`NO_SIGNATURE_NO_TRUST`, fail-closed if key not provisioned).
- Exact `Decimal` for reported values; **no PII received, stored, or logged**.
- `correlationId` everywhere; errors → `korenet-compliance-errors`.
- Secrets from Azure Key Vault via Workload Identity only.
- Inbound RS256 JWT verification, fail-closed when `REG_AUTH_ENFORCE=true`.

## Configuration

See [.env.example](../../../services/omega30/regreporting-intelligence/.env.example)
for the full completeness/timeliness-tuning knob set.

## Test / lint

```bash
cd services/omega30/regreporting-intelligence
pip install -r requirements.txt pytest black isort
black --check reg tests && isort --check-only --profile black reg tests
REG_LICK_ALLOW_DEV_KEY=true PYTHONPATH=$PWD pytest tests/ -q
```
