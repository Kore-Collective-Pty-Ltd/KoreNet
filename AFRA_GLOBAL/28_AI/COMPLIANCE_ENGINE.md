# Compliance Engine

| Field | Value |
|---|---|
| **Title** | Compliance Engine — Gate Enforcement and Fail-Closed Behaviour |
| **Document ID** | AFRA-28-COMPLIANCE-ENGINE |
| **Version** | 1.0.0 |
| **Status** | DRAFT — pending Owner approval |
| **Purpose** | Document the controls that enforce the gate in software, and what happens when a control's state is unknown. |
| **Scope** | Automated compliance enforcement. Excludes regulatory strategy (`32_Compliance`) and legal opinion (`31_Legal`). |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 2.4, 2.5, 3, 5.2, App B |
| **Owner** | Chief Compliance Officer |
| **Assurance** | Audit Branch |
| **Generated** | 2026-09-07 |

---

## 1. PRINCIPLE — FAIL CLOSED

> Where a control's state is unknown, it is treated as **failed**.

This inverts the convenient default. A system that proceeds when it cannot confirm
a control is not "resilient" — it is a system whose controls are optional under
load, which is exactly when they matter.

---

## 2. THE FOUR ENFORCED GATES

### 2.1 Confirmation phrase

```
CONFIRM RUNBOOK EXECUTION: <runbookId>
```

Exact match. No fuzzy matching, no normalisation, no "close enough". A mismatch is
rejected and audited. No agent may self-issue the phrase.

### 2.2 PNR preflight

Execution is refused — even with a valid phrase — if:

| # | Condition | Rationale |
|---|---|---|
| 1 | GO-LIVE state ≠ `Armed` | Not authorised to act |
| 2 | Kill-switch armed | Owner has halted |
| 3 | PNR unreachable / non-2xx / malformed | State unknown → treat as failed |
| 4 | Preflight URL unset and not explicitly disabled | Unwired gate ≡ open gate |

Condition 4 is the one that gets lost in a refactor. A gate nobody wired is
indistinguishable from a gate nobody has, and the code must say so.

### 2.3 Evidence classification

Enforced at the tooling layer, not only in policy:

- `brand.chart()` raises `UnsourcedChartError` unless given a `Source` with
  publisher, series, vintage **and** licence.
- `Source.__post_init__` rejects partial provenance.
- `missing_data_panel()` renders absence as absence — never zero.

A chart is the easiest place in any document to introduce an unsourced figure. A
policy forbidding it is advisory; a function that refuses to render is not.

### 2.4 Prohibited assertions

Charter Appendix B lists ten assertions that require counterparty-issued evidence.
The engine blocks them at fact-check, before publication — not after.

| # | Blocked without evidence |
|---|---|
| 1 | Licensed, regulated or authorised status |
| 2 | Bank, custodian, exchange or insurer relationships |
| 3 | Government recognition or partnership |
| 4 | Audited financial statements |
| 5 | Specific balances, reserves or holdings |
| 6 | Achieved returns |
| 7 | Issued, accepted, confirmed or settled instruments |
| 8 | Financial return on membership |
| 9 | Sovereign, monetary or regulatory authority |
| 10 | A projection presented as fact |

---

## 3. ERROR ROUTING

| Category | Topic |
|---|---|
| Payment | `korenet-payment-errors` |
| Settlement | `korenet-settlement-errors` |
| Compliance | `korenet-compliance-errors` |
| Infrastructure | `korenet-infrastructure-errors` |
| Vault / auth | `korenet-vault-errors` |

Every caught error is logged as structured JSON **and** published with
`correlationId` and severity. Silent suppression is prohibited — a swallowed error
is an unrecorded control failure.

---

## 4. SHADOW-MODE BOUNDARY

`economic-brain-mcp` reasons about money and **cannot move it**. Any execution
attempt fails closed and records a policy violation to
`korenet-compliance-errors`.

The separation is at the server boundary, not in a conditional. A reasoning
service with no execution capability cannot be argued into executing.

---

## 5. WHAT THE ENGINE CANNOT DO

1. Grant an exception to the gate.
2. Reduce a control because it is inconvenient.
3. Mark a control "passed" on absent evidence.
4. Amend itself, the gate logic, or any agent's authority.
5. Suppress a violation.

Item 4 is why compliance logic sits under the same permanent gate as agent
manifests: a compliance engine that can amend its own rules is a suggestion.

---

## 6. AFRA GLOBAL APPLICATION

| Programme risk | Control |
|---|---|
| Unsourced atlas figure | §2.3 tooling refusal |
| Overclaiming in launch material | §2.4 Appendix B block |
| Distribution funded from corpus | Charter UBI-02, escalation duty |
| Country entry on partial assessment | CE-01..08, all eight, no waivers |
| Agent widening its own authority | §5.4, permanently gated |
| Unlicensed activity | CE-02, CE-03 absolute |

---

## DEPENDENCIES

| Dependency | Source |
|---|---|
| Gate authority | `AGENTS.md` |
| PNR preflight | `KoreOps.PNR.Module` |
| Chart enforcement | `../_tooling/brand.py` |
| Charter Articles 2.4, 2.5, 3, 5.2, App B | `00_Programme_Governance` |

## REFERENCES

1. [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md)
2. [Agent Architecture](AGENT_ARCHITECTURE.md) §4
3. `AGENTS.md` §"PNR Preflight Gate"
4. [Risk Engine](RISK_ENGINE.md)

## APPROVALS

| Role | Name | Status | Date |
|---|---|---|---|
| Programme Owner | Bryan Wayne Maiden | PENDING | — |
| Chief Compliance Officer | — | PENDING | — |
| Audit Branch | — | NOT YET CONSTITUTED | — |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-07 | Benjii Prime | Initial draft |

## CROSS REFERENCES

| Target | Relationship |
|---|---|
| [DECISION_ENGINE.md](DECISION_ENGINE.md) | Blocked by this engine |
| [AUTOMATION_ENGINE.md](AUTOMATION_ENGINE.md) | Gated by this engine |
| [../32_Compliance/README.md](../32_Compliance/README.md) | Regulatory strategy |
| [../30_Policies/README.md](../30_Policies/README.md) | Policy source |

## APPENDIX A — FAIL-CLOSED CASES

| Unknown state | Treated as | Not as |
|---|---|---|
| PNR unreachable | Not armed | Armed |
| Licence status unverified | Unlicensed | Licensed |
| Sanctions screening incomplete | Not cleared | Cleared |
| Evidence classification absent | `UNSET` | `VERIFIED` |
| Agent governance unresolvable | Fail closed, report | Proceed |
| Data freshness unknown | Stale | Current |

Every row is a case where the convenient assumption is the dangerous one.
