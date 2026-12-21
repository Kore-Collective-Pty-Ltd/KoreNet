# KoreNet Shadowed Ingress Implementation Plan — 2026-06-02

Snapshot basis: `live akskoreneet`
Scope: shadowed ingress remediation campaign
Mode: read-only implementation plan (no state-changing actions executed in this session)

## Objective

Remove ingress host ambiguity for the 99 shadowed hosts by selecting one canonical ingress per host, validating the live backend, and retiring duplicate ingress claims in a controlled, reversible sequence.

## Scope summary

Default execution profile: **Parallel-20**.

- This plan assumes parallel-20 artifacts as the primary operating path.
- Parallel-30 artifacts are optional and require explicit run approval before use.
- Stub-backed services are not eligible for ingress cutover until replacement/recovery is completed.

- Shadowed hosts: **99**
- Scheduled for execution: **94**
- Blocked pending prerequisite recovery: **5**
- Missing/dark overlay hits: **9**
- Wave 1 immediately ready after safety filtering: **19**
  - P0: **12**
  - P1: **7**

## Source artifacts

Use these as the source of truth during execution:

- `reports/korenet-shadowed-ingress-master-control-2026-06-02.csv`
- `reports/korenet-shadowed-ingress-wave1-ready-2026-06-02.csv`
- `reports/korenet-shadowed-ingress-parallel20-plan-2026-06-02.csv`
- `reports/korenet-shadowed-ingress-parallel20-rollback-2026-06-02.csv`
- `reports/korenet-missing-dark-services-2026-06-02.csv`
- `reports/korenet-ingress-handover-2026-06-02.md`

## Stub guardrail (must-pass)

Before any wave execution, confirm candidate hosts are not currently backed by known stub-image workloads. If a host maps to a stub-backed service, move it to replacement/recovery first and re-admit only after health checks pass.

## Implementation strategy

### Stage 0 — Preflight controls

Before any ingress changes:

1. Confirm change window and operator ownership.
2. Freeze competing ingress edits for targeted hosts.
3. Confirm monitoring is active for:
   - 5xx rate
   - TLS failures
   - backend health/readiness
   - ingress controller reload errors
4. Ensure rollback sheet is open and assigned.

### Stage 1 — Winner selection validation

For each host scheduled in a wave, determine the canonical ingress by validating:

1. backend endpoints are present and ready
2. target workload desired replicas equal ready replicas
3. health/readiness endpoint passes
4. TLS secret exists and matches host
5. service owner confirms intended canonical ingress

Populate these columns before any cutover action:

- `winner_ingress`
- `recommended_drop`

If validation fails, mark the host deferred and do not execute the change.

### Stage 2 — Execute Wave 1

Initial execution set:

- File: `reports/korenet-shadowed-ingress-wave1-ready-2026-06-02.csv`
- Host count: **19**

Execution order:

1. Run all P0 entries first in slot order.
2. Then run P1 entries in slot order.
3. After each host change, validate:
   - route resolves to intended backend
   - TLS handshake succeeds
   - no abnormal 5xx increase

If one host fails validation, stop that host, revert using rollback mapping, and continue only if failure is isolated.

### Stage 3 — Execute remaining scheduled waves

After Wave 1 is stable:

- Continue using `reports/korenet-shadowed-ingress-parallel20-plan-2026-06-02.csv`
- Respect wave boundaries and slot ownership
- Do not merge waves unless the previous wave is signed off stable

Wave structure:

- Wave 1: 20 slots (19 ready after dark-filter safety cut)
- Wave 2: 20
- Wave 3: 20
- Wave 4: 20
- Wave 5: 14

### Stage 4 — Handle blocked hosts

Blocked hosts remain out of scope until prerequisites are resolved.

Blocked criteria include:

- missing backend/service
- zero-ready backend requiring recovery
- unresolved canonical service ownership

Use the master control sheet to track when blocked hosts become schedulable.

## Rollback plan

Rollback source:

- `reports/korenet-shadowed-ingress-parallel20-rollback-2026-06-02.csv`

Rollback rules:

1. Roll back in reverse wave order.
2. Keep the same slot number to preserve operator ownership.
3. Trigger rollback if any of the following occur:
   - health regression
   - 5xx spike
   - TLS error
   - route mismatch to unintended backend

## Success criteria

A host is considered complete when all are true:

1. only one intended ingress remains authoritative for the host
2. route resolves consistently to the correct backend
3. backend health is stable after change
4. TLS is valid and unchanged from expected user experience
5. no elevated ingress/controller errors are observed

Campaign completion requires:

- all **94 scheduled hosts** either completed or explicitly deferred with reason
- all **5 blocked hosts** tracked with prerequisite owner and next checkpoint
- updated master control sheet with final status per host

## Risks and mitigations

### Risk: wrong ingress kept

Mitigation: require owner confirmation and ready-endpoint verification before any delete/update.

### Risk: hidden dark dependency

Mitigation: exclude `missing_dark=yes` from immediate-ready set; treat overlay as escalation trigger.

### Risk: broad regression from parallel changes

Mitigation: keep concurrency at planned wave/slot boundaries and use rollback companion immediately on regression.

### Risk: stale source counts

Mitigation: preserve documented mismatch and reconcile during live validation rather than silently normalizing.

## Recommended next action

Start execution prep with:

- `reports/korenet-shadowed-ingress-wave1-ready-2026-06-02.csv`

Then, after winner/drop fields are filled and verified, proceed with Wave 1 under guarded change controls.
