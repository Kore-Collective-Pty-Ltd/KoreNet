# Runbook: RB-CUSTOMER-VISIBLE-FULL-STACK-GO-LIVE-V1

**Risk:** CRITICAL  
**Runbook ID:** `RB-CUSTOMER-VISIBLE-FULL-STACK-GO-LIVE-V1`  
**Confirmation phrase (exact):** `CONFIRM RUNBOOK EXECUTION: RB-CUSTOMER-VISIBLE-FULL-STACK-GO-LIVE-V1`  
**Correlation alias:** `SOV-CUSTOMER-VISIBLE-GO-LIVE-V1`

End-to-end production go-live for the **customer-facing visible layer**: every settled payment must appear as **SPENDABLE** in portal, mobile, web, and beneficiary bank reconciliation views, with GL truth posted and M1/token policy explicitly sealed.

**Sovereign profile:** Omega777, Omega Ultra, Godmode, Eternal, LIFE, Genesis, Supreme Satoshi, Apex Sovereign Quantum Global Audit.

This runbook does **not** originate new settlement payments. It promotes already-settled truth through visibility, customer CBS, and audit layers.

---

## M1 vs KMIRROR vs coin - operator decision

| Layer | What supplies it | Customer / bank sees |
|-------|------------------|----------------------|
| **Settlement rail** | Nostro / GPI / RTGS settled truth | Bank credit (MT950 / correspondent) |
| **General ledger** | `POST /api/ledger/post`, `POST /api/posting/apply` | Treasury / vault subledger |
| **M1 (default)** | Customer ledger credits via `AVAILABLE_SPENDABLE` | Portal + app + **beneficiary bank spendable balance** |
| **KMIRROR** | KoreChain ecosystem mirror token (`0xcbEAF3BDe82155F56486Fb5a1072cb8baAf547cc`) | **Forbidden** as bank/customer spendable substitute |
| **Coin / token** | KoreChain ULL anchor only | Audit proof - **not** a substitute for M1 on fiat payroll |

**Hard rule:** Post **M1** to the bank and customer visible layer. **Never KMIRROR** in place of M1 for beneficiary bank credit or CBS spendable posting.

**Production payroll default (`m1SupplyMode: M1_LEDGER`):**

1. Settlement confirms fiat movement.
2. GL posts settled amount to treasury/vault accounts.
3. Customer layer posts **M1** = `availableM1` from beneficiary bank reconciliation.
4. Partial beneficiary bank credit **reduces** M1 (fiat already released at bank).
5. KMIRROR may exist on KoreChain for mirror/audit drift monitoring only - it does **not** satisfy payroll bank visibility.
6. On-chain coin mint runs only when `m1SupplyMode: COIN_BRIDGE` or `M1_PLUS_ULL_ANCHOR` and corridor policy requires it (still not KMIRROR).

---

## APO visibility pipeline

```
VISIBLE ? DEPENDABLE ? AVAILABLE ? SPENDABLE
```

| Phase | API / artifact | Purpose |
|-------|----------------|---------|
| Global lift | `POST /api/v1/visibility/global-lift-blanket` | Remove invisibility blanket fleet-wide |
| Portal promote | `POST /api/v1/visibility/promote-portal` | Mark settlements FULLY_VISIBLE + SPENDABLE |
| Customer CBS | `POST /api/v1/client-apps/update` | Post `AVAILABLE_SPENDABLE` to mobile/web/API |
| Registry | `korenet_portal/visibility_settlements.json` | Static portal fallback + ConfigMap source |
| Live API | `GET /api/v1/settlements` | Portal merge when API healthy |

---

## Prerequisites

1. **PNR GO-LIVE Armed** - `GET /api/v1/pnr/go-live/status` ? `state=Armed`, `killSwitchArmed=false`.
2. **LIFE ladder GREEN** (or `LIFE_ALLOW_AMBER=1` audit-only).
3. `LICK_HMAC_KEY` available for evidence sealing.
4. Emergency payroll evidence present if `promoteEmergencyPayroll=true`:
   - `artifacts/emergency_payroll/last-run.json` (232 employees, runbook `EPR-RB-20260607211128-BCB3D24B`).
5. Operator JWT or `KORENET_API_BEARER_TOKEN` for live API calls.

---

## Phase 0 - probe only (no mutation)

```bash
python Scripts/execute_customer_visible_full_stack_go_live_v1.py --phase0-only
```

Or LIFE probe directly:

```bash
python Scripts/probe_life_ladder_phase0.py
```

Exit code `0` = armed; `2` = blocked.

---

## Dry-run (default - evidence seal only)

```bash
python Scripts/execute_customer_visible_full_stack_go_live_v1.py \
  --correlation-id SOV-CUSTOMER-VISIBLE-GO-LIVE-V1 \
  --confirmation-phrase "CONFIRM RUNBOOK EXECUTION: RB-CUSTOMER-VISIBLE-FULL-STACK-GO-LIVE-V1" \
  --dry-run
```

Evidence: `evidence/customer-visible-go-live/`

---

## Live execution

Operator must type the **exact** confirmation phrase. *(mandatory: AGENTS.md
confirmation gate + PNR arming; role: authorized operator; resume automation:
never.)* PNR must be Armed.

```bash
python Scripts/execute_customer_visible_full_stack_go_live_v1.py \
  --correlation-id SOV-CUSTOMER-VISIBLE-GO-LIVE-V1 \
  --confirmation-phrase "CONFIRM RUNBOOK EXECUTION: RB-CUSTOMER-VISIBLE-FULL-STACK-GO-LIVE-V1" \
  --execute
```

Optional flags:

- `--refresh-portal-configmap` - recreate `portal-visibility-settlements` ConfigMap (kubectl required).
- `--post-client-apps` - per-settlement `client-apps/update` (vault mapping required; IBAN payroll may 400).

---

## MCP / fleet execution

- **Watchdog MCP:** `infra/mcp-watchdog/servers/runbook-mcp.js` - `runbooks.execute` with:
  - `runbookId`: `RB-CUSTOMER-VISIBLE-FULL-STACK-GO-LIVE-V1`
  - `confirmationPhrase`: `CONFIRM RUNBOOK EXECUTION: RB-CUSTOMER-VISIBLE-FULL-STACK-GO-LIVE-V1`
  - `parameters`: `{ "dryRun": false, "promoteEmergencyPayroll": true }`

PNR preflight in the production executor refuses execution when kill-switch is armed or PNR is unreachable (fail-closed per AGENTS.md).

---

## Manifest

`config/runbooks/rb-customer-visible-full-stack-go-live-v1.yaml`

---

## Evidence layout

```
evidence/customer-visible-go-live/
  life-ladder-probe/          (Phase 0, if subprocess ran)
  pnr-preflight-v1.json
  sovereign-stack-attestation-v1.json
  settlement-verification-v1.json
  beneficiary-bank-recon-v1.json
  gl-posting-gate-v1.json
  customer-layer-promotion-v1.json
  m1-token-policy-v1.json
  post-go-live-verification-v1.json
  run-summary-v1.json
```

---

## Related runbooks

| ID | When to run |
|----|-------------|
| `RB-PNR-GOLIVE-ARM-20260612` | Before this runbook if PNR not Armed |
| `RB-KORENET-GO-LIVE-PROD-001` | KORS 16-section fleet go-live (orthogonal) |
| `sovereign-liquidity-production-deploy-v1` | Multi-chain liquidity + SPENDABLE gates |
