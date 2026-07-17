# VectorMesh Unified-Memory Control-Plane — Sign-off

**Date:** 2026-07-14 · **Branch:** `feat/benjii-cp-sovereignty-compliance-20260714`
**Scope:** benjii-controlplane VectorMesh unified-memory wiring + memory HTTP endpoints.

## Verdict: **READY (control-plane surface)**

The memory control plane is wired, signed-write-gated, fail-closed, and tested. Runtime
end-to-end against the live VectorMesh (`benjii-prime /api/v1/mesh`) is the only remaining
operational gate (requires the running AKS cluster).

## What was verified

| Check | Result |
|---|---|
| `MemoryPort` port + `LayeredMemoryStore` + `VectorMeshMemoryClient` present & typed | ✅ (`tsc --noEmit` clean) |
| Composition wires memory (live client when configured, else fail-closed no-op) | ✅ `src/composition/controlPlane.ts` |
| Host default `MEMORY_BASE_URL = http://benjii-prime.default.svc.cluster.local` (active by default; overridable) | ✅ `src/host/main.ts` |
| Recall via wired port → `200` with records | ✅ test |
| Remember **without a signature** → `403 MEMORY_WRITE_UNSIGNED` (signed-write gate) | ✅ test |
| Fail-closed no-op recall when unwired → empty `[]` (never fabricates records) | ✅ test |
| Invalid layer → `400` | ✅ test |
| Full TS suite (typecheck + eslint + 182 tests) | ✅ green |

## Doctrine mapping

- **read-only retrieval / no uncontrolled cross-agent mutation** — writes require a signed seal
  (`MEMORY_WRITE_UNSIGNED` on absence); recall is read-only.
- **fail-closed** — absent/unreachable memory → no-op port: `retrieve => []`, `writeSigned => { ok: false }`.
  Recall never fabricates recalled records; writes never silently report success.
- **tenant-aware / layer-scoped** — `LayeredMemoryStore` fronts the port with layer scoping
  (operational / semantic / episodic / evidence).

## Remaining operational gate (not code)

1. Confirm `benjii-prime /api/v1/mesh` responds in-cluster (recall/remember round-trip on live pods).
2. Confirm tenant scoping is enforced by the live mesh for cross-tenant isolation.

## Cross-stack parity follow-up (coordinated)

`ErrorEvent.CausationId` (.NET) and `OperationEnvelope.causation_id` (Python `sovereign_crypto_core`)
now carry the causal parent. The `services/benjii-prime/app.py` event envelope should gain the same
optional `causationId` field for full fleet parity — deferred here because that file is under active
concurrent edit; hand to its owner as a one-line additive change on the emit path (no ingest-schema
break, `causationId` is optional).
