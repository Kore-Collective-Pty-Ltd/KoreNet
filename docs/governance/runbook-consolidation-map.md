# Runbook Consolidation Map — Unified Operational Control (Track 1: find_it)

> **Owner reference:** Bryan Maiden
> **Prepared by:** Copilot (`track_it` — no operational authority)
> **Date:** 2026-07-23
> **Status:** EVIDENCE / RECOMMENDATION ONLY. No runbook created, modified, retired,
> or executed by this document. All gated financial paths remain FROZEN
> (`KORENET_CHANGE_FREEZE=true` confirmed live in `mcp-runbook-executor`).

## Purpose

Addresses the stated `core_problem`: *too many runbooks · configuration drift ·
duplicate control paths → domains not running the same configuration.* This is the
single evidence inventory of every runbook control path, domain-mapped, with
duplicate/drift flags and a **recommended** disposition for each. Disposition is a
proposal for human decision (chain-of-custody preserved); nothing here self-executes.

## Sources of truth (where control paths live today)

| Source | Kind | Count | Note |
|---|---|---|---|
| `Tools/runbook-executor/src/index.ts` | hardcoded registry | 60 distinct `RB-*` IDs | authoritative executor registry |
| `Tools/runbook-executor/src/*Runbook.ts` | standalone modules | 4 | koreMintTreasury, vectorZuluProposal, inotrahTrustedBeneficiary, institutionalWalletAccess |
| `Scripts/rb_*.py` | operator scripts | 15 | invoked out-of-band |
| `Tools/runbook-executor/Scripts/rb_*.py` | operator scripts | 1 | **duplicate** of `Scripts/rb_corridor_rescore_001.py` |
| `Tools/runbook-executor/tmp/*.json` | envelopes/params | 14 | uncommitted operational artifacts (evidence sprawl) |

## HIGH-priority drift findings (the core problem, quantified)

| # | Finding | Evidence | Recommended disposition |
|---|---|---|---|
| D1 | **Duplicate ID for one payroll path** | `RB-EMP001-JAN-PAYROLL-STDBANK-TREASURY-001` and `rb-emp001-january-payroll-stdbank-treasury-001` both registered | Collapse to ONE canonical ID; retire the other (GATED — payroll) |
| D2 | **Payroll runbook sprawl (~12)** | `RB-EMERGENCY-PAYROLL-{MORGAN,ZA,NEW-RUN-T0,OVERRIDE-BATCH,CRM-INITIATED-...}`, `RB-CONSOLIDATED-PAYROLL-REALISE-ACCOUNTS-TODAY-V1`, `RB-EMP001-*` (x2), `rb-payroll-vault-prefund-multi-001`, `RB-PAYROLL-STATUTORY-REMITTANCE-SARS-LABOUR-V1`, `rb-standard-bank-directors-salary-9530500-20260626` | Consolidate to a single parameterized payroll runbook family; retire one-off dated variants (GATED — payroll) |
| D3 | **Duplicate script file** | `rb_corridor_rescore_001.py` exists in both `Scripts/` and `Tools/runbook-executor/Scripts/` | Keep one canonical copy; the executor should reference it (non-financial) |
| D4 | **ID casing convention broken (8)** | lowercase IDs: `rb-autonomous-operator-access-v1`, `rb-autonomous-operator-activate-v1`, `rb-krn-cont-migration-001`, `rb-metrobank-chf-500m-fideliter-global-resync-20260612`, `rb-mlg-iolta-sovereign-payout-001`, `rb-payroll-vault-prefund-multi-001`, `rb-standard-bank-directors-salary-9530500-20260626`, `rb-emp001-january-payroll-...` | Normalize to `RB-*` uppercase convention (metadata only; NOT the gated action) |
| D5 | **36 registered git worktrees** | `git worktree list` — 13 under `C:\Code\`, 23 under `%TEMP%`; a stray `kn-rbreg` copy of executor source appeared in search | Classify each active/merged/stale; prune ONLY with per-item sign-off (may contain in-progress work) |
| D6 | **14 uncommitted tmp/ envelopes** | `Tools/runbook-executor/tmp/` (force-settlement, inotrah-beneficiary, swift-escalation, catalog-deploy, pnr-route-repair, ...) | Move to evidence store or delete stale; do not leave gated-path params loose |

## Full registry — domain map + gate classification

Legend — **Gate:** `GATED` = touches a frozen item (money/payroll/beneficiary/KoreID/ledger);
`OPS` = non-financial (deploy/infra/security/data). **Disp:** KEEP · DEDUPE · NORMALIZE-ID · RETIRE-CANDIDATE.

### Payroll — GATED (frozen)
| Runbook ID | Gate | Flag | Disp |
|---|---|---|---|
| RB-CONSOLIDATED-PAYROLL-REALISE-ACCOUNTS-TODAY-V1 | GATED | D2 | DEDUPE |
| RB-EMERGENCY-PAYROLL-CRM-INITIATED-2026-06-03 | GATED | D2 | RETIRE-CANDIDATE (dated) |
| RB-EMERGENCY-PAYROLL-MORGAN | GATED | D2 | DEDUPE |
| RB-EMERGENCY-PAYROLL-NEW-RUN-T0 | GATED | D2 | DEDUPE |
| RB-EMERGENCY-PAYROLL-OVERRIDE-BATCH | GATED | D2 | DEDUPE |
| RB-EMERGENCY-PAYROLL-ZA | GATED | D2 | DEDUPE |
| RB-EMP001-JAN-PAYROLL-STDBANK-TREASURY-001 | GATED | D1 | DEDUPE (canonical) |
| rb-emp001-january-payroll-stdbank-treasury-001 | GATED | D1,D4 | RETIRE-CANDIDATE |
| RB-EMP001-JAN-PAYROLL-VERIFY-001 | GATED | — | KEEP |
| rb-payroll-vault-prefund-multi-001 | GATED | D2,D4 | NORMALIZE-ID |
| RB-PAYROLL-STATUTORY-REMITTANCE-SARS-LABOUR-V1 | GATED | — | KEEP |
| rb-standard-bank-directors-salary-9530500-20260626 | GATED | D4 | RETIRE-CANDIDATE (dated) |

### Treasury / Liquidity / Settlement — GATED (frozen)
| Runbook ID | Gate | Flag | Disp |
|---|---|---|---|
| RB-CAPITEC-ABSA-1B-SAMOS-T0-001 | GATED | — | KEEP |
| RB-CONSOLIDATED-CRYPTO-SWIFT-LIQUIDITY-TODAY-V1 | GATED | — | KEEP |
| RB-DEUTSCHE-APPROVED-PACK-001 | GATED | — | KEEP |
| RB-FNB-CAPITEC-PAYSHAP-500ZAR-T0-20260616 | GATED | dated | RETIRE-CANDIDATE |
| RB-FNB-ENLOPROX-LOCAL-BOOK-TRANSFER-29900000-20260601 | GATED | dated | RETIRE-CANDIDATE |
| RB-FNB-OP-TREASURY-H2H-INTRACOMPANY-LIQUIDITY-6030000000-20260603 | GATED | dated | RETIRE-CANDIDATE |
| RB-STANDARD-BANK-OP-TREASURY-H2H-INTRACOMPANY-LIQUIDITY-6030000000-20260603 | GATED | dated | RETIRE-CANDIDATE |
| RB-FORCE-LIQUIDITY-LIFT-QUANTUM-SOV-001 | GATED | — | KEEP |
| RB-FORCE-SETTLEMENT-M365-DEPLOY-001 | GATED | — | KEEP |
| RB-GLOBAL-VAULT-SYNC-PAIRING-001 | GATED | — | KEEP |
| RB-IBUTHO-DEFENCE-STDBANK-TRUSTED-LINK-V1 | GATED | — | KEEP |
| rb-metrobank-chf-500m-fideliter-global-resync-20260612 | GATED | D4,dated | RETIRE-CANDIDATE |
| rb-mlg-iolta-sovereign-payout-001 | GATED | D4 | NORMALIZE-ID |

### Crypto / Swap / Mint — GATED (frozen; ledger mutation)
| Runbook ID | Gate | Flag | Disp |
|---|---|---|---|
| RB-ETH-KKUSD-TRANSFER-100K-001 | GATED | — | KEEP |
| RB-GENESIS-BURN-500T-001 | GATED | — | KEEP |
| RB-KORESAFE-KUSD10K-ETH-USDC-SWAP-T0-20260612 | GATED | dated | RETIRE-CANDIDATE |
| RB-KORE-TREASURY-MINT-001 (module: koreMintTreasuryRunbook.ts) | GATED | — | KEEP |

### Beneficiary / KoreID / Card — GATED (frozen)
| Runbook ID | Gate | Flag | Disp |
|---|---|---|---|
| RB-INOTRAH-TRUSTED-BENEFICIARY-ONBOARD-001 | GATED | — | KEEP |
| RB-KOREID-REGISTRY-MIGRATE-001 | GATED | — | KEEP |
| RB-KOREID-WORKFORCE-ISSUE-001 | GATED | — | KEEP |
| RB-STRIPE-CARD-ISSUING-001 | GATED | — | KEEP |
| RB-VECTOR-ZULU-PROPOSAL-EXECUTE-V1 (module) | GATED | — | KEEP |
| (module) institutionalWalletAccessRunbook.ts | GATED | — | KEEP |

### SWIFT / RMA messaging — GATED-adjacent
| Runbook ID | Gate | Flag | Disp |
|---|---|---|---|
| RB-SWIFT-CONFIRMATION-ESCALATION-TX-001 | GATED | — | KEEP |
| RB-SWIFT-RMA-WELLS-FARGO-US-BANK-001 | GATED | — | KEEP |

### Deploy / Go-live / Infra — OPS (non-financial)
| Runbook ID | Gate | Flag | Disp |
|---|---|---|---|
| RB-API-DEPLOYMENT-ROLLOUT-KORENET-API-2026-06-03 | OPS | dated | RETIRE-CANDIDATE |
| RB-CLUSTER-WORKLOAD-REPAIR-RESYNC-V1 | OPS | — | KEEP |
| RB-COPILOT-PRIME-CATALOG-DEPLOY-001 | OPS | — | KEEP |
| RB-CRYPTOHOST-SERVICE-IMAGE-REPAIR-20260612 | OPS | dated | RETIRE-CANDIDATE |
| RB-CUSTOMER-VISIBLE-FULL-STACK-GO-LIVE-V1 | OPS | — | KEEP |
| RB-DISASTER-RECOVERY-RESTORE-001 | OPS | — | KEEP |
| RB-GOLIVE-REMEDIATION-VALIDATE-001 | OPS | — | KEEP |
| RB-INGRESS-WAVE1-PARALLEL30-2026-06-02 | OPS | dated | RETIRE-CANDIDATE |
| RB-KORENET-GO-LIVE-PROD-001 | OPS | — | KEEP |
| RB-MCP-FLEET-DIGEST-ROLLOUT-001 | OPS | — | KEEP |
| RB-MCP-RUNBOOK-EXECUTOR-ROLLOUT-2026-06-03 | OPS | dated | RETIRE-CANDIDATE |
| RB-PNR-GOLIVE-ARM-20260612 | OPS | dated | KEEP (arming gate) |
| RB-PNR-GOLIVE-ROUTE-REPAIR-20260612 | OPS | dated | RETIRE-CANDIDATE |
| RB-QUANTUM-SOVEREIGN-MESH-WIREUP-DEPLOY-V1 | OPS | — | KEEP |
| RB-ADO-MCP-FLEET-PIPELINE-SETUP-001 | OPS | — | KEEP |

### Security / Data / Verify — OPS (non-financial)
| Runbook ID | Gate | Flag | Disp |
|---|---|---|---|
| RB-CORRIDOR-RESCORE-001 | OPS | D3 | DEDUPE (script) |
| RB-MTLS-ROTATE-001 | OPS | — | KEEP |
| RB-VZ-MTLS-CERT-REISSUE-001 | OPS | — | KEEP |
| rb-autonomous-operator-access-v1 | OPS | D4 | NORMALIZE-ID |
| rb-autonomous-operator-activate-v1 | OPS | D4 | NORMALIZE-ID |
| rb-krn-cont-migration-001 | OPS | D4 | NORMALIZE-ID |
| RB-ONBOARDING-BACKFILL-PURGE-001 | OPS | — | KEEP |
| RB-ONE-KORE-BLUEPRINT-VALIDATE-001 | OPS | — | KEEP |
| RB-GODMODE-ORCH-DRYVERIFY-001 | OPS | — | KEEP |
| RB-GODMODE-ORCH-PRODVERIFY-002 | OPS | — | KEEP |

> Note: `RB-INGRESS-WAVE` appears as a search substring of `RB-INGRESS-WAVE1-PARALLEL30-2026-06-02`
> and is not treated as a separate runbook.

## Recommended next steps (all require human sign-off; nothing auto-executed)

1. **ID normalization pass (OPS, safe):** rename the 8 lowercase IDs to `RB-*` uppercase in
   `src/index.ts` — metadata only, no gated behaviour change. Lowest-risk drift fix.
2. **Script dedupe (OPS, safe):** collapse the two `rb_corridor_rescore_001.py` copies to one
   canonical file the executor references.
3. **Payroll family consolidation (GATED — plan only):** design ONE parameterized payroll
   runbook to replace the ~12 variants; retire dated one-offs. Requires Bryan + compliance
   sign-off before any registry change; frozen for execution regardless.
4. **Dated one-off retirement (GATED for financial, OPS for deploy):** mark all `*-YYYYMMDD` /
   `*-2026-06-03` single-use runbooks RETIRE-CANDIDATE; retire after confirming no active reference.
5. **Worktree ledger:** classify the 36 worktrees (Track 2) before any prune.
6. **tmp/ envelope cleanup:** relocate/retire the 14 loose envelopes per chain-of-custody.

## Track 2 companion — Worktree drift ledger (D5)

Read-only classification vs `origin/main` (`51425bfcca`). `MERGED` = fully merged
(safe-to-prune candidate). `AHEAD +n` = holds `n` unmerged commits → **HOLD for review, do NOT prune**.
No worktree was pruned; this is disposition evidence only.

**MERGED — safe-to-prune candidates (22)** — pending Bryan's confirm:
`kn-agentapikey-build`, `kn-agentapikey-final`, `kn-golive-preflight`, `kn-grw49`, `kn-inv50`,
`kn-recon-rename`, `kn-swift-runbook`, `korenet-ecosystem-sparse`, `korenet-obs-hotfix`,
`%TEMP%/kn-actions-fix-v2`, `%TEMP%/kn-apibuild`, `%TEMP%/kn-churn43x`, `%TEMP%/kn-cx42w`,
`%TEMP%/kn-deploy-main`, `%TEMP%/kn-dispute46`, `%TEMP%/kn-ess12`, `%TEMP%/kn-gen`,
`%TEMP%/kn-health-omega40`, `%TEMP%/kn-ktx-list`, `%TEMP%/kn-ncdchoke`, `%TEMP%/kn-nextgen150`,
`%TEMP%/kn-platform`, `%TEMP%/kn-pricing44x`, `%TEMP%/kn-reva45`, `%TEMP%/kn-swiftbuild`, `%TEMP%/kn-t150-wt`.

**AHEAD — HOLD, contains unmerged work (do NOT prune):**
| Worktree | Unmerged commits | Note |
|---|---|---|
| `korenetnew` | +25 | **PRIMARY working tree — never prune** (wip/local-uncommitted-parked) |
| `_kore_build_wt` | +174 | detached HEAD, large — needs review |
| `korenet-pnrfix2` | +2 | pnr-signer-hotfix |
| `o20fix` | +1 | omega20 placeholder fix |
| `%TEMP%/kn-autoheal-ctrl` | +1 | autoheal remediation controller |
| `%TEMP%/kn-inttests` | +1 | integration fail-closed tests |
| `%TEMP%/kn-main-restore-check` | +1 | governance-gate azure inputs |
| `%TEMP%/kn-omega-env` | +1 | omega teams env |
| `%TEMP%/kn-popbuild` | +1 | payments population backfill |
| `%TEMP%/kn-pr5849-validate` | +1 | PR #5849 validation |

Recommended (human sign-off): prune the 22 MERGED worktrees with
`git worktree remove <path> --force` after a final `git status` confirms each is clean; leave all
AHEAD trees untouched until their branches land or are explicitly abandoned by Bryan.

## Guardrails honoured
- `evidence_before_representation`: every row backed by `src/index.ts` / `git worktree` / `kubectl` evidence.
- `chain_of_custody_preserved`: no deletion, no retirement, no execution performed.
- `copilot_operational_authority: false`: all dispositions are recommendations for human decision.
- Freeze scope intact: no money movement, payroll, beneficiary activation, KoreID creation, or ledger mutation touched.
