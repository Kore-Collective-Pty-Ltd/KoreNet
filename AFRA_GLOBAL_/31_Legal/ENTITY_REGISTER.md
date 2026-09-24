# Entity Register

| Field | Value |
|---|---|
| **Title** | Entity Register — Legal Entities, Evidence and Gaps |
| **Document ID** | AFRA-31-ENTITY-REGISTER |
| **Version** | 1.0.0 |
| **Status** | DRAFT — pending Owner approval |
| **Purpose** | Record every entity the programme relies on, the evidence held for it, and where that evidence is absent. |
| **Scope** | Legal entities and their standing. Excludes contracts (`CONTRACT_STANDARD.md`) and treaties (`06_Treaties`). |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 1, 2.4, 3.5 |
| **Owner** | The Jurist |
| **Assurance** | Programme Owner |
| **Generated** | 2026-09-07 |

---

## 1. PURPOSE OF THIS REGISTER

An entity register exists to answer one question for each entity: **can it
lawfully do what the programme needs it to do?**

That requires appropriate constitutive and authority evidence, including a registry
extract where applicable, and activity-specific legal review. Where evidence is
not supplied, this register records the gap rather than inferring existence,
nonexistence or capacity from an internal assertion.

---

## 2. REGISTER

### 2.1 Internally recorded entities

| Entity | Type | Evidence held | Classification |
|---|---|---|---|
| **Kore Collective Pty Ltd** | Private company | Registration number `2020/118214/07` recorded in `branding/kore_collective_branding.py` | `INTERNAL` — number recorded, registry extract not held |
| **AFRA** | Financial regulatory authority | Charter `AFRA-CHARTER-001`, 11 Jun 2026; name revision 7 Jul 2026 | `INTERNAL` — Kore-issued charter |
| **African Central Bank (ACB)** | Central bank | Charter recorded in AFRA governance chain | `INTERNAL` |
| **KoreNation** | Governance layer | Recorded as parent governance entity of the UAK | `INTERNAL` |
| **Kore Society Sovereign DAO Cooperative** | Constitutional authority | Recorded in the UAK charter | `INTERNAL` |

**No entity above is `VERIFIED`.** Every record is Kore-issued. Charter Article
3.3 forbids presenting `INTERNAL` as `VERIFIED`, however formally the document is
presented or signed.

### 2.2 Entities with open evidence gaps

| Entity | Claimed status | Gap | Consequence |
|---|---|---|---|
| **United African Kingdom** | Sovereign institution | **E1** — no constituting or recognition instrument present | Cannot be asserted as a recognised sovereign; institutions it constitutes inherit the gap |
| **Kingdom of the Philippine Islands** | Sovereignty / jurisdiction of NOMFC | **E2** — no constituting or recognition instrument present | Jurisdictional claims cannot be asserted |
| **NOMFC / The 4one7 Movement NPO** | Non-profit organisation | **E3** — no registration certificate present | **Capacity to contract is unconfirmed** |

### 2.3 On E3 specifically

E3 requires review because the cited internal repository records name NOMFC
as a party in vault and account arrangements. If the registration is not
confirmed, it is unclear whether those arrangements were entered into by an entity
with capacity to enter them.

A registration certificate is one required evidence item; it does not alone
resolve current standing, activity-specific capacity, authority or the validity
of existing arrangements. Counsel must assess those questions against the records.

---

## 3. WHAT THIS MEANS OPERATIONALLY

Until E1–E3 close, the programme:

| May | May not |
|---|---|
| Describe itself as designed | Describe itself as recognised |
| Publish its charters as its own instruments | Present them as conferring external legal standing |
| Assess contracting through Kore Collective Pty Ltd, after verifying identity, relevant capacity and signatory authority | Contract through an entity of unconfirmed capacity |
| State what its records say | State that a state or regulator has recognised it |

Charter L1 governs: **claimed status is not recognised status.**

---

## 4. CLOSING THE GAPS

| Gap | Required artefact | Holder | Status |
|---|---|---|---|
| E1 | UAK constituting instrument, or recognition by a recognised state | Programme Owner | Not produced |
| E2 | Kingdom of the Philippine Islands constituting or recognition instrument | Programme Owner | Not produced |
| E3 | NOMFC / 4one7 Movement NPO registration certificate | Programme Owner | Not produced |
| — | Kore Collective Pty Ltd CIPC registry extract | Company Secretary | Not produced |

"Not produced" means not supplied for verification in this register, not that the
document or entity does not exist. Evidence must be authenticated and its legal
scope assessed; no gap is closed by assertion or a document title alone.

---

## 5. REGISTER RULES

1. Every entity the programme relies on appears here.
2. Evidence is classified per Charter Article 3.3. `INTERNAL` is never upgraded by
   repetition, formatting or signature.
3. An entity with unconfirmed capacity is not used as a contracting party.
4. Registry extracts are re-verified annually; a stale extract is insufficient for
   current reliance (RISK-07), not evidence that the entity ceased to exist.
5. Where records conflict, the conflict is recorded as `DISPUTED`, not resolved.

---

## DEPENDENCIES

| Dependency | Source |
|---|---|
| Entity definitions | Charter Article 1 |
| Evidence gaps | Charter Article 3.5 |
| Legal limits L1–L5 | Charter Article 2.4 |
| Graph representation | [../28_AI/KNOWLEDGE_GRAPH.md](../28_AI/KNOWLEDGE_GRAPH.md) §5 |

## REFERENCES

1. [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md)
2. `AFRA.Module/wwwroot/about.html` — AFRA, UAK, ACB governance chain
3. `kcsa_treasury_bank_verification_ledger.md` — NOMFC entity and jurisdiction
4. [../30_Policies/RISK_REGISTER.md](../30_Policies/RISK_REGISTER.md) R-21, R-22

Source scope: §2 records are `INTERNAL`, attributed to the repository sources
identified here and in the Charter; their external legal effect is not verified.
This register is not an exhaustive search of registries, counterparties or counsel
records. Missing supplied evidence establishes neither absence nor presence of an
entity, licence, assets, funds, people, counsel or contractual relationships.

## APPROVALS

| Role | Name | Status | Date |
|---|---|---|---|
| Programme Owner | Bryan Wayne Maiden | PENDING | — |
| The Jurist | — | NOT YET REQUESTED | — |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-07 | Benjii Prime | Initial register; E1–E3 recorded as open |

## CROSS REFERENCES

| Target | Relationship |
|---|---|
| [../28_AI/KNOWLEDGE_GRAPH.md](../28_AI/KNOWLEDGE_GRAPH.md) | Renders these entities and gaps |
| [../01_Founding_Documents/README.md](../01_Founding_Documents/README.md) | Founding instruments |
| [../06_Treaties/README.md](../06_Treaties/README.md) | Requires capacity to execute |
| [../30_Policies/RISK_REGISTER.md](../30_Policies/RISK_REGISTER.md) | R-21 to R-24 |

## APPENDIX A — WHY A KORE-ISSUED CHARTER IS `INTERNAL`

A charter the programme wrote about itself is evidence that the programme wrote
it. It is not evidence that anyone else accepts it.

This is not a criticism of the charters — organisations legitimately constitute
themselves by internal instrument. It becomes a defect only when the internal
instrument is presented externally as though recognition had been verified when it has not.
Keeping the classification honest here is what allows the documents to be used
confidently everywhere they *are* sufficient.
