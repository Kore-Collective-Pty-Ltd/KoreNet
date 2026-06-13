# Commander Sign-Off — Sovereign Multi-Chain Liquidity

**Document ID:** SL-SIGN-COMMANDER-v1  
**Policy version:** 1.0.0  
**Playbook:** `docs/treasury/sovereign-liquidity/APPROVAL_PLAYBOOK.md`  
**Governance model:** 2-of-3 multisig (Commander role)  
**Status:** Pending human signature  

---

## Document control

| Field | Value |
| --- | --- |
| Correlation ID | |
| Approval window | |
| Pack preflight ref | `sl-preflight-20260613-482917` |
| Effective upon | All Commander checkpoints below signed + required co-signatures on shared checkpoints |

---

## Role attestation

I hold the **Commander** role for sovereign multi-chain liquidity governance. I confirm:

- Strategic authority over corridors, go-live arming, and kill-switch posture
- I will not unilaterally seed liquidity or execute operational deployment without required co-signers
- I have reviewed SYSTEM_OVERVIEW, APPROVAL_PLAYBOOK, DELEGATED_AUTHORITY_ALIGNMENT, and PREFLIGHT_REPORT

| Field | Value |
| --- | --- |
| Signer name | |
| Signer ID | |
| Organisation | |
| Date / time (UTC) | |
| Signature | |

---

## Phase A — Pre-deployment approval

**Minimum phase quorum:** Commander + Operator (distinct roles)

| Checkpoint | Evidence artifact | Artifact SHA-256 | Reviewed | Sign (date) | Notes |
| --- | --- | --- | --- | --- | --- |
| A1 | `vault-charter-vii-x.pdf` | | Yes / No | | |
| A2 | `corridor-register-v1.json` | | Yes / No | | |
| A6 | `AUDIT_EVIDENCE_PACK.md` baseline | | Yes / No | | |
| A8 | `multisig-roster-v1.json` + ceremony log | | Yes / No | | *(joint with Operator)* |

### Phase A risk gates (Commander review)

| Gate | Green | HOLD | Notes |
| --- | --- | --- | --- |
| RG-A1 Exposure envelope | | | |
| RG-A4 Insurance / custody | | | |
| RG-A5 Single-venue concentration | | | |

**Phase A Commander completion:** All rows signed | Date: ___________

---

## Phase B — Contract authorisation

**Commander checkpoints only** (phase quorum: Operator + Treasurer)

| Checkpoint | Evidence artifact | Artifact SHA-256 | Reviewed | Sign (date) | Notes |
| --- | --- | --- | --- | --- | --- |
| B6 | `bridge-escrow-binding-v1.json` | | Yes / No | | |
| B8 | `contract-review-v1.pdf` | | Yes / No | | |

**Phase B Commander completion:** All rows signed | Date: ___________

---

## Phase C — Liquidity authorisation

**Minimum phase quorum:** Treasurer + Commander

| Checkpoint | Evidence artifact | Artifact SHA-256 | Reviewed | Sign (date) | Notes |
| --- | --- | --- | --- | --- | --- |
| C6 | `pool-risk-params-v1.json` | | Yes / No | | |
| C7 | `exchange-envelope-v1.json` (cross-ref) | | Yes / No | | |

**Phase C Commander completion:** All rows signed | Date: ___________

---

## Phase D — Bridge activation

**Minimum phase quorum:** Commander + Operator

| Checkpoint | Evidence artifact | Artifact SHA-256 | Reviewed | Sign (date) | Notes |
| --- | --- | --- | --- | --- | --- |
| D1 | `/evidence/bridges/corridor-register-v1.json` | | Yes / No | | |
| D7 | `bridge-failure-playbook-v1.pdf` | | Yes / No | | |

### Phase D risk gates (Commander awareness)

| Gate | Green | HOLD / BLOCK | Notes |
| --- | --- | --- | --- |
| RG-D1 In-flight cap | | | |
| RG-D3 Corridor pause | | | |

**Phase D Commander completion:** All rows signed | Date: ___________

---

## Phase E — Go-live sign-off

**Minimum phase quorum:** Commander + Treasurer  
**SPENDABLE arming:** Requires E7 with Commander + Treasurer (distinct roles)

| Checkpoint | Evidence artifact | Artifact SHA-256 | Reviewed | Sign (date) | Notes |
| --- | --- | --- | --- | --- | --- |
| E1 | Full `/evidence/` tree per audit pack | | Yes / No | | |
| E4 | `escalation-roster-v1.json` | | Yes / No | | |
| E5 | `compliance-go-live-v1.pdf` | | Yes / No | | |
| E7 | `go-live-arming-v1.json` | | Yes / No | | *(joint with Treasurer)* |

### Go-live risk gates (RG-E1–E5)

| Gate | Green | FAIL | Notes |
| --- | --- | --- | --- |
| RG-E1 Phases A–D complete | | | |
| RG-E2 No critical alerts | | | |
| RG-E3 Audit manifest published | | | |
| RG-E4 E7 multisig (Cmd + Treas) | | | |
| RG-E5 Exchange caps | | | |

**Phase E Commander completion:** All rows signed | Date: ___________

---

## SPENDABLE authorisation statement

I authorise production **SPENDABLE** state only when:

1. All Commander checkpoints A1–E7 are signed
2. Required co-signatures from Operator and Treasurer are filed
3. APPROVAL_PLAYBOOK §9.2 conditions 1–9 are satisfied
4. PNR `state = Armed` and `killSwitchArmed = false`

| Authorise SPENDABLE | Yes / No |
| --- | --- |
| If No, reason / HOLD code | |

| Field | Value |
| --- | --- |
| Commander name | |
| Commander signature | |
| Date / time (UTC) | |
| Multisig tx ref (E7) | |

---

## De-arm / HOLD authority

I acknowledge authority to order de-arm (`bridgeActive = false`) with Treasurer co-sign per APPROVAL_PLAYBOOK §9.3.

| Field | Value |
| --- | --- |
| Acknowledged | Yes / No |
| Signature | |
| Date | |

---

## Filing instructions

1. Complete this form; store signed copy at `evidence/sovereign-liquidity/signatures/COMMANDER_SIGN_OFF.md` (or PDF export with same basename).
2. File per-checkpoint JSON records in `signatures/phase-a/` through `phase-e/` using naming `A1-commander-approval.json`, etc.
3. Do not file PII or secrets on this form.

**Related forms:** [OPERATOR_SIGN_OFF.md](OPERATOR_SIGN_OFF.md) | [TREASURER_SIGN_OFF.md](TREASURER_SIGN_OFF.md)
