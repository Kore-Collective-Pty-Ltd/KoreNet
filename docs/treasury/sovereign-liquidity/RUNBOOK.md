# Sovereign Multi-Chain Liquidity ù Preflight Runbook

**Runbook ID:** `sovereign-liquidity-preflight-v1`  
**Class:** Read-only preflight and evidence scaffolding (no funds movement)  
**Companion docs:** APPROVAL_PLAYBOOK, AUDIT_EVIDENCE_PACK, EXCHANGE_INTEGRATION_PLAN, SYSTEM_OVERVIEW, TREASURY_DASHBOARD_SPEC  

This runbook does **not** deploy contracts, move funds, sign transactions, or arm SPENDABLE state. It validates the documentation pack, creates empty evidence scaffolding, and produces a preflight report for Phase A engineering review.

---

## Mandatory confirmation gate

State-changing operations (pool seed, bridge arm, go-live, exchange withdrawal) require:

`CONFIRM RUNBOOK EXECUTION: <runbookId>`

This preflight runbook (`sovereign-liquidity-preflight-v1`) is **read-only** and does not require the confirmation phrase.

---

## Scope

Use when:

- Onboarding the sovereign liquidity documentation pack for review
- Preparing Phase A pre-deployment approval
- Verifying evidence directory scaffolding before human sign-off
- Engineering review prior to any production cutover

---

## Prerequisites

| Item | Requirement |
| --- | --- |
| Documentation pack | All five core docs present under `docs/treasury/sovereign-liquidity/` |
| Authority alignment | `DELEGATED_AUTHORITY_ALIGNMENT.md` reviewed against `DA-HVP-001-PROD` |
| Operator shell | Read access to repository |
| Secrets | None required for this runbook |

---

## Preflight steps (read-only)

### Step 1 ù Documentation completeness

Verify presence of:

| File | Required |
| --- | --- |
| `APPROVAL_PLAYBOOK.md` | Yes |
| `AUDIT_EVIDENCE_PACK.md` | Yes |
| `EXCHANGE_INTEGRATION_PLAN.md` | Yes |
| `SYSTEM_OVERVIEW.md` | Yes |
| `TREASURY_DASHBOARD_SPEC.md` | Yes |
| `DELEGATED_AUTHORITY_ALIGNMENT.md` | Yes |
| `RUNBOOK.md` | Yes |

**Stop** if any file is missing.

### Step 2 ù Cross-reference integrity

Verify each core doc references at least one other pack document (no orphan docs).

**Stop** if cross-references are broken.

### Step 3 ù Evidence scaffold

Confirm directory tree exists under `evidence/sovereign-liquidity/` per AUDIT_EVIDENCE_PACK ù8.1:

- `contracts/`, `pools/`, `bridges/`, `vaults/`, `signatures/`, `audit_hashes/`, `exchanges/`
- Phase subfolders under `signatures/phase-a` through `phase-e`
- Template JSON stubs (placeholders only, no live addresses)

**Stop** if scaffold is incomplete.

### Step 4 ù Template manifest

Verify `evidence/sovereign-liquidity/audit_hashes/manifest-template.json` exists and lists scaffold files.

### Step 5 ù Threshold alignment

Confirm `DELEGATED_AUTHORITY_ALIGNMENT.md` bands match:

- `docs/treasury/Delegated-Authority-Policy-Production.md` B1ùB4 ZAR ranges
- Exchange withdrawal tiers in `EXCHANGE_INTEGRATION_PLAN.md`
- Dashboard alert thresholds in `TREASURY_DASHBOARD_SPEC.md`

### Step 6 ù Safety posture check

Confirm no file under `docs/treasury/sovereign-liquidity/` contains:

- Literal private key material or API secret values (placeholder paths such as `<KV_SECRET_KRAKEN_API_SECRET>` are permitted)
- Real production contract addresses matching `0x` + 40 hex chars (placeholders such as `<TREASURY_SAFE_ADDRESS>` are permitted)

### Step 7 ù Preflight report

Generate or update:

`docs/treasury/sovereign-liquidity/PREFLIGHT_REPORT.md`

Report must include:

- Timestamp (UTC)
- `correlationId` placeholder for operator session
- Pass/fail per step 1ù6
- Open items for Phase A human sign-off
- Explicit statement: **System is NOT SPENDABLE**

---

## Postflight (after human Phase A approval)

When Commander + Operator sign Phase A checkpoints (outside this runbook):

1. Populate `evidence/sovereign-liquidity/signatures/phase-a/` approval records
2. Update `PREFLIGHT_REPORT.md` with Phase A completion note
3. Proceed to Phase B contract authorisation per APPROVAL_PLAYBOOK

---

## Exit criteria

Preflight is **PASS** when:

1. All seven documentation files exist
2. Cross-references resolve within the pack and treasury README
3. Evidence scaffold complete with template stubs
4. Threshold alignment document matches DA-HVP bands
5. Safety posture check clean
6. `PREFLIGHT_REPORT.md` published with all steps PASS
7. SPENDABLE state remains **false** (no go-live arming)

---

## Escalation

| Condition | Action |
| --- | --- |
| Missing doc or scaffold | HOLD Phase A; remediate before review meeting |
| Threshold drift vs DA-HVP | Treasurer + policy owner reconcile |
| Safety posture failure | STOP; security review before continuing |

---

## Related documents

- [Treasury README](../README.md)
- [Delegated Authority Policy (Production)](../Delegated-Authority-Policy-Production.md)
- [Sovereign control-plane preflight](../runbooks/sovereign-control-plane-preflight-postflight-runbook.md) (orthogonal AKS/control-plane scope)
