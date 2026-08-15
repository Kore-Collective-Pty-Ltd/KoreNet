# Teams & Copilot Integration — KYC / CDD Lifecycle Intelligence

The kyc-intelligence service surfaces re-KYC, document-expiry, and EDD findings
to operators through Microsoft Teams and Copilot, and to fleet agents through the
`mcp-kyc-intelligence-server` MCP tools.

## MCP tools

| Tool | Maps to | Purpose |
|---|---|---|
| `kyc_getReport` | `GET /api/v1/kyc/report` | Full report from live upstream cases |
| `kyc_analyze` | `POST /api/v1/kyc/analyze` | Analyze a supplied snapshot |
| `kyc_score` | `POST /api/v1/kyc/cases` | Summary counts + worst severity |
| `kyc_reviews` | `POST /api/v1/kyc/reviews` | Due/overdue cases + schedule-review proposals |
| `kyc_edd` | `POST /api/v1/kyc/edd` | EDD-required cases + initiate-EDD proposals |

All tools are READ-ONLY / PROPOSE-ONLY. They return LICK-signed data and, where
relevant, PROPOSE-ONLY runbook proposals with the exact confirmation phrase.

## Authorized consumer agents

Consistent with fleet governance, the kyc tools are intended for
compliance and operational-intelligence agents, e.g.:

- **The Dominatrix** — compliance enforcement (re-KYC / EDD obligations)
- **Inspector Gadget** — compliance evidence on CDD coverage
- **Lex** / **The Jurist** — regulatory/legal review of EDD triggers
- **The Scribe** — immutable anchoring of signed KYC reports
- **Sovereign Cloud / KoreNet Prime** — apex orchestration
- **Autonomous Operator** — self-healing (Tier-0/1 autonomous; Tier-2 propose-only)

Any other agent that needs these tools must add
`mcp-kyc-intelligence-server` to its own `.agent.md` in a separate PR.

## Teams alerting

- On a `CRITICAL` report (any EDD-required, document-expired, or review-overdue
  case), agents post an alert to the compliance Teams channel via
  `msgraph_postTeamsMessage`, including counts, worst severity, and
  `correlationId` — never customer PII.
- Alerts summarize the PROPOSE-ONLY runbook(s) and the exact confirmation phrase
  an operator must supply to the runbook-executor. **No agent schedules reviews,
  requests documents, or initiates EDD.**

## Copilot / Agent card usage pattern

```
1. kyc_getReport                          → estate-wide CDD lifecycle report
2. If eddRequiredCount/reviewOverdueCount → kyc_edd / kyc_reviews
3. Summarize findings + proposals to the compliance operator in Teams
4. Operator confirms: "CONFIRM RUNBOOK EXECUTION: RB-KYC-INITIATE-EDD-001"
5. runbook-executor performs the action (PNR preflight + confirmation gate)
```

## Governance

Every state-changing action remains gated by the confirmation phrase + PNR
preflight. This service and its MCP tools only observe and propose — they are
Tier-0/1 for autonomous read, and strictly propose-only for anything that would
change a customer's KYC/CDD state.
