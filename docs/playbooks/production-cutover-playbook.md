# Production Cutover Playbook

## Go-Live / Cutover to Production

### Overview

Procedure for cutting a service, integration, or environment over to production. Cutover
is the moment intention becomes irreversible effect — gates are strictest here.

### Prerequisites

- Go-live readiness verified: kill-switch armed-tested, PNR preflight passing
- Rollback path tested within the last deployment window, not assumed
- All integrations verified in shadow/preview mode
- Owner or delegated authority sign-off recorded

### Procedure

1. Final readiness check: `service-health`, `deployment-health`, `queue-health` all green
2. Freeze competing changes in the cutover window
3. Execute cutover in declared order; each step verified before the next
4. Post-cutover soak: elevated monitoring, error/watchdog alerting at tightest thresholds
5. Declare cutover complete only after the soak window is clean
6. `audit-write` the cutover record: version, evidence, approvals, soak result

### Hard Rules

- Cutover is not "deploy and watch" — verification gates between every step
- Any financial-surface cutover requires the standing authorization chain
- Failed soak = failed cutover; rollback, not tolerance
- Cutover windows are declared; out-of-window changes are regression risk, not progress
