# 22 — ORACLE AND BRIDGE GAPS

Price integrity, consensus, cross-chain movement and finality

**Generated:** 2026-12-03T08:41:54Z  
**Method:** brownfield assessment. Every statement below is traceable to a repository path or a measured value recorded in `Scripts/omega_gap_matrix/`.  
**Runtime verification:** not performed by this assessment. `deployable` means a deployment artifact exists, never that a service is running correctly.

---

## Oracle

What is genuinely implemented is better than average for this estate. The KoreOracle MCP surface
applies **MAD-robust outlier rejection** and a configurable **staleness cap** — a feed older than
the threshold raises rather than returning a stale value. Every outbound call is LICK-HMAC signed
and PNR-preflight gated; the server refuses to serve when the kill switch is armed.
`verifyDataIntegrity` and `getDataProvenance` expose the source-to-anchor-to-ledger proof chain.

What is missing is **independent consensus**. Outlier rejection across sources within one
provider is not the same as agreement between independent providers. A single compromised or
mis-configured upstream would pass MAD filtering if it were the majority of the sample.

One defect worth recording as a pattern: `getHealth` originally called `JSON.parse` on an
upstream that returns the plain string `Healthy`, and threw. The tolerant-parse fix — read as
text, attempt JSON, fall back to `{ status: text }` — was subsequently propagated to eight more
MCP servers. That is the right response to a defect: fix the class, not the instance.

## Bridges

| Requirement | State |
|---|---|
| Cross-chain movement | PRESENT — `KoreBridge.Module`, `UniversalBridges.Module`, `BridgeDeployment.Module` |
| Bridge finality | **NOT ATTESTED** — no per-chain finality-depth declaration was located |
| Atomic swap | PRESENT — `AtomicSwap.Module`, with swap status exposed over MCP |
| Double-spend prevention across the bridge | **NOT EVIDENCED** |
| Independent confirmation source | **ABSENT** |

A bridge that reports finality from a single source is a single point of financial truth. Because
finality semantics differ per chain, a uniform confirmation rule would be wrong somewhere — the
depth must be declared and enforced per chain.

## The rule to hold

A stored transaction hash is not evidence that a transaction exists. This is not hypothetical
here: `services/verification-portal/app.py` mints `0x{uuid4().hex}` as a transaction hash
alongside a fabricated escrow contract address and a fabricated risk analysis (G-P0-016). Any
chain assertion must be re-derived from the chain, never read back from KoreNet's own record.

## Gap summary

| Gap | Severity | State | Wave | Mode | Closable by |
|---|---|---|---|---|---|
| G-P2-009 — Oracle price integrity and bridge finality are asserted, not independently proven | **P2** | PARTIAL | 3 | EXTEND | ENGINEERING |
| G-P3-002 — Stranded capacity-bound workloads and stale image tags recur | **P3** | CLOSED | 6 | REPAIR | OPERATOR |

## Detail

### G-P2-009 — Oracle price integrity and bridge finality are asserted, not independently proven

| | |
|---|---|
| Severity | **P2** |
| State | PARTIAL |
| Families | F07 KOREORACLE, F50 ORACLES, F51 CROSS-CHAIN BRIDGES |
| Brownfield mode | EXTEND |
| Wave | 3 |
| Blocked by | nothing |
| Tier cap while open | TIER 8 OMEGA ULTRA |
| Complexity | HIGH |
| Closable by | ENGINEERING |

**Claim.** The KoreOracle MCP surface applies MAD-robust outlier rejection and a staleness cap, and exposes verifyDataIntegrity and getDataProvenance. No independent multi-source consensus proof or bridge-finality attestation was located for cross-chain movement.

**Evidence.**

- AGENTS.md — KoreOracle MCP tool contract
- KoreOracle.Module, KoreBridge.Module, UniversalBridges.Module (present as components)

**Impact.** A bridge that reports finality without an independent confirmation source is a single point of financial truth.

**Remediation risk.** Cross-chain finality assumptions differ per chain; a uniform rule would be wrong somewhere.

**Done when.**

- Per-chain finality depth declared and enforced
- Price accepted only on multi-source agreement within tolerance

### G-P3-002 — Stranded capacity-bound workloads and stale image tags recur

| | |
|---|---|
| Severity | **P3** |
| State | CLOSED |
| Families | F77 SRE, F03 KORECHAIN |
| Brownfield mode | REPAIR |
| Wave | 6 |
| Blocked by | nothing |
| Tier cap while open | TIER 13 OMEGA ULTRA PRIME INFINITY+++ |
| Complexity | LOW |
| Closable by | OPERATOR |

**Claim.** universal-validator-0 has been Pending for roughly 257 days on capacity grounds. bitcoin-supersonic cannot be scheduled because its dedicated tainted node is smaller than its requests. Neither is an outage: the working bitcoin-node serves the payment path. RESOLVED 2025-12-03: claim was stale — both workloads rescheduled ~2-3 days ago and are Running.

**Evidence.**

- Recorded finding: go-live-infra-blockers, 'Persistent capacity-bound (Pending) workloads'
- 2025-12-03 live census (akskoreneet, 7,321 pods): 0 Pending. universal-validator-0 Running 2d18h on aks-newpool; bitcoin-supersonic-0 Running 2d19h on dedicated bitcoin-core pool (node now fits requests). All payment-path bitcoin nodes Running.
- Residual drift (follow-up, not this gap): Infrastructure/k8s/bitcoin-supersonic.yaml and Infrastructure/blockchain/universal-validator-*.yaml still declare the old broken sizing (replicas 3, smaller requests) — live-vs-IaC drift needs an OPERATOR decision on intended replica count.
- Minor recurring red (out of scope): 24 Error pods — failed CronJob instances in default + korenet-copilot; default/koreacademy 7/8 readiness flapping.

**Impact.** Permanent red signals train operators to ignore red.

**Remediation risk.** Node-pool sizing is a cost decision.

**Done when.**

- Zero permanently Pending workloads, or an explicit recorded acceptance for each
