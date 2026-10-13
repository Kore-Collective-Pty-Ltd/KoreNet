# GAS_OPERATIONAL_RUNBOOK

Generated: 2026-10-13T22:40:18.476035+00:00 — commit `2db75ab19d42b30b305cace1f03d7f7134770e1a`

## Service

`golden-age-system` — AKS deployment, 2 replicas, ClusterIP, mTLS ingress
`gas.korenet.cloud`. Health `/healthz`, readiness `/readyz` (503 while
persistence is unreachable — durable=false is reported honestly).

## Normal operations

- **Ingest receipts**: `POST /api/v1/gas/receipts` with a LICK-signed
  receipt. 422 + reason codes on rejection; replay returns `duplicate`.
- **Evaluate a chain**: `POST /api/v1/gas/evaluate` with scope ids.
- **Advance genesis**: `POST /api/v1/gas/genesis/drive` — advances until
  the first unmet evidence gate; inspect `steps[].unmet`.
- **Certification posture**: `GET /api/v1/gas/certification` — check
  `signature.status` and `gates[]`.
- **Drift**: `GET /api/v1/gas/drift` — drift is reported for authorized
  reconciliation, never auto-applied.

## Failure handling

- Outbox backlog grows → check `pendingOutbox` on `/readyz`; verify the
  workload identity holds Service Bus Data-Sender; events are retained in
  `gas.outbox` and redelivered at-least-once.
- Receipt rejections spike → read `gas.audit_event` for
  `gas.receipt.rejected` payloads; rejections carry machine-readable
  reason codes.
- Genesis stuck → `GET /api/v1/gas/genesis` shows the current state and
  its recorded transitions; each BLOCKED attempt lists unmet criteria.

## Never do

- Never force `evidenceCoverage`/`status` fields or inject receipts
  without valid signatures.
- Never mark GENESIS_ACTIVATED manually — the state machine only reaches
  it through verified evidence.
- Never hand-edit `gas.*` tables; use the service API.
