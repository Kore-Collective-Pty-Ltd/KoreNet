# 21 — BLOCK07 GAPS

Genesis anchoring, immutability and evidence chain

**Generated:** 2026-12-12T19:37:33Z  
**Method:** brownfield assessment. Every statement below is traceable to a repository path or a measured value recorded in `Scripts/omega_gap_matrix/`.  
**Runtime verification:** not performed by this assessment. `deployable` means a deployment artifact exists, never that a service is running correctly.

---

## Capability assessment

| Required | State | Evidence |
|---|---|---|
| Immutable records | PRESENT | GENESIS-07 rooted hash-chained ledger with `validate()` tamper detection |
| Hash chaining | PRESENT | Parent linkage enforced; field-level KoreID |
| Merkle proofs | PRESENT | Verification exposed over MCP |
| Conversion records | PARTIAL | Recorded; not reconciled to an external source |
| Burn / retirement records | UNOWNED | 303 source mentions, no owning component |
| Debt records | PARTIAL | Bond modules present |
| Settlement records | **UNPOPULATED** | `genesis_core.genesis_runs` = 0 rows |
| Legal evidence | PARTIAL | Present but partly self-generated (G-P0-018) |
| Authorization evidence | PRESENT | Quorum bundle, RS256 envelopes, witness logs — though 17 of 25 are untracked in git (G-P0-022) |
| Oracle evidence | PARTIAL | Provenance chain exposed; independent consensus absent |
| External evidence | **ABSENT** | The core gap (G-P0-007) |
| Cross-chain references | PARTIAL | Anchoring identifiers exposed |

## Two defects found, both now closed — verified, not assumed

**Anchor acknowledgement.** `KoreChainHttpClient` read `anchorHash` and `txId` with `?? ""`, so a
2xx response missing those fields produced an `AnchorResult` with empty identifiers. Six
state-changing operations returned `Success = true` — including a seal hash and a finality
proof — and broadcast an empty `txHash` to ULL with nothing actually anchored.
`IsAnchorAcknowledged` now requires **both** identifiers before any broadcast, success audit or
success return, with a regression test.

**Fabricated ledger evidence in the merge chain.** S13, S14 and S15 wrote literals
(`integrityValid=true`, `debitCreditParity=true`, `namingNormalized=true`,
`hierarchiesMerged=true`, `balancesReconciled=true`, `crossNodeParityConfirmed=true`) and S15
persisted a random GUID as a ledger integrity checksum. V02 and V03 then "verified" by reading
exactly those rows — a closed self-certifying loop that always ended `GENESIS_VERIFIED`.

**This assessment re-verified the fix rather than trusting the record.** The executors now inject
`IGenesisLedgerEvidence` and emit honest markers such as
`debitCreditParity = "not_applicable_one_directional_mirror"` and
`crossNodeParityConfirmed = "not_verified_no_peer_node"`. Sections fail closed when evidence is
unreachable.

## What remains

The chain is materially repaired but **unexercised**: `genesis_core.genesis_runs` holds zero
rows. By contrast `readiness_core.readiness_runs` holds 230,996 — pre-genesis readiness runs
constantly. The blocking cause was that the service was a stub image with no genesis routes; the
workload has since been rebuilt and serves 48 real routes, so a run is now possible. Until one
executes, the repaired chain is untested in production.

## Gap summary

| Gap | Severity | State | Wave | Mode | Closable by |
|---|---|---|---|---|---|
| G-P1-008 — Genesis chain cannot run end to end and has produced zero runs | **P1** | PARTIAL | 3 | EXTEND | ENGINEERING |

## Detail

### G-P1-008 — Genesis chain cannot run end to end and has produced zero runs

| | |
|---|---|
| Severity | **P1** |
| State | PARTIAL |
| Families | F52 BLOCK07, F01 KORE NATION CORE, F55 LEDGER SYNCHRONIZATION |
| Brownfield mode | EXTEND |
| Wave | 3 |
| Blocked by | G-P0-007 |
| Tier cap while open | TIER 5 SOVEREIGN |
| Complexity | HIGH |
| Closable by | ENGINEERING |

**Claim.** genesis_core.genesis_runs holds 0 rows because the service was a stub image with no genesis routes. The ledgertruth workload has since been rebuilt and serves 48 real routes. The fabricated literals in S13/S14/S15 have been remediated: IGenesisLedgerEvidence is injected and the executors now emit honest markers such as not_applicable_one_directional_mirror and not_verified_no_peer_node (verified 2026-09-05).

**Evidence.**

- src/modules/KoreNet.GenesisFinalization/.../Executors/S13,S14,S15 (verified 2026-09-05)
- GenesisBlock07.Module/Services/GenesisBlock07Service.cs — anchor acknowledgement now required
- readiness_core.readiness_runs = 230,996 by contrast
- 2026-12-03: zero-runs root cause isolated — code path is sound; nothing invokes POST /api/genesis/finalization/execute (manual-only trigger on the ledger-truth host) and no DbMigratorHostedService<GenesisDbContext> is registered (schema must be pre-applied). Shadow proof added: KoreNet.GenesisFinalization.Tests runs the real orchestrator + all 18 executors + report generator in-memory — 4/4 pass, including fail-closed S13->S14-S18 Skipped semantics. First-live-run runbook: docs/runbooks/genesis-finalization-first-run.md

**Impact.** The finalisation chain is materially repaired but unexercised. 70 of 71 orchestrators still count GodMode bypasses as completed phases.

**Remediation risk.** The GodMode bypass counting is not mechanically uniform across the 70 files; do not bulk-transform.

**Done when.**

- A full genesis run persists section results and fails closed where evidence is unreachable
- Bypassed phases counted separately from completed phases in all 71 orchestrators
