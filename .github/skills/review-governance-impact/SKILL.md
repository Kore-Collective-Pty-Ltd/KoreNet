---
name: review-governance-impact
description: Review a change for governance, compliance, signing, approval, traceability, and operational risk impact.
disable-model-invocation: true
argument-hint: describe-change-or-select-files
---
# Review governance and control-plane impact

Review the change described in the user's argument (or the files they select).

Assess:
1. Governance impact
2. Approval path changes
3. Identity / signing implications
4. Compliance / evidence implications
5. Recovery and failure-path implications
6. Observability gaps
7. Security drift
8. Rollback and rollout risk

Return:
- summary verdict
- material risks
- required mitigations
- suggested acceptance criteria
- whether this should be proposal-gated before implementation
