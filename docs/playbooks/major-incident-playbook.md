# Major Incident Playbook

## KoreNet Operations — Sev-0/Sev-1 Response

### Overview

Response procedure for any incident with customer-facing or financial-integrity impact.
All actions are auditable; state-changing steps follow the confirmation-phrase + PNR-preflight gate.

### Activation Criteria

- Customer-facing service down or materially degraded
- Settlement or reconciliation integrity in question
- Any incident declared Sev-0 or Sev-1 by duty engineer or incident commander

### Roles

| Role | Responsibility |
|------|----------------|
| Incident Commander | Owns the incident, declares severity, approves state changes |
| Comms Lead | Internal + external status updates |
| Ops Responders | Execute diagnostic and remediation steps |
| Scribe | Timeline + evidence capture into the incident record |

### Procedure

1. `incident-create` canonical function (severity from triage; critical opens warroom request)
2. Assemble responders; assign roles; open warroom channel via `incident-warroom`
3. Establish facts: what changed, what is impacted, what is verified vs reported
4. Stabilize: contain blast radius before root-cause work
5. Diagnose, remediate, verify recovery with health functions (service-health, api-health)
6. Stand down only on confirmed recovery; write post-incident review entry via `audit-write`

### Escalation

- Sev-1 with financial impact: notify treasury-ops + settlement-reconciliation owners
  *(automation-gap: Sev-1 financial auto-notification — blocked on incident
  severity→owner routing in the escalation dispatcher; until then the incident
  commander triggers the notify. Escalates only the affected incident.)*
- Any money movement remediation: gated; never executed inside the incident bridge
- >60 min Sev-0: executive notification

### Evidence Requirements

Every timeline entry carries correlationId. Claimed vs verified facts are recorded
separately — a reported fix is not evidence of recovery.
