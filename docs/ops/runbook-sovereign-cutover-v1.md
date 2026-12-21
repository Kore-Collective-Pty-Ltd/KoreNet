# Runbook: sovereign-cutover-v1 (Sovereign Cloud Cutover)

**Risk:** CRITICAL  
**Runbook ID:** `sovereign-cutover-v1`  
**Confirmation phrase (exact):** `CONFIRM RUNBOOK EXECUTION: sovereign-cutover-v1`

This runbook does **not** execute payments or settlements. It verifies the LIFE ladder, records a quorum seal, and optionally records Phase 2 severance intent.

## LIFE ladder (Phase 0)

| Rung | Name | Checks |
|------|------|--------|
| **L** | Liquidity | Standard Bank KIP onboarding + `STD_BANK_LEDGER_BALANCE_ZAR` |
| **I** | Identity | Fleet workload identity SA labels, ZeroTrust alignment, bond secret |
| **F** | Finality | Fleet governance dry-run, recent settled payroll anchor |
| **E** | Evidence | `LICK_HMAC_KEY`, Copilot manifests, genesis hash (when enforced) |

All four rungs must be **GREEN** before Phase 1. AMBER is blocking unless `LIFE_ALLOW_AMBER=1` (audit-only).

## Prerequisites

1. `LICK_HMAC_KEY` available (Key Vault / operator env).
2. `STD_BANK_LEDGER_BALANCE_ZAR` set for KIP attestation.
3. Fleet agents reporting heartbeats (governance dry-run not DEGRADED).
4. API deployments aligned on `ZeroTrust__Enabled` (no split posture).
5. `GENESIS_BLOCK_07_HASH` set for Phase 1 seal (unless `LIFE_SKIP_GENESIS_HASH_CHECK=1`).

## Phase 0 - probe only

```powershell
.\Scripts\Invoke-SovereignCutoverV1.ps1 -Phase0Only
```

```bash
python Scripts/probe_life_ladder_phase0.py
```

Evidence: `deployments/sovereign_evidence/life-ladder-probe/`

Exit code `0` = armed; `2` = blocked.

## Phase 1 - seal (after LIFE GREEN)

Operator must type the **exact** confirmation phrase. *(mandatory: AGENTS.md
confirmation gate + quorum — cutover is an irreversible-affecting transition;
role: authorized operator + CEO/CFO signatories; resume automation: never.)*
CEO and CFO quorum flags required (or `SOVEREIGN_CUTOVER_SKIP_QUORUM=1` in non-prod only).

```powershell
.\Scripts\Invoke-SovereignCutoverV1.ps1 `
  -ConfirmationPhrase 'CONFIRM RUNBOOK EXECUTION: sovereign-cutover-v1' `
  -CeoApproval -CfoApproval `
  -GenesisBlockHash '<genesis-block-07-hash>'
```

## Phase 2 - severance record (optional)

Does not mutate cluster by default. Records severance intent only.

```powershell
.\Scripts\Invoke-SovereignCutoverV1.ps1 `
  -ConfirmationPhrase 'CONFIRM RUNBOOK EXECUTION: sovereign-cutover-v1' `
  -CeoApproval -CfoApproval `
  -GenesisBlockHash '<hash>' `
  -ExecutePhase2
```

Live cluster patches require explicit `SOVEREIGN_CUTOVER_APPLY_CLUSTER_PATCHES=1` plus separate infra approval.

## MCP / fleet execution

- **Watchdog MCP:** `infra/mcp-watchdog/servers/runbook-mcp.js` - `runbooks_execute` with `runbookId: sovereign-cutover-v1`
- **Production executor:** `Tools/runbook-executor` - same confirmation phrase; publishes Service Bus audit events

## Manifest

`config/runbooks/sovereign-cutover-v1.yaml`

## Evidence layout

```
deployments/sovereign_evidence/
  life-ladder-probe/
  sovereign_cutover/SOV-CUTOVER-<date>-<id>/
    orchestration_summary.json
```

## Rollback

Phase 2 is documented as irreversible by design. Operational rollback is via standard ingress/API runbooks, not automatic reversal from this runbook.
