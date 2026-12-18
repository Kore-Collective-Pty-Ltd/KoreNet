# Playbook: Connector Certification

## Trigger
A new connector must be onboarded, or an existing connector requires re-certification after changes or SLA demotion.

## Prerequisites

Connectors default to `DISABLED` mode. No execution is possible until certification passes.

## Certification Process

### Step 1: Run Certification Gate

The `ConnectorCertificationGate` evaluates 6 mandatory checks:

| Check | Description | Failure Impact |
|-------|-------------|----------------|
| Redaction Compliance | No sensitive data leaks in telemetry or logs | Certification fails |
| Evidence Completeness | All required evidence items provided for transactions | Certification fails |
| Reason Code Support | Non-POSTED transactions include valid reason codes | Certification fails |
| Retry/Idempotency | Duplicate requests produce identical results | Certification fails |
| Telemetry Emission | Connector emits structured telemetry events | Certification fails |
| SLA Reporting | Connector reports accurate latency and availability metrics | Certification fails |

All 6 checks must pass. A single failure blocks certification.

### Step 2: Scorecard Evaluation

After passing certification, the `ConnectorScorecardEngine` computes a weighted score (0-100):

| Factor | Weight |
|--------|--------|
| Evidence Completeness | 25% |
| Latency | 15% |
| Error Rate | 20% |
| Retry Correctness | 10% |
| SLA Accuracy | 20% |
| Response Determinism | 10% |

**Execution requires:**
- Score >= 85 (global minimum)
- Score >= corridor-specific minimum (if configured)
- Rolling SLA >= 90 (sliding window)

### Step 3: Mode Transition

| Condition | Resulting Mode |
|-----------|---------------|
| Certification failed | DISABLED |
| Certification passed, score < 85 | MONITOR_ONLY |
| Certification passed, score >= 85, rolling SLA >= 90 | EXECUTION_ENABLED |

### Step 4: Orchestrator Registration

Once `EXECUTION_ENABLED`, the connector is registered with the orchestrator:
- Health check confirms orchestrator is reachable.
- Step tokens are issued for each execution operation.
- All results are reported back to the orchestrator.

## Re-Certification

Re-certification is required when:
- Connector code changes are deployed.
- Rolling SLA drops below threshold (auto-demotion).
- Manual demotion by operations team. *(mandatory: discretionary demotion is an
  ops judgement on evidence the SLA engine doesn't see (e.g. reported bank-side
  issues); role: operations team; resume automation: the SLA auto-demotion path
  already covers measured regressions — manual demotion exists for unmeasured
  causes.)*

## Rolling SLA Monitoring

The `RollingSlaEngine` continuously evaluates connector performance over a 240-minute sliding window:

| Score | Action |
|-------|--------|
| >= 90 | Maintain EXECUTION_ENABLED |
| < 90 | Auto-demote to MONITOR_ONLY |
| < 70 | Auto-demote to DISABLED |

## Escalation
Certification failures escalate to Tier 2. Repeated failures (3+ consecutive) escalate to Tier 3.

## Monitoring
- Dashboard: `/api/v1/dashboard/connectors/{connectorId}/governance` shows current mode and certification results.
- Dashboard: `/api/v1/dashboard/connectors/{connectorId}/scorecard` shows current score breakdown.
