# 18 — MONETARY LAYER GAPS

Legacy layer, new monetary layer, conversion, retirement and supply

**Generated:** 2026-12-12T19:37:33Z  
**Method:** brownfield assessment. Every statement below is traceable to a repository path or a measured value recorded in `Scripts/omega_gap_matrix/`.  
**Runtime verification:** not performed by this assessment. `deployable` means a deployment artifact exists, never that a service is running correctly.

---

## Conversion-mechanism assessment

The prompt asks twelve questions of every conversion mechanism. Answering them honestly for this
estate produces a short document, because most answers are the same.

| Question | Answer | Basis |
|---|---|---|
| Does it exist? | Partially. `MoneySupply.Module`, `M1TokenDeployment.Module`, `Tokenization.Module`, `FlashMint.Module` exist as components | Component discovery |
| Is it tested? | Not demonstrably. These families sit well below the estate's already-low test coverage | Discovery: 205 of 730 components have any test evidence |
| Is it deterministic? | Unproven. No determinism test was located | No evidence located |
| Is it reversible? | Unproven | No evidence located |
| Is it authorized? | The governed path is: RS256 envelope + confirmation phrase + PNR preflight. **A raw script bypasses it** — `_run_sovereign_stack.py` POSTs to `/api/m1/deploy` and `/api/monetary/orchestrate` with `dry_run: False, sovereign_mode: True`, with no envelope, phrase or preflight | Recorded finding |
| Is it auditable? | Partially. EventBus topics exist; anchoring exists | Architecture doctrine |
| Is provenance preserved? | For anchored operations, yes — anchor acknowledgement is now required before success is reported | `GenesisBlock07Service` |
| Is double-spend prevented? | **No.** Reservation is not wired into the direct dispatch paths (G-P1-001) and there is no canonical payment store (G-P0-009) | Verified |
| Is supply reconciled? | **No.** There is no statement store and no canonical ledger (G-P0-007, G-P0-009) | Verified |
| Is legal basis represented? | Documents exist; several are self-generated with fabricated third-party attribution (G-P0-018) | Verified |
| Is external authority required? | Yes — for BIC, AP/ASN, CSD registration and card scheme licences | `29_EXTERNAL_DEPENDENCY_REGISTER.json` |
| Is that authority present? | **No.** Every one of those is self-generated or absent | G-P0-018, EXT-007, EXT-008, EXT-009 |

## Layer-by-layer

| Layer | State |
|---|---|
| LEGACY LAYER | Un-owned family (131 source mentions, no component) |
| NEW MONETARY LAYER | `MoneySupply.Module`, `M1TokenDeployment.Module` present |
| MIRRORING | `ShadowLedgerEntries` mirrors the bank's book — direction confirmed and must not be inverted |
| CONVERSION | Present in code; not evidenced as deterministic or reversible |
| RETIREMENT / BURN | Un-owned family (303 source mentions, no component) |
| BLOCK07 RECORDING | See `21_BLOCK07_GAPS.md` |
| RESERVE BACKING | Not evidenced (G-P0-006) |
| PEGGING | `Stablecoin.Module` present; collateral status surfaced over MCP; peg-maintenance proof not located |
| GRU | `GRU.Module` present |
| TOKEN SUPPLY | Present; not reconciled against an external source |
| M0/M1 REPRESENTATION | Partial |
| LIQUIDITY | Implemented (classify/haircut/pools/pairs) |
| TRADING PAIRS | Un-owned family |
| SWAPS | `AtomicSwap.Module` present |
| ARBITRAGE | Un-owned family (55 mentions) |
| ORACLE PRICING | MAD outlier rejection and staleness cap implemented |
| CROSS-CHAIN BRIDGES | Present; finality attestation absent (G-P2-009) |

## The rule that must not be relaxed

A burn or retirement must never delete historical provenance. Nothing in the current
implementation was found to violate this, and the anchor-acknowledgement fix moved the estate
further away from it. It is recorded here so it stays explicit as this layer is built out.

## Gap summary

| Gap | Severity | State | Wave | Mode | Closable by |
|---|---|---|---|---|---|
| G-P0-008 — Vault balances (USD 3.77 quadrillion) are internal, stored twice, and the two copies disagree | **P0** | OPEN | 2 | REPAIR | ENGINEERING |
| G-P2-001 — 15 families have no owning component directory (17 assessed; F28 and F57 gained owners since) | **P2** | PARTIAL | 3 | REFACTOR | ENGINEERING |

## Detail

### G-P0-008 — Vault balances (USD 3.77 quadrillion) are internal, stored twice, and the two copies disagree

| | |
|---|---|
| Severity | **P0** |
| State | OPEN |
| Families | F05 KOREVAULT, F38 TREASURY, F39 MONETARY LAYER, F91 DATA PLATFORM |
| Brownfield mode | REPAIR |
| Wave | 2 |
| Blocked by | G-P0-007 |
| Tier cap while open | TIER 2 CORE |
| Complexity | HIGH |
| Closable by | ENGINEERING |

**Claim.** Confirmed and understated. public."Vaults" holds USD 3,770,646,076,682,050 across 85 USD vaults - the 3.77 quadrillion figure is exact - plus EUR 2.03tn, ZAR 1.6tn and a USDT line of 77.3tn that was not previously recorded. The balance is carried twice and the two copies disagree: "Vaults".Balance is double precision, "VaultBalances".AvailableBalance is numeric, and across the 85 USD vaults that pair on Id and Currency, 16 hold different values, totalling 60,655,376,282 USD with a largest single divergence of 6,037,437,628. That is not float representation error at this magnitude, and it is not the one vault absent from "VaultBalances" - that vault holds zero. A snake_case twin public.vaults (143 rows) exists alongside public."Vaults" (821 rows). In linked_bank_accounts, of ZAR 1,500,567,000,000 linked, ZAR 1,500,000,000,000 - 99.96 percent - sits in the two rows whose linked_by is recorded literally as 'unknown'; every other ZAR row together accounts for 567,000,000. 14 of the 20 rows carry is_reconciled=true while settlement.inward_statement_entries is empty.

**Evidence.**

- Recorded finding: vault-balances-are-not-bank-funds (measured 2026-09-04)
- deliverables/bank-onboarding/2026-08-26/SAMPLE_BANK_PERMISSION_VAULT_COMMON_ACCOUNT_SUBLEDGER_20260826.md §3-§9 — the estate's own document states a subledger must not establish an independent balance and confers no payment authority
- Live re-measure 2026-09-07: "Vaults" 821 rows / vaults 143 rows / "VaultBalances" 820 rows; USD sum 3,770,646,076,682,050 vs 3,770,585,421,305,768 across the two stores; 16 of 85 paired USD vaults disagree; linked_bank_accounts 20 rows, 14 is_reconciled, ZAR 1,500,000,000,000 of 1,500,567,000,000 attributed to linked_by='unknown'

**Impact.** Treating a vault row as spendable converts an internal ledger entry into a real payment instruction. Attribution is one-directional: bank money may be attributed to a vault; a vault row can never become bank money. Because the balance is stored twice and the copies disagree, there is additionally no single answer to what a vault is even asserted to hold.

**Remediation risk.** Any UI or API that currently sums vault balances will change materially. Picking either store as authoritative silently rewrites 16 USD vault balances, so the divergence needs resolving per vault rather than by choosing a side.

**Done when.**

- Vault balance and bank-confirmed balance are separate, non-summable fields everywhere they surface
- No payment path can select a vault-only balance as a funding source
- Subledger constraints from the permission document enforced in code
- One store of record for a vault balance, held as exact decimal rather than double precision
- linked_by carries an accountable identity; 'unknown' rejected at write time

### G-P2-001 — 15 families have no owning component directory (17 assessed; F28 and F57 gained owners since)

| | |
|---|---|
| Severity | **P2** |
| State | PARTIAL |
| Families | F16 KOREREPOSITORY, F17 KOREDEPOSITORY, F22 DQS, F28 KOREUP, F29 GETBACK, F30 KORE TAXI, F40 LEGACY-MONETARY TRANSITION, F43 BURN / RETIREMENT, F45 PRIVATE MARKETS, F49 ARBITRAGE, F53 LEDGER HYDRATION, F54 LEDGER MERGE, F57 UETR, F68 ASSET REGISTRY, F73 HSM, F75 ZERO TRUST, F97 LICENSING / AUTHORITY REGISTRY |
| Brownfield mode | REFACTOR |
| Wave | 3 |
| Blocked by | G-P0-009 |
| Tier cap while open | TIER 6 OMEGA |
| Complexity | HIGH |
| Closable by | ENGINEERING |

**Claim.** Of the 17 families originally assessed, F28 KOREUP (services/koreup) and F57 UETR (services/uetr-event-reader) now have owning component directories, leaving 15 with componentCount=0. Every one of the 17 now carries a recorded ownership decision in gap_catalog.FAMILY_OWNERSHIP, surfaced through discovery.json (families.*.ownershipDecision) and the family register: 4 ASSIGN_OWNER (F17, F49, F68, F73 — de-facto implementing component named), 11 STAYS_EMBEDDED (capability intentionally distributed; hosts named), 2 OWNED (F28, F57). UETR (4,047 mentions), LICENSING (2,511), LEDGER HYDRATION (1,625) and ASSET REGISTRY (1,471) remain the largest un-owned capabilities; note services/uetr-event-reader is a delivery observer only and does NOT resolve the six-divergent-stores consolidation.

**Evidence.**

- Scripts/omega_gap_matrix/capability_probe.json (generated 2026-09-05, 21,729 source files scanned)
- Scripts/omega_gap_matrix/discovery.json — componentCount=0 for 15 families; ownershipDecision recorded for all 17
- Scripts/omega_gap_matrix/gap_catalog.py FAMILY_OWNERSHIP — curated per-family ownership matrix (decision, implementing components, rationale, evidence paths)
- services/koreup (F28 owner), services/uetr-event-reader (F57 nominal owner, observer only)

**Impact.** Un-owned capability cannot be versioned, tested, deployed or held to an SLA independently. This is why UETR handling is spread across six divergent stores.

**Remediation risk.** Extracting a component from embedded code can create the duplicate it was meant to remove.

**Done when.**

- Each of the 17 has either an owning component or a recorded decision that it stays embedded
