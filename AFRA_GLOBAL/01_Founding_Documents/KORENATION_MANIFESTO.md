# KORENATION MANIFESTO

| Field | Value |
|---|---|
| **Title** | KoreNation Manifesto |
| **Document ID** | AFRA-01-KORENATION_MANIFESTO |
| **Version** | 1.0.0 |
| **Status** | DRAFT |
| **Purpose** | State what KoreNation is, the role it plays as the governance and identity layer above KoreNet, and the identity system AFRA Global operates under. |
| **Scope** | KoreNation's identity, governance role and brand authority as they bear on AFRA Global. Does not restate KoreNet's technical architecture. |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 1.1, 2.4, 3, 9.2 |
| **Owner** | Programme Owner |
| **Assurance** | The Jurist |
| **Date** | 2026-09-07 |

---

## 1. WHAT KORENATION IS

KoreNation is the **sovereign identity, governance, citizenship, jurisdiction and
compliance-signalling layer** of the Kore ecosystem.

It sits above KoreNet. KoreNet moves value — payments, settlement, orchestration,
state. KoreNation provides the constitutional and identity context within which
that movement is authorised, attributed and audited.

**Evidence classification: `INTERNAL`.** Sourced from
[`.copilot/.github/copilot-instructions.md`](../../.copilot/.github/copilot-instructions.md) §1
and the governance chain recorded at
[`AFRA.Module/wwwroot/about.html`](../../AFRA.Module/wwwroot/about.html).

---

## 2. THE LAYERING

```mermaid
flowchart TD
    KN["KoreNation<br/>identity · governance · jurisdiction"]
    KNET["KoreNet<br/>value movement · settlement · orchestration"]
    BP["Benjii Prime<br/>orchestration control plane"]
    SURF["Client surfaces<br/>VS Code · Windows · Android · operator tooling"]
    KN --> KNET
    KNET --> BP
    BP --> SURF
```

The direction matters. Identity and governance constrain value movement, not the
other way round. A system where the payment layer can authorise itself has no
governance layer — it has a governance decoration.

---

## 3. WHAT THIS MEANS FOR AFRA GLOBAL

AFRA Global operates **under KoreNation governance** and applies the
**KoreNation identity system**. Concretely:

| Aspect | Position |
|---|---|
| Governance | KoreNation is the recorded parent governance entity of the United African Kingdom, under which AFRA is constituted |
| Identity | Participants, agents and institutions are identified through KoreNation identity primitives |
| Brand | The KoreNation visual system is the programme's brand system (§5) |
| Audit | Actions are attributable, correlation-linked and replay-safe |
| Constraint | KoreNation confers **no** power AFRA Global does not otherwise hold (§6) |

---

## 4. THE PRINCIPLES

These are the operating principles KoreNation contributes to AFRA Global. They
are drawn from the ecosystem doctrine already binding in this repository, not
invented for this document.

### 4.1 Attributable

Every meaningful action has an actor. Anonymous authority does not exist.

### 4.2 Auditable

Every meaningful action leaves a record that a third party can inspect. A record
that only the actor can read is not an audit trail.

### 4.3 Fail-closed

Where the state of a control is unknown, it is treated as failed. Systems stop
rather than proceed on an assumption.

### 4.4 Replay-safe

Actions can be reconstructed from the record. An event stream that cannot be
replayed cannot be audited.

### 4.5 Revokable

Every grant of authority can be withdrawn. Authority that cannot be revoked is
not delegated — it is surrendered.

### 4.6 No invisible side effects

Nothing important happens without being visible. Silent success is as much a
defect as silent failure.

### 4.7 No approval-free irreversible change

Anything that cannot be undone requires explicit approval before it happens, not
explanation afterwards.

---

## 5. THE IDENTITY SYSTEM

AFRA Global applies the **KoreNation visual identity**. The palette below is
sourced from the live AFRA surface
([`AFRA.Module/wwwroot/css/site.css`](../../AFRA.Module/wwwroot/css/site.css)) —
it is the deployed system, not a proposal.

| Token | Value | Role |
|---|---|---|
| `ink` | `#16201c` | Primary text |
| `forest` | `#163f34` | Primary brand |
| `forest-deep` | `#0c2c25` | Depth, headers |
| `copper` | `#b85c38` | Accent |
| `gold` | `#cda349` | Emphasis, crest |
| `paper` | `#f4f1e9` | Background |
| `paper-deep` | `#e9e4d8` | Secondary background |
| `white` | `#fffdf8` | Surface |
| `muted` | `#66716b` | Secondary text |
| `line` | `#cfc9bc` | Rules, dividers |

**Marks.** The KoreNation crest is referenced by the live AFRA surface at
`/images/korenation-crest.png`. Full mark specification, clear space, minimum
sizes and misuse rules belong to
[`20_Brand/KORENATION_BRAND_GUIDE.md`](../20_Brand/README.md); this manifesto
establishes the authority, not the specification.

**Binding constraint.** Under Charter `BR-04` and `BR-06`, the identity system
may never be used to imply endorsement, recognition or a relationship that does
not exist, and no third-party mark may be placed alongside it without written
permission.

---

## 6. WHAT KORENATION DOES NOT CONFER

This section exists because identity systems are routinely mistaken for
authority.

KoreNation governance does **not** confer on AFRA Global:

1. Statehood, sovereignty, or any attribute of either.
2. Regulatory, supervisory or licensing authority over third parties.
3. Central-banking powers, currency issuance or deposit-taking rights.
4. Any licence, registration or permission from any national authority.
5. Standing to act outside the law of any country in which it operates.

**Being governed is not the same as being authorised.** KoreNation determines who
within the ecosystem may do what. It has no power to grant permissions that only
a national authority can grant. Charter L1 and S6 apply without exception.

---

## 7. CITIZENSHIP AND MEMBERSHIP

KoreNation's citizenship layer and AFRA Global's membership are **distinct**.

| | KoreNation citizenship | AFRA Global membership |
|---|---|---|
| Grants | Ecosystem identity and standing | Access to programme benefits |
| Cost | — | Free (`MEM-01`, `P3`) |
| Financial interest | None | None (`MEM-07`) |
| Replaces national citizenship | **No** | **No** |
| Transferable | No | No |

Neither substitutes for, competes with, or affects any person's national
citizenship or legal status. Any document suggesting otherwise is defective under
Charter `S2`.

`MEM-07` matters legally: if membership conferred a financial return, it would
likely constitute a security in most jurisdictions and trigger securities
regulation. Membership and investment are kept strictly separate for that reason.

---

## 8. THE COMMITMENT

Under KoreNation governance, AFRA Global commits that:

- every action taken in the programme's name is attributable to an actor;
- every material decision is recorded with its rationale;
- every irreversible action is approved before, not explained after;
- every grant of authority can be revoked;
- when a control's state is unknown, the programme stops.

---

## 9. DEPENDENCIES

| Dependency | Status |
|---|---|
| [FOUNDERS_CHARTER.md](FOUNDERS_CHARTER.md) | Draft |
| [`20_Brand`](../20_Brand/README.md) — full brand guide | Not authored |
| KoreNation identity primitives | Live in the Kore ecosystem |
| UAK governance chain | `INTERNAL` — gap E1 open |

## 10. REFERENCES

| Reference | Type |
|---|---|
| [`.copilot/.github/copilot-instructions.md`](../../.copilot/.github/copilot-instructions.md) §1, §2 | Source of §1, §2, §4 |
| [`AFRA.Module/wwwroot/about.html`](../../AFRA.Module/wwwroot/about.html) | Source of governance chain |
| [`AFRA.Module/wwwroot/css/site.css`](../../AFRA.Module/wwwroot/css/site.css) | Source of §5 palette |
| Charter of Assumptions, Articles 1.1, 9.2 | Superior instrument |

## 11. APPROVALS

| Role | Status |
|---|---|
| Programme Owner | PENDING |
| Brand Director | NOT APPOINTED |
| The Jurist | NOT REQUESTED |

## 12. REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-07 | Benjii Prime | Initial draft. Palette sourced from live AFRA surface; §6 non-conferral and §7 citizenship separation established. |

## 13. CROSS REFERENCES

| Document | Relationship |
|---|---|
| [FOUNDERS_CHARTER.md](FOUNDERS_CHARTER.md) | Governing instrument |
| [AFRA_FOUNDATION_DOCUMENT.md](AFRA_FOUNDATION_DOCUMENT.md) | Sister institution context |
| [UNITED_AFRICAN_KINGDOM_ROLE.md](UNITED_AFRICAN_KINGDOM_ROLE.md) | Governance chain |
| [`20_Brand`](../20_Brand/README.md) | Implements §5 |
| [`28_AI`](../28_AI/README.md) | Implements §4 in the agent fleet |

---

## APPENDIX A — PRINCIPLES TO CONTROLS

| Principle | Control | Where enforced |
|---|---|---|
| Attributable | Correlation ID on every action | `AGENTS.md`; [`28_AI`](../28_AI/README.md) |
| Auditable | Structured event record | [`34_Data`](../34_Data/README.md) |
| Fail-closed | Unknown state treated as failed | Charter `RISK-07` |
| Replay-safe | Event lineage | [`34_Data`](../34_Data/README.md) |
| Revokable | Authority grants time-bound and withdrawable | [`09_Governance`](../09_Governance/README.md) |
| No invisible side effects | Every action emits an event | [`28_AI`](../28_AI/README.md) |
| No approval-free irreversible change | Confirmation phrase + PNR preflight | `AGENTS.md` |

## APPENDIX B — GOVERNANCE CHAIN AS RECORDED

| Level | Entity | Evidence |
|---|---|---|
| 1 | KoreNation + Kore Society Sovereign DAO Cooperative | `INTERNAL` |
| 2 | United African Kingdom | `INTERNAL` — gap E1 |
| 3 | AFRA + African Central Bank | `INTERNAL` |

Recorded as it appears in the repository. Not independently verified.
