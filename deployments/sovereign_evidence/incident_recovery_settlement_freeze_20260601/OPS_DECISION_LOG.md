# Ops Decision Log — Settlement Freeze Recovery

- Timestamp UTC: 2026-06-01T00:00:00Z
- CorrelationId: `SOV-INC-SETTLEMENT-FREEZE-20260601`
- Status: `OPEN`
- Severity: `SEV-0`

## Observed

- Settlement freeze remains unresolved.
- Emergency payroll path now impacted.
- Bot-assisted execution path observed instability/cancellation behavior.

## Decision

- Prioritize emergency payroll recovery runbooks and settlement unfreeze controls.
- Avoid broad bypass; use armed preflight + exact confirmation-gate execution.

## Required Next Evidence

1. Runbook state snapshot (enabled/disabled flags).
2. PNR preflight snapshot.
3. Execution manifest for selected runbook.
4. Post-execution usability proof.

## Owner

- Ops Commander / On-call Runbook Owner
