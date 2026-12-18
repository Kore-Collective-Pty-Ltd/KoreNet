# Sentinel Inbound Rollout Preparation

Status: **REVIEW_REQUIRED / NOT EXECUTABLE / NOT REGISTERED**.

The owner approved preparing an inbound-only rollout path on 2026-09-24. This
approval does not authorize live execution, an Argo maintenance operation, RBAC
changes, or a financial action. The unsafe full-ApplicationSet release candidate
`399038ffd696d3e4fa25d8dbe04ff193fdb33c5b` remains withheld for live-state drift.

## Implemented Scope

[The offline planner](../../Scripts/operations/sentinel_inbound_rollout_plan.py)
accepts one Deployment snapshot and expected UID/spec digest. It produces a
compare-and-swap JSON patch for only:

- Context: `akskoreneet` (declared target, not independently attested by this planner).
- Namespace: `korenet`.
- Deployment: `korenet-akskoreneet-sentinel-inbound-worker`.
- Container: `sentinel-inbound-worker`.
- Image repository: `korenetsacr.azurecr.io/sentinel-inbound-worker`, digest only.

The patch tests UID, resourceVersion and the complete observed spec before
replacing the target image. Replicas, sidecars, environment, credentials, service
accounts, probes, volumes and every other spec field remain unchanged. The
planner does not modify the input snapshot.

Rollback preparation requires the same Deployment UID and the exact candidate
spec. It rejects concurrent changes and restores only the previous image under
fresh UID/resourceVersion/spec tests. A prepared rollback is not proof that the
old image will become healthy.

The module has no command transport, network calls, signing, runbook registration,
executor dispatcher wiring or live entrypoint. Caller-supplied snapshots, hashes,
source identifiers and probes are not independent provenance or health evidence.
Treat the full-spec patch as potentially sensitive configuration; do not publish
its contents in general logs or alerts. Audit identifiers and hashes instead.

## Required Before Execution

*(Items 1–5 below are all `mandatory: pre-execution governed review/signature —
the runbook is REVIEW_REQUIRED/NOT EXECUTABLE; every review is evidence bound
into a signed approval; role: reviewing/signing operator; resume automation:
none — these are the gates, not workarounds.)*

1. Independently review a meaningful worker readiness signal. The observed live
   inbound worker has no readiness probe; the current planner therefore rejects
   that snapshot. It never adds a fabricated HTTP probe or disables a health gate.
2. Implement and review the bounded executor adapter and its audited failure paths.
   This offline planner alone is not that adapter.
3. Review the desired-state arrangement and separately approve any shared Argo
   maintenance. No Argo revision advancement, ignore-rule change, controller
   suspension or automatic restoration is implemented here.
4. Bind fresh executor-authenticated cluster identity, Deployment UID/full-spec
   hash, image/source provenance, maintenance evidence and rollback state to the
   signed request. The executor must reject active reconciliation and changed or
   stale evidence immediately before mutation.
5. Register/package the reviewed path through the approved process. Preserve the
   existing exact human confirmation, parameter-bound signed approval, PNR and
   kill-switch gates; this package does not verify or satisfy them.
6. Persist intent before mutation, verify server-side dry-run, apply the atomic
   patch once, and verify owned ReplicaSet/pod image digests and meaningful
   readiness. Ambiguous outcomes require reconciliation, not blind retries.
7. Restore the baseline only under the guarded rollback conditions, verify the
   result, and route every failure to EventBus and Teams. Keep shared Argo
   restoration separately approved and contingent on reviewed desired state.

## Offline Validation

[Focused tests](../../tests/test_sentinel_inbound_rollout_plan.py) cover exact
identity and image rejection, baseline mismatch, image-only preservation,
sidecars, dormant/paused/deleting targets, absent/malformed probes, guarded
rollback, plan tampering and concurrent live-spec changes. They use synthetic
snapshots and perform no cluster, database, queue or runbook operations.

```powershell
C:/Python313/python.exe -m pytest tests/test_sentinel_inbound_rollout_plan.py --noconftest -o addopts= -q -p no:cacheprovider
```

No production rollout, application-functionality certification or fleet readiness
claim follows from these offline tests.