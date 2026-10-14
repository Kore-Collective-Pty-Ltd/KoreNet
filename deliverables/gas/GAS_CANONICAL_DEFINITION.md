# GAS_CANONICAL_SYSTEM_DEFINITION

| field | value |
|---|---|
| System | G.A.S. — Golden Age System |
| Canonical source | `docs/architecture/golden-age-kore-sphere-transaction-blueprint.md` |
| Verification substrate | `korenet_infrastructure/sovereign/transaction_blueprint.py` |
| Service implementation | `services/golden-age-system/` |
| Generated | 2026-10-14T08:13:41.326704+00:00 |
| Commit | `0f132cc648de7fdaba7655a608b2eb9ebe2cbd27` (`fix/fastapi-redis`) |

## Definition

G.A.S. (Golden Age System) is the KoreNet evidence-verification and
genesis-lifecycle service. It ingests LICK-signed sovereign transaction
receipts across the 7-stage blueprint (`admit, approve, screen, settle,
post, visible, attest`), evaluates chain completeness and integrity using
the canonical transaction-blueprint verifier, drives the 13-state GENESIS
lifecycle against verified evidence (including the Genesis Block 07
KoreChain probe), evaluates sovereign certification gates 01–10, and emits
certification manifests.

## Invariants

- `executionAuthorized` is **always false** — verification never authorizes
  financial execution.
- Unsigned or tampered receipts are rejected before persistence.
- Every blocked transition retains its unmet criteria; blocked states are
  first-class evidence, not errors to hide.
- Relational persistence is Microsoft SQL Server / Azure SQL exclusively
  (`gas.*` schema). The service runs volatile mode only as an honestly
  reported degraded state — readiness never claims durability it lacks.
- Certification manifests are signed only when an authorized LICK signing
  key is provisioned AND all gates pass; otherwise they are unsigned
  candidates marked `PENDING_AUTHORIZED_SIGNATURE`.

## Discovered substrate (WAVE 001)

- `docs/architecture/golden-age-kore-sphere-transaction-blueprint.md` —
  canonical architecture.
- `korenet_infrastructure/sovereign/transaction_blueprint.py` — canonical
  verifier engine (vendored byte-identical into the service with a drift
  guard test).
- `korenet_infrastructure/sovereign/_evidence.py` — shared LICK/evidence
  primitives.
- `docs/Genesis_Block_07_LIFE_Sovereign_Monetary_Layer_Top100.md` —
  Block 07 anchor documentation.
- `korenet_infrastructure/genesis/block07_sovereign_genesis_orchestrator.py` —
  existing genesis orchestration prior art.

## Non-goals

G.A.S. is not a payment executor, not a ledger, and not a bank connector.
It produces evidence about the estate — it never moves value.
