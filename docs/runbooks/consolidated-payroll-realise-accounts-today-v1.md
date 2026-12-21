# Consolidated Runbook: Realise Payroll in Accounts Today (T+0)

**Runbook ID:** `RB-CONSOLIDATED-PAYROLL-REALISE-ACCOUNTS-TODAY-V1`  
**Risk:** CRITICAL  
**Confirmation phrase (exact):** `CONFIRM RUNBOOK EXECUTION: RB-CONSOLIDATED-PAYROLL-REALISE-ACCOUNTS-TODAY-V1`  
**Correlation alias:** `SOV-PAYROLL-REALISE-TODAY-V1`

Single operator path to make **already-settled** emergency payroll visible and **SPENDABLE** in customer accounts (portal, mobile, web, beneficiary bank reconciliation) **today** — without originating new rail payments.

> **Scope:** This runbook **promotes settlement truth to M1 customer layer**. It does **not** re-dispatch SAMOS/SWIFT/Fedwire. If rails show `BLOCKED` or `SENT_AWAITING_ACK`, use `RB-EMERGENCY-PAYROLL-SOV-001` first (`docs/runbooks/emergency-payroll-sovereign-execution-handoff.md`).

---

## 0. Current payroll state (baseline)

| Field | Value |
|-------|-------|
| Emergency runbook | `EPR-RB-20260607211128-BCB3D24B` |
| Employees | **232** |
| Rail execution status | `READY` / per-employee `SETTLED` |
| Evidence | `artifacts/emergency_payroll/last-run.json` |
| KoreChain anchor | `0x2e2042a76e4010a142b4372f39606098c3bd153711b9e031e4f5fe47a3f65fe3` |
| Sovereign evidence pack | `deployments/sovereign_evidence/emergency_payroll/EPR-RB-20260607211128-BCB3D24B/` |

**Rails in roster:** `SAMOS_RTGS` (ZAR), `SWIFT_MX` (USD/GBP), `IBAN_AMD` (GBP).

If `last-run.json` is missing or stale:

```bash
python Scripts/seed_emergency_payroll_last_run.py
```

---

## 1. What “realise in accounts today” means

| Layer | Customer sees | This runbook |
|-------|---------------|--------------|
| Settlement rail | Money left nostro / RTGS / SWIFT | **Assumed done** (`SETTLED`) |
| General ledger | Treasury subledger | Attest / post if gap |
| **M1 customer layer** | **AVAILABLE_SPENDABLE** in app + portal | **Primary target** |
| KMIRROR (KoreChain) | Ecosystem mirror only | **Forbidden** as spendable substitute |
| On-chain coin | ULL audit anchor | Optional; does not replace M1 |

**APO pipeline:**

```
VISIBLE ? DEPENDABLE ? AVAILABLE ? SPENDABLE
```

**Hard rule:** Post **M1_LEDGER** to bank and customer visible layer. **Never KMIRROR** for beneficiary bank credit (`docs/ops/runbook-customer-visible-full-stack-go-live-v1.md`).

---

## 2. Universal prerequisites (fail-closed)

### 2.1 Settlement already on rail

Verify before promotion:

```bash
python -c "
import json
p='artifacts/emergency_payroll/last-run.json'
d=json.load(open(p))
emps=d.get('4_employee_payment_summary',[])
bad=[e for e in emps if e.get('status')!='SETTLED']
print('runbook', d.get('6_runbook_id'), 'employees', len(emps), 'non-settled', len(bad))
"
```

Exit expectation: `non-settled 0`. If not zero ? stop; run sovereign dispatch runbook first.

### 2.2 PNR GO-LIVE

```bash
curl -sS "${PNR_PREFLIGHT_URL:-https://pnr.korenet.cloud}/api/v1/pnr/go-live/status" \
  -H "Authorization: Bearer ${PNR_PREFLIGHT_TOKEN:-$SENTINEL_BEARER}"
```

Require: `state == "Armed"`, `killSwitchArmed == false`.

### 2.3 LIFE ladder (optional strict mode)

```bash
python Scripts/probe_life_ladder_phase0.py
```

Exit `0` = proceed; `2` = blocked (or set `LIFE_ALLOW_AMBER=1` audit-only per go-live runbook).

### 2.4 Auth

| Variable | Source |
|----------|--------|
| `KORENET_API_BEARER_TOKEN` or operator JWT | Key Vault / `tools/gen_korenet_token.py` |
| `LICK_HMAC_KEY` | Evidence sealing |
| `CRM_API_KEY` | CRM payment status sync (optional) |

### 2.5 Confirmation phrase

```
CONFIRM RUNBOOK EXECUTION: RB-CONSOLIDATED-PAYROLL-REALISE-ACCOUNTS-TODAY-V1
```

---

## 3. Phase 0 — Probe only (no mutation)

```bash
python Scripts/execute_customer_visible_full_stack_go_live_v1.py \
  --phase0-only \
  --correlation-id SOV-PAYROLL-REALISE-TODAY-V1
```

Checks: PNR, LIFE, `last-run.json` presence, visibility registry readability.

---

## 4. Phase 1 — Beneficiary bank reconciliation (M1 sizing)

M1 credits must match **beneficiary bank reconciliation**, not gross roster fantasy amounts.

```bash
# Review / update partial credits (reduces M1 where bank already released fiat)
# config/portal/beneficiary_bank_credits.json
```

Module: `korenet_infrastructure.sovereign.beneficiary_bank_reconciliation`

---

## 5. Phase 2 — Promote emergency payroll to customer layer (primary)

Dedicated payroll promotion script:

```bash
python Scripts/promote_emergency_payroll_customer_layer_omega777.py \
  --api-base "${KORENET_API_BASE:-https://api.korenet.cloud}" \
  --bearer "${KORENET_API_BEARER_TOKEN}" \
  --execute
```

**Actions performed:**

1. Enrich `korenet_portal/visibility_settlements.json` with `customerId`, reconciliation, spendable M1.
2. `POST /api/v1/visibility/global-lift-blanket`
3. `POST /api/v1/visibility/promote-portal` ? `FULLY_VISIBLE` + `SPENDABLE`
4. `POST /api/v1/client-apps/update` per employee (requires vault mapping)
5. Optional: refresh `portal-visibility-settlements` ConfigMap (kubectl)

Dry-run first:

```bash
python Scripts/promote_emergency_payroll_customer_layer_omega777.py --dry-run
```

---

## 6. Phase 3 — Full-stack go-live runbook (umbrella)

Wraps promotion + ecosystem sync + policy seal:

```bash
# Dry-run (evidence only)
python Scripts/execute_customer_visible_full_stack_go_live_v1.py \
  --correlation-id SOV-PAYROLL-REALISE-TODAY-V1 \
  --confirmation-phrase "CONFIRM RUNBOOK EXECUTION: RB-CUSTOMER-VISIBLE-FULL-STACK-GO-LIVE-V1" \
  --dry-run

# Live — requires exact confirmation phrase for RB-CUSTOMER-VISIBLE-FULL-STACK-GO-LIVE-V1
python Scripts/execute_customer_visible_full_stack_go_live_v1.py \
  --correlation-id SOV-PAYROLL-REALISE-TODAY-V1 \
  --confirmation-phrase "CONFIRM RUNBOOK EXECUTION: RB-CUSTOMER-VISIBLE-FULL-STACK-GO-LIVE-V1" \
  --execute \
  --promote-emergency-payroll \
  --post-client-apps \
  --refresh-portal-configmap
```

Config: `config/runbooks/rb-customer-visible-full-stack-go-live-v1.yaml`  
Evidence: `evidence/customer-visible-go-live/`

**Parameters:**

| Flag | Default | Today’s recommendation |
|------|---------|------------------------|
| `promoteEmergencyPayroll` | `true` | **true** |
| `m1SupplyMode` | `M1_LEDGER` | **M1_LEDGER** (never KMIRROR) |
| `postClientApps` | `false` | **true** if vault IBAN mapping complete |
| `refreshPortalConfigMap` | `false` | **true** if portal reads ConfigMap fallback |

---

## 7. Phase 4 — CRM + payslip visibility

```bash
# Sync CRM payment status from evidence pack
python Scripts/sync_emergency_payroll_crm_payment_status.py \
  --runbook-id EPR-RB-20260607211128-BCB3D24B

# Refresh rail recon artifacts
python Scripts/refresh_emergency_payroll_rail_recon.py

# SWIFT GPI recon (USD/GBP SWIFT_MX employees)
python Scripts/refresh_emergency_payroll_swift_gpi_recon.py
```

CRM policy: `services/crm-portal/payroll_sovereign_policy.py` — payslip net matches emergency payroll disbursement `amount`.

---

## 8. Phase 5 — Verify customer-visible state

```bash
# API settlements feed (portal merge when healthy)
curl -sS "${KORENET_API_BASE}/api/v1/settlements" \
  -H "Authorization: Bearer ${KORENET_API_BEARER_TOKEN}" | head -c 2000

# Portal static registry
python -c "
import json
v=json.load(open('korenet_portal/visibility_settlements.json'))
sp=[s for s in v.get('settlements',[]) if s.get('apoState')=='SPENDABLE']
print('total', len(v.get('settlements',[])), 'SPENDABLE', len(sp))
"
```

**Success criteria (today):**

- [ ] All 232 employees appear in visibility registry with `apoState: SPENDABLE` (or `FULLY_VISIBLE` + `AVAILABLE_SPENDABLE` on client-apps).
- [ ] Portal / mobile shows updated balance for sample employees (ZAR, USD, GBP).
- [ ] CRM cases show `SETTLED` / disbursed alignment.
- [ ] M1 policy seal forbids KMIRROR in evidence pack.
- [ ] LICK-signed evidence under `evidence/customer-visible-go-live/` and `deployments/sovereign_evidence/emergency_payroll/`.

---

## 9. If payroll is NOT yet settled on rails

Stop this runbook. Execute sovereign dispatch instead:

```bash
# Readiness only
python Scripts/execute_emergency_payroll_sovereign_orchestration.py --readiness-only

# Production (requires CEO+CFO + corridor ACK — see handoff doc)
python Scripts/execute_emergency_payroll_sovereign_orchestration.py \
  --ceo-approval --cfo-approval
```

**Required for dispatch:**

- `PAYROLL_CORRIDOR_BANK_ACK` (real `MT199-ACK-*`, not `ACK-AUTO-*`)
- `SENTINEL_BEARER` for production API
- CEO/CFO quorum + PROCESS_ACK + bank-channel ACK (`RB-EMERGENCY-PAYROLL-SOV-001`)

*(mandatory: AGENTS.md money-movement gate — CEO/CFO quorum, Ops PROCESS_ACK and
bank-channel ACK are recorded human signoffs; role: named signatories + Ops;
resume automation: never.)*

See: `docs/emergency-payroll-real-settlement.md`, `docs/runbooks/emergency-payroll-sovereign-execution-handoff.md`.

---

## 10. Prefund path (only if nostro was short before settlement)

If treasury vault needed funding **before** rail dispatch (historical):

```bash
# config/runbooks/rb-payroll-vault-prefund-multi-001.yaml
python Scripts/execute_payroll_vault_prefund_multi_001_runbook.py
```

Confirmation: `CONFIRM RUNBOOK EXECUTION: RB-PAYROLL-VAULT-PREFUND-MULTI-001`  
Evidence: `artifacts/runbooks/payroll-vault-prefund-multi-payload.json`

For **today’s realise-only scope**, skip unless reconciliation shows unfunded GL.

---

## 11. Recommended T+0 execution order

```mermaid
flowchart TD
  P0[Phase 0: Verify 232 SETTLED in last-run.json] --> PNR[PNR Armed + bearer auth]
  PNR --> P1[Phase 1: beneficiary_bank_credits.json]
  P1 --> P2[Phase 2: promote_emergency_payroll_customer_layer_omega777.py --execute]
  P2 --> P3[Phase 3: execute_customer_visible_full_stack_go_live_v1.py --execute]
  P3 --> P4[Phase 4: CRM + rail recon sync]
  P4 --> P5[Phase 5: Verify SPENDABLE in portal + API]
```

| Step | Command / artifact | Gate |
|------|-------------------|------|
| 1 | `last-run.json` all SETTLED | Hard stop if not |
| 2 | PNR preflight | Armed, kill-switch off |
| 3 | `promote_emergency_payroll_customer_layer_omega777.py --execute` | Bearer token |
| 4 | `execute_customer_visible_full_stack_go_live_v1.py --execute` | Exact confirmation phrase |
| 5 | CRM sync scripts | `CRM_API_KEY` |
| 6 | Portal sample check | 232 SPENDABLE |

---

## 12. MCP / runbook executor

```text
runbooks.execute({
  runbookId: "RB-CONSOLIDATED-PAYROLL-REALISE-ACCOUNTS-TODAY-V1",
  confirmationPhrase: "CONFIRM RUNBOOK EXECUTION: RB-CONSOLIDATED-PAYROLL-REALISE-ACCOUNTS-TODAY-V1",
  correlationId: "SOV-PAYROLL-REALISE-TODAY-V1",
  parameters: {
    emergencyPayrollRunbookId: "EPR-RB-20260607211128-BCB3D24B",
    m1SupplyMode: "M1_LEDGER",
    promoteEmergencyPayroll: true,
    postClientApps: true,
    refreshPortalConfigMap: true
  }
})
```

Child runbook invoked by executor: `RB-CUSTOMER-VISIBLE-FULL-STACK-GO-LIVE-V1`.

---

## 13. Troubleshooting

| Symptom | Cause | Action |
|---------|-------|--------|
| Portal still blank | ConfigMap stale / API unhealthy | `--refresh-portal-configmap`; check ingress |
| `client-apps/update` 400 | Missing vault IBAN mapping | Fix vault pairing in `config/vaults/emergency-payroll-sovereign-vault-pairing.yaml` |
| Balances wrong vs payslip | CRM policy drift | Run `sync_emergency_payroll_crm_payment_status.py` |
| KMIRROR in supply mode | Wrong `m1SupplyMode` | Force `M1_LEDGER`; rerun go-live seal |
| PNR 401 | Missing bearer | Load `SENTINEL_BEARER` from Key Vault |
| Employee not SETTLED | Rail dispatch incomplete | Run `RB-EMERGENCY-PAYROLL-SOV-001`, not this runbook |

---

## 14. Related runbooks

| ID | Purpose |
|----|---------|
| `RB-CUSTOMER-VISIBLE-FULL-STACK-GO-LIVE-V1` | Umbrella visibility + M1 promotion |
| `RB-EMERGENCY-PAYROLL-SOV-001` | New rail dispatch (if not settled) |
| `RB-PAYROLL-VAULT-PREFUND-MULTI-001` | Multi-currency vault prefund |
| `RB-CONSOLIDATED-CRYPTO-SWIFT-LIQUIDITY-TODAY-V1` | Nostro/crypto liquidity (orthogonal) |

---

## 15. Evidence outputs

| Path | Content |
|------|---------|
| `evidence/customer-visible-go-live/` | Go-live execution summary, M1 policy seal |
| `korenet_portal/visibility_settlements.json` | Portal SPENDABLE registry |
| `config/portal/beneficiary_bank_credits.json` | M1 reconciliation adjustments |
| `deployments/sovereign_evidence/emergency_payroll/EPR-RB-20260607211128-BCB3D24B/` | Orchestration + per-payment PayPacks |

**Audit:** Publish `PAYROLL_REALISE_COMPLETE` or `RUNBOOK_EXECUTION_REJECTED` to `korenet-infrastructure-errors` with `correlationId`.
