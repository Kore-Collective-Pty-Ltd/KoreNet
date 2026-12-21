# SIE — Teams & Copilot integration

SIE surfaces settlement intelligence to operators inside Microsoft Teams via
(1) proactive alerts posted through Microsoft Graph and (2) a declarative
Copilot agent / message extension that answers intelligence questions on
demand. All actions are read-only or propose-only; execution of any runbook
still requires the human confirmation phrase through `runbooks_execute`.

## 1. Proactive alerts (Graph)

When SIE emits `sie.sla.breach.forecast` (trend `DEGRADING`) or a report with a
large `atRiskValue`, the fleet alert router (`msgraph_postTeamsMessage`) posts
an Adaptive Card to the **KoreNet Compliance & Operations** channel.

```json
{
  "type": "AdaptiveCard",
  "version": "1.5",
  "body": [
    { "type": "TextBlock", "size": "Large", "weight": "Bolder",
      "text": "⚠️ Settlement SLA forecast: DEGRADING" },
    { "type": "FactSet", "facts": [
      { "title": "Window", "value": "${window}" },
      { "title": "Forecast compliance", "value": "${forecastComplianceRate}" },
      { "title": "Forecast breaches", "value": "${forecastBreaches}" },
      { "title": "Breach probability", "value": "${breachProbability}" },
      { "title": "At-risk value", "value": "${atRiskValue}" },
      { "title": "CorrelationId", "value": "${correlationId}" }
    ]},
    { "type": "TextBlock", "wrap": true,
      "text": "Recommended (propose-only): ${recommendedRunbooks}. Execution requires the confirmation phrase via runbooks_execute." }
  ],
  "actions": [
    { "type": "Action.OpenUrl", "title": "Open SITREP",
      "url": "https://sie.korenet.cloud/api/v1/sie/report?window=${window}" }
  ]
}
```

## 2. Declarative Copilot agent (message extension)

`teams/manifest.json` (declarative agent) registers a Copilot skill backed by
the SIE OpenAPI as an API plugin. Example utterances:

- "What's the settlement certainty for window 2026-07-17T09:00Z/PT1H?"
- "Show settlements that require attention."
- "What's our liquidity at risk right now?"
- "Forecast SLA breaches for the next hour."

The plugin maps to the read-only operations `getReport`, `getScores`,
`getSlaForecast`, `getLiquidityAtRisk`, and `getRunbookProposals`. The Copilot
response renders the SITREP and lists proposed runbooks **with their exact
confirmation phrases** but never executes them.

## 3. API plugin manifest (Copilot)

```json
{
  "schema_version": "v2.1",
  "name_for_human": "KoreNet Settlement Intelligence",
  "description_for_human": "Read-only settlement certainty, SLA and liquidity intelligence.",
  "description_for_model": "Answer settlement questions using the SIE read-only API. Never claim a settlement was executed; SIE only observes and proposes gated runbooks.",
  "contact_email": "platform@korenet.cloud",
  "namespace": "korenet_sie",
  "capabilities": {
    "conversation_starters": [
      { "text": "Settlement SITREP for the current window" },
      { "text": "Which settlements need attention?" },
      { "text": "Liquidity at risk right now" }
    ]
  },
  "functions": [
    { "name": "getReport" },
    { "name": "getScores" },
    { "name": "getSlaForecast" },
    { "name": "getLiquidityAtRisk" },
    { "name": "getRunbookProposals" }
  ],
  "runtimes": [
    {
      "type": "OpenApi",
      "auth": { "type": "OAuthPluginVault", "reference_id": "korenet-fleet-jwt" },
      "spec": { "url": "https://sie.korenet.cloud/openapi.json" },
      "run_for_functions": ["getReport", "getScores", "getSlaForecast", "getLiquidityAtRisk", "getRunbookProposals"]
    }
  ]
}
```

## 4. RAI (Responsible AI) wording

The agent description states clearly that SIE is an **observability and
forecasting** tool: predictions are probabilistic, are LICK-signed for
provenance, and never constitute settlement execution. Operators remain the
sole authority for any state-changing runbook.
