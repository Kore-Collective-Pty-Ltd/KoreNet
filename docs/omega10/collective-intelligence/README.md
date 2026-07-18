# KoreNet Omega 10 — Cross-Agent Collective Intelligence (CCI)

> Upgrade #6 of the KoreNet Omega 10 program. A read-only, propose-only fleet
> cognition layer that turns the distributed observations, votes, and
> capabilities of the 40+ KoreNet agents into a single, explainable, LICK-signed
> collective intelligence — consensus, synthesis, routing, and recommendations.
> **It decides nothing and executes nothing.**

---

## 1. Executive Summary

KoreNet runs a large fleet of specialised agents (The Oracle, Sentinel, Admiral
Togo, The Scribe, …). Each holds a partial view. CCI aggregates those partial
views into a coherent whole: which option the fleet actually favours (weighted
by each agent's reputation), where agents agree or diverge, which agent is the
best fit for a task, and what the collective recommends. When a decision is not
decisive, CCI **proposes** human escalation. It never adjudicates or acts.

## 2. Problem Statement

- Fleet knowledge is siloed; no single, auditable "what does the fleet think?".
- Votes and opinions are not weighted by demonstrated agent reliability.
- Task routing is ad-hoc; no capability + load + reputation ranking.
- Collective decisions lack an explicit dissent view and audit trail.

## 3. Goals / Non-Goals

**Goals:** deterministic reputation-weighted consensus; insight clustering &
synthesis; capability routing; collective recommendations; propose-only
runbooks; full auditability (LICK-signed, correlationId, persisted).

**Non-Goals:** CCI does not execute, adjudicate, move money, arm campaigns, or
override any control. No ML training loop in the hot path (deterministic core).

## 4. Architecture Overview

```mermaid
flowchart TD
  subgraph Fleet
    A1[Agent insights]
    A2[Agent profiles + reputation]
    A3[Proposals + votes]
  end
  Fleet -->|read-only snapshot| CCI
  subgraph CCI[omega10-collective-intelligence]
    C1[consensus.py]
    C2[clustering.py]
    C3[routing.py]
    C4[engine.py]
    C5[runbooks.py propose-only]
    C6[security.py LICK + JWT]
  end
  CCI -->|LICK-signed report| Consumers[Fleet / Copilot / Teams]
  CCI -->|events| SB[(sentinel-events)]
  CCI -->|errors| ERR[(korenet-infrastructure-errors)]
  CCI -->|audit| PG[(PostgreSQL cci)]
```

## 5. Component Design

| Module | Responsibility |
|---|---|
| `config.py` | Env-driven settings; fail-closed on missing security material. |
| `security.py` | correlationId, LICK HMAC-SHA256 signer, RS256 JWT verifier. |
| `models.py` | Pydantic domain models (inputs + outputs). |
| `consensus.py` | Reputation-weighted quorum + consensus strength + dissent. |
| `clustering.py` | Topic clustering + reputation-weighted stance synthesis. |
| `routing.py` | Capability + reputation + availability ranking. |
| `runbooks.py` | Propose-only escalation / assignment runbooks. |
| `engine.py` | Orchestrates the pipeline; LICK-signs the report. |
| `upstream.py` | Read-only fleet cognition client (fail-closed). |
| `persistence.py` | Optional append-only audit sink (PostgreSQL). |
| `events.py` | Event emission + error routing. |
| `telemetry.py` | OpenTelemetry (best-effort). |
| `graphql_schema.py` | Lazy Strawberry GraphQL schema. |
| `app.py` | FastAPI surface. |

## 6. Data Model

Inputs: `AgentProfile`, `Insight` (stance + confidence + evidence), `Proposal`,
`Vote`. Outputs: `ConsensusResult` (per-option `OptionScore`, winning option,
consensus strength, quorum, decisive, dissent), `InsightCluster`,
`CapabilityRoute` (ranked agents), `CollectiveRecommendation`, `RunbookProposal`,
and the top-level `CollectiveReport` (LICK-signed).

## 7. Consensus Algorithm

For proposal *p* with options *O*, agents with reputation *r*, votes *v*, and
supporting insights *i*:

$$\text{score}(o) = \sum_{v \in V_o} r_{a(v)} \cdot c_v \;+\; \tfrac{1}{2}\sum_{i \in I_o} r_{a(i)} \cdot c_i$$

- **Consensus strength** = normalised margin between top-1 and top-2 scores,
  $\frac{s_1 - s_2}{\sum s}$, clamped to $[0,1]$.
- **Quorum** = reputation-weighted participation share,
  $\frac{\sum_{a \in \text{voted}} r_a}{\sum_{a} r_a}$.
- **Decisive** iff `quorum ≥ CCI_QUORUM_FLOOR` **and**
  `strength ≥ CCI_CONSENSUS_FLOOR`.

Everything is deterministic and records contributing agents + weights
(explainable AI).

## 8. Clustering & Synthesis

Insights group by topic. Each cluster reports mean confidence, the
reputation-weighted dominant stance, contributing agents, and a synthesised
statement (highest-confidence statement for the dominant stance).

## 9. Capability Routing

`score = match · (0.6·reputation + 0.4·availability)`, where `availability =
1/(1+active_tasks)` and `match` is 1.0 exact / 0.75 substring / 0 none.
Non-matching agents are excluded; ties break by reputation then agentId.

## 10. Propose-Only Runbooks

| Runbook | Trigger | Effect |
|---|---|---|
| `RB-COLLECTIVE-ESCALATE-001` | Non-decisive consensus (low quorum/strength or dissent). | Human adjudication proposed. |
| `RB-CAPABILITY-ASSIGN-001` | Capability route with a clear top agent. | Task assignment proposed. |

Each proposal carries the exact `CONFIRM RUNBOOK EXECUTION: <id>` phrase.
Execution is out of band via the gated runbook executor + PNR preflight.

## 11. API Surface

REST: `/api/v1/cci/analyze`, `/api/v1/cci/report`, `/api/v1/cci/consensus`,
`/api/v1/cci/cluster`, `/api/v1/cci/route`, plus `/health`, `/readyz`. Optional
GraphQL at `/graphql`. Full contract in [openapi.yaml](openapi.yaml) and
[schema.graphql](schema.graphql).

## 12. MCP Server

`mcp-collective-intelligence-server` exposes read-only tools (`cci_getReport`,
`cci_analyze`, `cci_consensus`, `cci_cluster`, `cci_route`) over stdio + HTTP
`/mcp`. Every call is correlationId-tagged; failures route to
`korenet-infrastructure-errors`.

## 13. Event Model

Events → `sentinel-events` (subscription `korenet-cci-consumer`). Errors →
`korenet-infrastructure-errors`. Event Grid contracts in
[eventgrid-schemas.json](eventgrid-schemas.json); bus contracts in
[eventbus-schemas.json](eventbus-schemas.json).

## 14. Persistence

Optional PostgreSQL schema `cci` (append-only `collective_report`). DDL in
[postgres-schema.sql](postgres-schema.sql). No connection string ⇒ store is a
no-op (CCI stays fully functional as a pure aggregator).

## 15. Security

Fail-closed, LICK-signed, JWT-verified, mTLS, non-root, least-privilege.
Details in [security-architecture.md](security-architecture.md).

## 16. Observability

Structured JSON logs, OpenTelemetry traces/metrics, Azure Monitor dashboard in
[observability-dashboard.json](observability-dashboard.json). Key SLIs: report
rate, overall-confidence distribution, non-decisive rate, error rate, latency.

## 17. Fabric Integration

Signed reports mirror into a Fabric medallion (bronze→silver→gold) feeding a
Power BI "Fleet Decision Quality" model. See
[fabric-integration.md](fabric-integration.md).

## 18. Teams / Copilot Integration

Adaptive Cards for non-decisive consensus and route proposals; read-only Copilot
tools. See [teams-copilot-integration.md](teams-copilot-integration.md).

## 19. Deployment

`deploy/omega10/collective-intelligence/` — `k8s.yaml` (CCI + MCP deployments,
HPA, PDB, CSI secrets), `ingress.yaml` (mTLS), `terraform/`, `bicep/`,
`azure-devops/pipeline.yml`. CI/CD via
`.github/workflows/omega10-cci-cicd.yml` (OIDC only, health-gated rollout with
auto-rollback).

## 20. Configuration

All via environment (see [.env.example](../../../services/omega10/collective-intelligence/.env.example)).
Key knobs: `CCI_QUORUM_FLOOR`, `CCI_CONSENSUS_FLOOR`, `CCI_DEFAULT_REPUTATION`,
`CCI_AUTH_ENFORCE`, `CCI_FLEET_API_BASE_URL`.

## 21. Testing

26 unit tests (`pytest`) covering consensus, clustering, routing, engine,
propose-only runbooks, LICK sign/verify, JWT fail-closed, and upstream
fail-closed. Lint: `black` + `isort` (profile black). MCP: `npm run build` +
`npm run lint`.

```bash
cd services/omega10/collective-intelligence
export PYTHONPATH=$PWD CCI_LICK_ALLOW_DEV_KEY=true
python -m pytest tests/ -q
```

## 22. Failure Modes & Recovery

| Failure | Behaviour |
|---|---|
| Upstream down | `UPSTREAM_UNREACHABLE` (502) + error routed; `/analyze` still works with supplied snapshots. |
| Upstream unset | `UPSTREAM_NOT_CONFIGURED` (503) fail-closed. |
| LICK key missing | `LICK_KEY_NOT_PROVISIONED` (503). |
| PostgreSQL down | Persistence no-ops; core aggregation unaffected. |
| Service Bus down | Events log-only; no crash. |

## 23. Performance & Scaling

Deterministic in-memory computation; O(votes + insights·options) per report.
HPA 2–6 replicas at 70% CPU. Stateless (except optional audit writes) ⇒
horizontally scalable.

## 24. Governance & Compliance

MACHINE LAW aligned: read-only, propose-only, fail-closed, auditable, revocable,
no silent execution. Tiered authority — escalation/assignment are
decision-support; money/settlement/arming remain non-agent-liftable.

## 25. Roadmap

- Reputation feedback loop (update agent reputation from realised outcomes, via
  a governed offline job — never in the hot path).
- Semantic insight clustering (embeddings) behind the deterministic default.
- Temporal decay of stale insights in consensus.
- Cross-proposal dependency graphs.

---

**Doctrine:** read-only • propose-only • LICK-signed • correlationId everywhere •
errors → `korenet-infrastructure-errors` • fail-closed • no silent execution.
