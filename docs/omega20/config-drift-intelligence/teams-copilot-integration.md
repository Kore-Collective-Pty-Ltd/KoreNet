# Teams & Copilot Integration — Config Drift Intelligence

The config-drift-intelligence service surfaces desired-vs-actual drift,
unmanaged-resource, and reconcile-staleness findings to operators through
Microsoft Teams and Copilot, and to fleet agents through the
`mcp-config-drift-intelligence-server` MCP tools.

## MCP tools

| Tool | Maps to | Purpose |
|---|---|---|
| `cfg_getReport` | `GET /api/v1/configdrift/report` | Full report from live config |
| `cfg_analyze` | `POST /api/v1/configdrift/analyze` | Analyze a supplied snapshot |
| `cfg_score` | `POST /api/v1/configdrift/score` | Summary counts + worst severity |
| `cfg_driftRanking` | `POST /api/v1/configdrift/drift` | Drifted resources ranked + reconcile proposals |
| `cfg_unmanagedScan` | `POST /api/v1/configdrift/unmanaged` | Unmanaged resources + import proposals |

All tools are READ-ONLY / PROPOSE-ONLY. They return LICK-signed data and, where
relevant, PROPOSE-ONLY runbook proposals with the exact confirmation phrase.

## Authorized consumer agents

Consistent with fleet governance, the cfg tools are intended for
operational-intelligence, platform, and compliance agents, e.g.:

- **Bob The Builder** — infrastructure/DevOps (reconcile drift, IaC hygiene)
- **KoreMesh** — service discovery / config consistency
- **Inspector Gadget** — compliance evidence on IaC coverage & drift
- **The Scribe** — immutable anchoring of signed drift reports
- **Sovereign Cloud / KoreNet Prime** — apex orchestration
- **The Commander** — tactical remediation orchestration
- **Autonomous Operator** — self-healing (Tier-0/1 autonomous; Tier-2 propose-only)

Any other agent that needs these tools must add
`mcp-config-drift-intelligence-server` to its own `.agent.md` in a separate PR.

## Teams alerting

- On a `CRITICAL` report (any sensitive-field drift or high-fraction drift),
  agents post an alert to the platform/ops Teams channel via
  `msgraph_postTeamsMessage`, including the `reportId`, drifted/unmanaged counts,
  and `correlationId`.
- Alerts summarize the PROPOSE-ONLY runbook(s) and the exact confirmation phrase
  an operator must supply to the runbook-executor. **No agent reconciles,
  applies, or imports configuration.**

## Copilot / Agent card usage pattern

```
1. cfg_getReport                       → estate-wide config-drift report
2. If driftedCount/unmanagedCount > 0  → cfg_driftRanking / cfg_unmanagedScan
3. Summarize findings + proposals to the operator in Teams
4. Operator confirms: "CONFIRM RUNBOOK EXECUTION: RB-CFG-RECONCILE-001"
5. runbook-executor performs the action (PNR preflight + confirmation gate)
```

## Governance

Every state-changing action remains gated by the confirmation phrase + PNR
preflight. This service and its MCP tools only observe and propose — they are
Tier-0/1 for autonomous read, and strictly propose-only for anything that would
change the running configuration or IaC.
