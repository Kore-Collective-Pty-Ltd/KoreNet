# Teams & Copilot Integration — Secret & Certificate Lifecycle Intelligence

The secrets-intelligence service surfaces expiry, rotation-staleness, and
exposure findings to operators through Microsoft Teams and Copilot, and to fleet
agents through the `mcp-secrets-intelligence-server` MCP tools.

## MCP tools

| Tool | Maps to | Purpose |
|---|---|---|
| `sec_getReport` | `GET /api/v1/secrets/report` | Full report from live inventory |
| `sec_analyze` | `POST /api/v1/secrets/analyze` | Analyze a supplied snapshot |
| `sec_score` | `POST /api/v1/secrets/score` | Summary counts + worst severity |
| `sec_expiryForecast` | `POST /api/v1/secrets/expiry` | Expiring/expired items + renewal proposals |
| `sec_exposureScan` | `POST /api/v1/secrets/exposure` | Exposed items + revoke proposals |

All tools are READ-ONLY / PROPOSE-ONLY. They return LICK-signed data and, where
relevant, PROPOSE-ONLY runbook proposals with the exact confirmation phrase.

## Authorized consumer agents

Consistent with fleet governance, the sec tools are intended for
operational-intelligence and security agents, e.g.:

- **Sentinel** — certificate/secret exposure & expiry surveillance
- **Inspector Gadget** — compliance evidence on rotation SLAs
- **The Scribe** — immutable anchoring of signed lifecycle reports
- **Sovereign Cloud / Copilot Prime** — apex orchestration
- **The Commander** — tactical remediation orchestration
- **Autonomous Operator** — self-healing (Tier-0/1 autonomous; Tier-2 propose-only)

Any other agent that needs these tools must add
`mcp-secrets-intelligence-server` to its own `.agent.md` in a separate PR.

## Teams alerting

- On a `CRITICAL` report (any `EXPOSED` or `EXPIRED` item), agents post an alert
  to the compliance/ops Teams channel via `msgraph_postTeamsMessage`, including
  the `reportId`, counts, and `correlationId`.
- Alerts summarize the PROPOSE-ONLY runbook(s) and the exact confirmation phrase
  an operator must supply to the runbook-executor. **No agent executes rotation,
  renewal, or revocation.**

## Copilot / Agent card usage pattern

```
1. sec_getReport                     → estate-wide lifecycle report
2. If exposedCount/expiredCount > 0  → sec_exposureScan / sec_expiryForecast
3. Summarize findings + proposals to the operator in Teams
4. Operator confirms: "CONFIRM RUNBOOK EXECUTION: RB-SEC-REVOKE-EXPOSED-001"
5. runbook-executor performs the action (PNR preflight + confirmation gate)
```

## Governance

Every state-changing action remains gated by the confirmation phrase + PNR
preflight. This service and its MCP tools only observe and propose — they are
Tier-0/1 for autonomous read, and strictly propose-only for anything that would
change a secret or certificate.
