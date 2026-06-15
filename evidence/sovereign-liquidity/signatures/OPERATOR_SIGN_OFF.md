# Operator Sign-Off — Sovereign Multi-Chain Liquidity

**Document ID:** SL-SIGN-OPERATOR-v1  
**Policy version:** 1.0.0  
**Playbook:** `docs/treasury/sovereign-liquidity/APPROVAL_PLAYBOOK.md`  
**Governance model:** 2-of-3 multisig (Operator role)  
**Status:** Pending human signature  

---

## Document control

| Field | Value |
| --- | --- |
| Correlation ID | |
| Approval window | |
| Pack preflight ref | `sl-preflight-20260613-482917` |
| Effective upon | All Operator checkpoints below signed + required co-signatures |

---

## Role attestation

I hold the **Operator** role for sovereign multi-chain liquidity governance. I confirm:

- Technical readiness, deployment integrity, bridge and pool configuration authority
- I will not allocate treasury assets without Treasurer co-sign
- I will not override policy without Commander escalation
- I have reviewed RUNBOOK, SYSTEM_OVERVIEW, TREASURY_DASHBOARD_SPEC, and PREFLIGHT_REPORT

| Field | Value |
| --- | --- |
| Signer name | |
| Signer ID | |
| Organisation | |
| Date / time (UTC) | |
| Signature | |

---

## Phase A — Pre-deployment approval

**Minimum phase quorum:** Commander + Operator

| Checkpoint | Evidence artifact | Artifact SHA-256 | Reviewed | Sign (date) | Notes |
| --- | --- | --- | --- | --- | --- |
| A4 | `bridge-escrow-design-v1.pdf` | | Yes / No | | |
| A7 | `TREASURY_DASHBOARD_SPEC.md` baseline | | Yes / No | | |
| A8 | `multisig-roster-v1.json` + ceremony log | | Yes / No | | *(joint with Commander)* |

### Phase A dependency validation (Operator attestation)

| Dependency | Validated | Notes |
| --- | --- | --- |
| Vault VII attestation path documented | Yes / No | |
| Vault VIII attestation path documented | Yes / No | |
| Vault IX segregation policy documented | Yes / No | |
| Vault X escrow release conditions | Yes / No | |
| PNR / kill-switch fail-closed confirmed | Yes / No | |

### Phase A risk gates (Operator review)

| Gate | Green | BLOCK | Notes |
| --- | --- | --- | --- |
| RG-A3 Key ceremony | | | |

**Phase A Operator completion:** All rows signed | Date: ___________

---

## Phase B — Contract authorisation

**Minimum phase quorum:** Operator + Treasurer

| Checkpoint | Evidence artifact | Artifact SHA-256 | Reviewed | Sign (date) | Notes |
| --- | --- | --- | --- | --- | --- |
| B1 | `contract-manifest-v1.json` | | Yes / No | | |
| B2 | `/evidence/contracts/verification/` | | Yes / No | | |
| B3 | `/evidence/contracts/deployment/` | | Yes / No | | |
| B7 | `admin-key-audit-v1.json` | | Yes / No | | |

### Phase B dependency validation

| Dependency | Validated | Notes |
| --- | --- | --- |
| Address parity manifest vs verification | Yes / No | |
| Timelock policy documented | Yes / No | |
| Upgrade / pause owner = multisig | Yes / No | |
| Oracle feeds and staleness caps | Yes / No | |
| Chain observers configured | Yes / No | |

### Phase B risk gates

| Gate | Green | BLOCK / HOLD | Notes |
| --- | --- | --- | --- |
| RG-B1 Verification 100% | | | |
| RG-B2 No EOA admin on spend paths | | | |
| RG-B3 Escrow binding | | | |
| RG-B5 Testnet parity (if required) | | | |

**Phase B Operator completion:** All rows signed | Date: ___________

---

## Phase C — Liquidity authorisation

**Operator attestation only** (no direct Operator checkpoints; technical readiness for seed)

| Item | Confirmed | Notes |
| --- | --- | --- |
| Pool contracts match authorised manifest | Yes / No | |
| Pool initialization state ready for seed | Yes / No | |
| `bridgeActive = false` verified | Yes / No | |
| On-chain indexer / observer ready | Yes / No | |

**Phase C Operator attestation:** Signed | Date: ___________

---

## Phase D — Bridge activation

**Minimum phase quorum:** Commander + Operator

| Checkpoint | Evidence artifact | Artifact SHA-256 | Reviewed | Sign (date) | Notes |
| --- | --- | --- | --- | --- | --- |
| D3 | `confirmation-policy-v1.json` | | Yes / No | | |
| D4 | `bridge-params-v1.json` | | Yes / No | | |
| D5 | `observer-attestation-v1.json` | | Yes / No | | |
| D6 | `/evidence/bridges/dry-run-v1/` | | Yes / No | | |

### Phase D dependency validation

| Dependency | Validated | Notes |
| --- | --- | --- |
| Phase C pools AVAILABLE | Yes / No | |
| Observers BTC / ETH at policy depth | Yes / No | |
| PNR preflight reachable | Yes / No | |
| Kill-switch test fail-closed | Yes / No | |

### Phase D risk gates

| Gate | Green | HOLD / BLOCK | Notes |
| --- | --- | --- | --- |
| RG-D2 Escrow solvency | | | |
| RG-D4 Oracle staleness | | | |
| RG-D5 Reorg policy | | | |

**Phase D Operator completion:** All rows signed | Date: ___________

---

## Phase E — Go-live sign-off

| Checkpoint | Evidence artifact | Artifact SHA-256 | Reviewed | Sign (date) | Notes |
| --- | --- | --- | --- | --- | --- |
| E2 | Dashboard VISIBLE / AVAILABLE / SPENDABLE states | | Yes / No | | Screenshot hash: |
| E3 | `exchange-health-v1.json` (Kraken, Bybit read-only) | | Yes / No | | |

### Operator technical exit criteria

| Criterion | Pass | Fail | Notes |
| --- | --- | --- | --- |
| Dashboard SLA freshness within spec | | | |
| Exchange health poll operational | | | |
| No open CRITICAL infrastructure alerts | | | |
| Evidence export (V-AUDIT) functional | | | |

**Phase E Operator completion:** All rows signed | Date: ___________

---

## Preflight runbook attestation

**Runbook ID:** `sovereign-liquidity-preflight-v1`

| Item | Attested |
| --- | --- |
| Read-only preflight PASS reviewed | Yes / No |
| Evidence scaffold at `evidence/sovereign-liquidity/` validated | Yes / No |
| No executable fund-movement scripts introduced in pack | Yes / No |

| Field | Value |
| --- | --- |
| Operator name | |
| Signature | |
| Date / time (UTC) | |

---

## Filing instructions

1. Store signed copy at `evidence/sovereign-liquidity/signatures/OPERATOR_SIGN_OFF.md`.
2. File per-checkpoint JSON in `signatures/phase-a/` through `phase-e/` (e.g. `A4-operator-approval.json`).
3. Attach dashboard screenshot hash reference on E2 row or separate evidence file.

**Related forms:** [COMMANDER_SIGN_OFF.md](COMMANDER_SIGN_OFF.md) | [TREASURER_SIGN_OFF.md](TREASURER_SIGN_OFF.md)
