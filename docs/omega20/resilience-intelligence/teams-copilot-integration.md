# Teams & Copilot Integration — Chaos / Resilience Intelligence

The resilience-intelligence service surfaces blast-radius, single-point-of-
failure, and drill-staleness findings to operators through Microsoft Teams and
Copilot, and to fleet agents through the `mcp-resilience-intelligence-server` MCP
tools.

## MCP tools

| Tool | Maps to | Purpose |
|---|---|---|
| `res_getReport` | `GET /api/v1/resilience/report` | Full report from live topology |
| `res_analyze` | `POST /api/v1/resilience/analyze` | Analyze a supplied graph |
| `res_score` | `POST /api/v1/resilience/score` | Summary counts + worst severity |
| `res_blastRadius` | `POST /api/v1/resilience/blast-radius` | Blast-radius ranking + decouple proposals |
| `res_spofScan` | `POST /api/v1/resilience/spof` | SPOF nodes + add-redundancy proposals |

All tools are READ-ONLY / PROPOSE-ONLY. They return LICK-signed data and, where
relevant, PROPOSE-ONLY runbook proposals with the exact confirmation phrase.

## Authorized consumer agents

Consistent with fleet governance, the res tools are intended for
operational-intelligence, chaos, and reliability agents, e.g.:

- **Ananzi** — chaos engineering (blast-radius + drill planning)
- **Hachiko** — uptime watchdog (SPOF surveillance)
- **The Oracle** — predictive risk (dependency-failure forecasting)
- **Sovereign Cloud / KoreNet Prime** — apex orchestration
- **The Commander** — tactical remediation orchestration
- **Autonomous Operator** — self-healing (Tier-0/1 autonomous; Tier-2 propose-only)

Any other agent that needs these tools must add
`mcp-resilience-intelligence-server` to its own `.agent.md` in a separate PR.

## Teams alerting

- On a `CRITICAL` report (any `SPOF` or critical `HIGH_BLAST_RADIUS` node),
  agents post an alert to the ops/reliability Teams channel via
  `msgraph_postTeamsMessage`, including the `reportId`, counts, and
  `correlationId`.
- Alerts summarize the PROPOSE-ONLY runbook(s) and the exact confirmation phrase
  an operator must supply to the runbook-executor. **No agent scales replicas,
  decouples dependencies, or runs drills.**

## Copilot / Agent card usage pattern

```
1. res_getReport                      → estate-wide resilience report
2. If spofCount/highBlastRadiusCount>0→ res_spofScan / res_blastRadius
3. Summarize findings + proposals to the operator in Teams
4. Operator confirms: "CONFIRM RUNBOOK EXECUTION: RB-RES-ADD-REDUNDANCY-001"
5. runbook-executor performs the action (PNR preflight + confirmation gate)
```

## Governance

Every state-changing action remains gated by the confirmation phrase + PNR
preflight. This service and its MCP tools only observe and propose — they are
Tier-0/1 for autonomous read, and strictly propose-only for anything that would
change the running topology.
