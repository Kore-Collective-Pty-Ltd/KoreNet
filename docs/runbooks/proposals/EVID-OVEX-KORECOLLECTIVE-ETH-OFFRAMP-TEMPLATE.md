# Compliance Evidence Pack — OVEX / Kore Collective ETH Off-Ramp

> **Status:** TEMPLATE — to be completed by Compliance during review.
> **Companion to:** [PROP-TREASURY-OVEX-KORECOLLECTIVE-ETH-OFFRAMP.md](./PROP-TREASURY-OVEX-KORECOLLECTIVE-ETH-OFFRAMP.md)
> **This document authorizes NOTHING and moves NO value.** It is the evidence
> container Compliance assembles so Treasury can make a dual-control decision.
> Do not attach secrets, private keys, or raw PII scans to this file — link to
> the controlled evidence store and reference by ID only.

---

## 0. Pack metadata

| Field | Value |
|---|---|
| Evidence pack ID | `EVID-OVEX-KORECOLLECTIVE-ETH-<yyyymmdd>-<seq>` |
| Proposal ID | `PROP-TREASURY-OVEX-KORECOLLECTIVE-ETH-OFFRAMP` |
| Target runbook | `RB-ETH-PRODUCTION-WITHDRAWAL-20260612` |
| Compliance officer | _(name — not the requesting operator)_ |
| Correlation ID | `<uuid-v4>` |
| Date opened | |
| Date completed | |
| Overall determination | ☐ Clear ☐ Clear-with-conditions ☐ Blocked |

---

## 1. Entity identity (KYC/KYB)

| Evidence item | Reference / store ID | Verified | Verifier | Date |
|---|---|---|---|---|
| Registered legal name | | ☐ | | |
| Registration number + jurisdiction | | ☐ | | |
| Certificate of incorporation | | ☐ | | |
| Registered address proof | | ☐ | | |
| Authorized signatory list | | ☐ | | |

**Notes:** _(free text — discrepancies, adverse findings)_

---

## 2. Beneficial ownership (UBO)

| Evidence item | Reference / store ID | Verified | Verifier | Date |
|---|---|---|---|---|
| UBO register (≥25% holders) | | ☐ | | |
| Ownership/control structure chart | | ☐ | | |
| PEP screening per UBO | | ☐ | | |
| Adverse-media screening per UBO | | ☐ | | |

**PEP result:** ☐ None ☐ PEP identified (attach EDD) 
**EDD reference (if applicable):**

---

## 3. VASP due diligence — OVEX

| Evidence item | Reference / store ID | Verified | Verifier | Date |
|---|---|---|---|---|
| FSCA / regulatory licensing status | | ☐ | | |
| AML program adequacy assessment | | ☐ | | |
| Travel-rule capability confirmed | | ☐ | | |
| Prior relationship / risk rating | | ☐ | | |

---

## 4. Account ownership at OVEX

| Evidence item | Reference / store ID | Verified | Verifier | Date |
|---|---|---|---|---|
| Proof account is owned by the confirmed entity | | ☐ | | |
| Account is corporate (not individual) — attested | | ☐ | | |
| Account reference / identifier | | ☐ | | |

**Attestation — not a personal/pass-through account:** ☐ Confirmed 

---

## 5. Sanctions screening

| List | Scope screened | Hit? | Reference | Verifier | Date |
|---|---|---|---|---|---|
| OFAC SDN (50% rule) | Entity + UBOs + address | ☐ Y ☐ N | | | |
| SA sanctions list | Entity + UBOs | ☐ Y ☐ N | | | |
| UN consolidated | Entity + UBOs | ☐ Y ☐ N | | | |
| EU consolidated | Entity + UBOs | ☐ Y ☐ N | | | |

**Any hit → BLOCK and escalate.** Disposition:

---

## 6. Destination address integrity

| Evidence item | Reference / store ID | Verified | Verifier | Date |
|---|---|---|---|---|
| OVEX-issued ETH deposit address (`0x…`) | | ☐ | | |
| Network confirmed = Ethereum mainnet | | ☐ | | |
| Address screened (chain-analytics) | | ☐ | | |
| **Control-test deposit** (small amount) confirmed received | | ☐ | | |
| Control-test on-chain tx hash | | ☐ | | |

> The full-value transfer MUST NOT proceed until the control-test deposit is
> confirmed received in the OVEX Kore Collective account.

---

## 7. Source of funds & business purpose

| Evidence item | Reference / store ID | Verified | Verifier | Date |
|---|---|---|---|---|
| Source of the KUSD being off-ramped | | ☐ | | |
| Written business purpose for disbursement | | ☐ | | |
| Board / authority approval (if required by threshold) | | ☐ | | |

---

## 8. Travel Rule

| Field | Value / reference |
|---|---|
| Originator VASP | KoreNet |
| Beneficiary VASP | OVEX |
| Data exchange method | |
| Data exchange completed | ☐ |
| Threshold applicable | |

---

## 9. Compliance determination

| Determination | Selected |
|---|---|
| Clear — proceed to Treasury dual-control | ☐ |
| Clear with conditions (list below) | ☐ |
| Blocked — do not proceed | ☐ |

**Conditions / rationale:**

| Role | Name | Signature | Date |
|---|---|---|---|
| Compliance officer | | | |
| Compliance reviewer (second pair of eyes) | | | |

*(mandatory: compliance determination with second-pair-of-eyes review —
screening dispositions are compliance authority, never auto-derived; role:
compliance officer + independent reviewer; resume automation: the screening
queries themselves may be automated, the determination may not.)*

---

## 10. Handoff to Treasury

On a **Clear** or **Clear-with-conditions** determination, this pack ID is
referenced in the sign-off block (section 7) of the proposal spec. Treasury
then applies dual-control and registers the allow-list amendment. A **Blocked**
determination publishes to `korenet-compliance-errors` with the correlation ID
and the failing check, and the proposal is closed unactioned.
