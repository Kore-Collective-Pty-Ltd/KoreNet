# Benjii Mass

| Field | Value |
|---|---|
| **Title** | Benjii Mass (MASS) — Multi-Agent Surveillance System |
| **Document ID** | AFRA-28-BENJII-MASS |
| **Version** | 1.0.0 |
| **Status** | DRAFT — pending Owner approval |
| **Purpose** | Document the fleet observation and correlation function, and why it holds no decision authority. |
| **Scope** | MASS's role, inputs, outputs and limits. Excludes orchestration ([BENJII_PRIME.md](BENJII_PRIME.md)). |
| **Inherits** | [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) — Articles 1.6, 2.5, 3 |
| **Owner** | Chief Technology Officer |
| **Assurance** | Programme Owner |
| **Generated** | 2026-09-07 |

---

## 1. IDENTITY

| Attribute | Value |
|---|---|
| Name | MASS — Multi-Agent Surveillance System |
| Also known as | Benjii Mass |
| Manifest | `.github/agents/mass.agent.md` |
| Version | v777 |
| Sovereignty tier | quantum-sovereign |

**Function.** Aggregates analytics across the agent fleet, correlates intelligence
from every agent, and produces predictive insight and unified situational
awareness.

---

## 2. THE SEPARATION THAT DEFINES IT

| | Benjii Prime | Benjii Mass |
|---|---|---|
| Function | Decide and arm | **Observe and correlate** |
| Arming authority | Yes (gated) | **None** |
| Financial execution | None (gated proposals) | **None** |
| Output | Decisions, proposals | **Advisory awareness** |
| Anchors to KoreChain | Yes | **No** |

MASS **observes**; Prime **decides**. MASS's outputs are advisory inputs to Prime
and carry no authority of their own.

### 2.1 Why the loop stays open

Prime does not feed MASS its conclusions. If it did, MASS would correlate the
decider's own prior view back to the decider as independent evidence — a closed
loop that manufactures false confirmation.

MASS reads the fleet. It does not read Prime's reasoning. That asymmetry is the
entire value of having a separate observer, and it is the thing most likely to be
eroded by a well-meaning "let's give MASS more context" change.

---

## 3. INPUTS

| Source | Content | Classification |
|---|---|---|
| `korenet_getAgentHeartbeats` | Per-agent liveness and heartbeat age | `INTERNAL` |
| `korenet_getFleetTopology` | Fleet registry and topic routing | `INTERNAL` |
| `eventbus_peek` / `receive` | Error, decision and campaign events | `INTERNAL` |
| `presence_snapshot` | Attention, environment, situational state | `INTERNAL` |
| `korenet_getExceptionSummary` | Exception queue | `INTERNAL` |
| `korenet_getSlaStatus` | SLA compliance | `INTERNAL` |
| `github_listWorkflowRuns` | Build and deployment signal | `INTERNAL` |

Everything MASS consumes is `INTERNAL` — the programme's own records. MASS
therefore **cannot** produce a `VERIFIED` finding, and its outputs are attributed
as observation, never as independently evidenced fact (Charter 3.3).

---

## 4. OUTPUTS

| Output | Nature | Binds |
|---|---|---|
| Fleet situational snapshot | Correlated liveness and health | Nothing |
| Anomaly correlation | Cross-agent pattern signal | Nothing |
| Predictive insight | Forecast, labelled `ASSUMPTION` | Nothing |
| Escalation signal | Routed to EventBus and Prime | Nothing |

Every output carries `correlationId`, its input set, and its evidence
classification. An output whose inputs cannot be enumerated is not published.

### 4.1 Escalation duty

MASS **must** escalate immediately, without waiting for a cycle, on:

- EventBus silence where events are expected;
- heartbeat staleness beyond threshold across multiple agents;
- a CRITICAL error flood on `korenet-payment-errors` or
  `korenet-settlement-errors`;
- reconciliation mismatch signal;
- any agent reporting it cannot resolve its governance.

The last one matters most. An agent that fails closed on governance is safe; an
agent that fails closed *silently* looks identical to a healthy one from the
outside. MASS is the function that notices.

---

## 5. LIMITS

MASS **may not**:

1. Decide anything.
2. Arm anything.
3. Execute an irreversible or financial action.
4. Direct another agent.
5. Amend governance, manifests or gate logic.
6. Present `INTERNAL` correlation as `VERIFIED` evidence.
7. Suppress an anomaly because it is probably benign.

Item 7 is a real risk for a correlation engine. A system that filters weak signals
to reduce noise will, given time, filter the weak signal that mattered. MASS
reports; humans and Prime triage.

---

## 6. ROLE IN AFRA GLOBAL

| Programme need | MASS contribution |
|---|---|
| Delivery telemetry | Correlated operational picture |
| Q.U.E.S.T. diagnostics | Silence and staleness detection |
| Audit support | Independent observation stream |
| Dashboards (`35_Dashboards`) | Freshness and completeness signal |
| Incident detection (`29_Operations`) | Cross-domain anomaly correlation |

MASS feeds the Audit Branch as well as Prime. An observation stream that reached
only the decider would be of limited assurance value.

---

## DEPENDENCIES

| Dependency | Source |
|---|---|
| Agent authority | `AGENTS.md` — **superior instrument** |
| Manifest | `.github/agents/mass.agent.md` |
| Fleet topology and heartbeats | `korenet-fleet-topology-mcp` |
| Presence | `presence-mcp` |
| Charter Articles 1.6, 2.5, 3 | `00_Programme_Governance` |

## REFERENCES

1. `AGENTS.md` — fleet table and tool access
2. [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md)
3. [Benjii Prime](BENJII_PRIME.md)
4. [Agent Architecture](AGENT_ARCHITECTURE.md)

## APPROVALS

| Role | Name | Status | Date |
|---|---|---|---|
| Programme Owner | Bryan Wayne Maiden | PENDING | — |
| Chief Technology Officer | — | PENDING | — |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-07 | Benjii Prime | Initial draft; Owner confirmed Benjii Mass denotes MASS |

## CROSS REFERENCES

| Target | Relationship |
|---|---|
| [BENJII_PRIME.md](BENJII_PRIME.md) | Decision counterpart |
| [RISK_ENGINE.md](RISK_ENGINE.md) | Consumes MASS anomaly signal |
| [PERFORMANCE_ENGINE.md](PERFORMANCE_ENGINE.md) | Consumes MASS telemetry |
| [../35_Dashboards/README.md](../35_Dashboards/README.md) | Renders MASS output |

## APPENDIX A — WHY OBSERVATION IS SEPARATED FROM DECISION

A decider that also assesses its own decisions has no external check. The
separation costs coordination overhead and buys the only thing that makes
autonomous orchestration acceptable: an independent account of what actually
happened.

If MASS were ever given decision authority, the fleet would have a single actor
that acts, observes its own action, and reports on it. That is the structure
Charter Article 2.5 exists to forbid, and it would be no more acceptable in
software than in a finance department.
