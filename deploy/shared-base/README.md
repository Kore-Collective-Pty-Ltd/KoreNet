# korenet-shared-base — maintained fleet base image

Owner: platform engineering (Bob The Builder / Sovereign Cloud escalation).
Provenance: imported 2026-12-26 from `korenetsacr.azurecr.io/korenet-api:20261224-main-lickfix1`
(the validated central-API lineage containing the per-agent LICK validator repair).

## Purpose

`korenet-api` is the central API service image. For years it was also used as a
convenient general-purpose base for unrelated workloads (dashboards, workers,
connectors) via command overrides. Per docs/programs/image-hygiene-program-2026-12-24.md
Phase 3, workloads that cannot yet move to a purpose-built image migrate here
instead: an explicitly named, lifecycle-managed shared base.

## Tags

| Tag | Meaning |
|---|---|
| `1` | current generation (rolling major tag) |
| `2026.12.24` | immutable dated snapshot == lickfix1 content |
| `@sha256:e0c1d60a…` | the index digest — canonical production pin |

## Lifecycle contract

- Rebuild/refresh cadence: on every validated central-API production build,
  the same content is imported as the next dated snapshot; `:1` is re-pointed
  after the validation gates in the image-hygiene program pass.
- CVE cadence: base is rebuilt when the upstream korenet-api lineage rebuilds;
  consumers pick it up on their normal rollout cadence.
- Downstream contract: consumers MUST override the entrypoint/command for their
  own workload; the API surface is not part of the shared-base contract.
- Migration rule: prefer a purpose-built image where one exists; this base is
  the explicit interim, not the destination.

## Migration evidence

Phase 3 migration waves recorded in docs/evidence/image-hygiene-phase3-shared-base-2026-12-26.json.
