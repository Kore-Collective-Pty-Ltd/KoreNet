# OmegaFinalProductionChangePackage — 2026-10-02

Approval package for the E15–E21 remediation + production data convergence
amendment (A1–A42). **No approval is claimed by this document.**

## Reason

Close the OmegaFinal E15–E21 operational gaps and integrate the mandatory
PostgreSQL→SQL authority-cutover amendment so Genesis is never finalised or
sealed against a datastore scheduled for replacement.

## Scope

- `services/payment-confirmation-fabric/` — new modules `messaging.py`,
  `lifecycle_ops.py`, `dataestate.py`; `authority.py` readiness vector gains
  `productionDataAuthorityReady`; new `/data/*`, `/ops/*`, `/banks/*/contract`,
  `/banks/*/onboarding-gaps`, `/safety`, `/authority`, `/payments/{id}/lineage`
  endpoints.
- `config/omegafinal/` — `bank-evidence-authority.v1.yaml`,
  `evidence-retention.v1.yaml`, `data-authority.v1.yaml`.
- `config/krpt/canonical-trigger-catalog.json` — DATA domain (9 triggers).
- `config/runbooks/rb-omegafinal-full-production-live-001.yaml` — v1.1.0,
  142 phases, amendment block (master order, genesisGate, goLiveGate,
  postgresDecommissionGate, absoluteDataMigrationRules).
- `Tools/runbook-executor/src/omegaFinalProductionLiveRunbookHandler.ts` +
  registration test — DATA_CONVERGENCE class, flag
  PRODUCTION_DATA_AUTHORITY_VERIFIED.

## Test evidence

- PCF: 123/123 pytest pass (incl. inbox dedupe/restart/DLQ, clock thresholds,
  attestation interval + config-derived probe, deployment correlation,
  retention dry-run + legal hold, dual-authority violation, cutover gates,
  decommission gate, A36 NO_GO, A38 observer exceptions, §13 gap-case dispatch).
- Runbook executor: 6/6 jest pass (digest-bound, 142 phases, fail-closed).

## Pre-Helm validation (§17) — executed against live cluster

| Step | Result |
|------|--------|
| `helm lint` umbrella | PASS (0 failed) |
| `helm template` (707 resources) | PASS — `ksscp-functions:77.7.7` + `ksscp-sidecar:77.7.7` render |
| `helm upgrade --dry-run=server` vs `korenet` | **FAIL — two blockers** |

### Blocker B1 — cert-manager CRD absent (confirmed)

`certificates.cert-manager.io` is not installed, but
`global.tls.certificates.twoLevel.certManagerEnabled: true` renders a
cert-manager `Certificate` for `*.module.korenet.cloud` et al. Either install
cert-manager (governed infra step) or confirm two-label hosts are covered
by the GoDaddy sync path and set the flag false — a TLS-design decision
belonging to the owner, not an agent.

### Blocker B2 — 5 unmanaged ConfigMap collisions

Objects exist labeled `app.kubernetes.io/instance: korenet-akskoreneet` —
orphans of a **deleted Helm release** — whose names collide with umbrella
resources. Helm refuses adoption per object; the dry-run dies at the first:
`genesis-reconcile-config`, `jpm-config`, `korechain-besu-genesis`,
`korevault-umbrella-configmap`, `tls-cert-sync-script`.

Remediation options (governed, cluster mutation — not performed):
1. **Adopt** each into the release: add `meta.helm.sh/release-name`,
   `meta.helm.sh/release-namespace` annotations + `managed-by: Helm` label.
   Preserves existing config data (e.g. `GENESIS_MODE: RECONCILE`,
   `NO_RECREDIT: "true"`, `PRESERVE_REFS: "true"`).
2. **Delete + recreate** under the release — loses current values; only safe
   after diffing each orphan's data against the chart's rendered content.
   `genesis-reconcile-config` carries financial-safety flags — do NOT delete
   without reviewing its data against the chart's version.

## Governance gate classification

| Item | State |
|------|-------|
| Helm rollout (KSSCP + PCF) | `APPROVAL_REQUIRED` — governed `helm upgrade`, health-gated path via runbook-executor |
| Executor redeploy/restart | `APPROVAL_REQUIRED` — live MCP executor does not yet expose RB-OMEGAFINAL-FULL-PRODUCTION-LIVE-001 (registration is in code only) |
| PG→SQL migration | `BLOCKED` — SQL target provisioning + governed migration runbook + verified backup required first |
| Bank contract data | `BANK_APPROVAL_REQUIRED` / bank onboarding input |
| Retention periods | `BLOCKED_EXTERNAL` — Compliance must set `retentionDays` per jurisdiction |

## Rollback procedure

Code is additive (new modules/endpoints/config); rollback = helm rollback of
the service image + revert of config files. No data or financial state is
touched by this change — rollback is safe for software only; per A42,
financial state is reconciled, never rolled back.

## Monitoring procedure

Post-deploy watch per §144: `/ops/clock-integrity`, `/ops/messaging`,
`/data/authority/gate`, `/data/postgres-dependencies`,
`/assurance/daily-report`, KRPT DATA domain alerts.

## Handoff status

The amended `RB-OMEGAFINAL-FULL-PRODUCTION-LIVE-001` is registered in code and
digest-bound. Execution requires: executor redeploy, PNR armed, operator
confirmation phrase, and an RS256-signed approval envelope — none of which an
agent may self-supply. The control-register run is verification-only and
delegates all state-changing phases to their own gated runbooks.
