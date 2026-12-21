# Teams & Copilot Integration — Omega 10 Autonomous Incident Commander

> AIC is exposed to Microsoft Teams and Copilot as a **read-only** incident
> intelligence surface. It answers questions about incidents and posts
> proactive SEV1 alerts. It never executes remediation — proposed runbooks are
> surfaced for a human to run through the gated `runbooks_execute` tool.

---

## 1. Proactive SEV1 Adaptive Card

Posted to the KoreNet incident channel when a report contains a SEV1 incident.

```json
{
  "type": "AdaptiveCard",
  "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
  "version": "1.5",
  "body": [
    { "type": "TextBlock", "text": "\ud83d\udea8 SEV1 Incident Detected", "weight": "Bolder", "size": "Large", "color": "Attention" },
    {
      "type": "FactSet",
      "facts": [
        { "title": "Incident", "value": "${incidentId}" },
        { "title": "Category", "value": "${category}" },
        { "title": "Commander", "value": "${commanderRole}" },
        { "title": "Affected", "value": "${affectedServices}" },
        { "title": "Value at risk", "value": "${valueAtRisk}" },
        { "title": "Correlation", "value": "${correlationId}" }
      ]
    },
    { "type": "TextBlock", "text": "${sitrep}", "wrap": true },
    { "type": "TextBlock", "text": "Proposed runbooks (PROPOSE-ONLY — requires human confirmation):", "weight": "Bolder", "wrap": true },
    { "type": "TextBlock", "text": "${proposedRunbooks}", "wrap": true }
  ],
  "actions": [
    { "type": "Action.OpenUrl", "title": "Open incident report", "url": "https://aic.korenet.cloud/api/v1/aic/report" }
  ]
}
```

## 2. Declarative Copilot agent

- **Name**: KoreNet Incident Commander.
- **Description**: Read-only incident intelligence for the KoreNet fleet — correlates signals, classifies severity, and surfaces proposed (gated) runbooks.
- **Example utterances**: "show me the latest incident report", "how many SEV1 incidents are open", "what incidents affect the settlement engine", "what runbooks are proposed for the current SEV1".
- **Response affordance (RAI)**: Every answer states that AIC is read-only and that any remediation must be confirmed and executed by an authorized operator. It never claims to have taken action.

## 3. API plugin manifest (v2.1)

```json
{
  "schema_version": "v2.1",
  "namespace": "korenet_aic",
  "name_for_human": "KoreNet Incident Commander",
  "description_for_human": "Read-only KoreNet incident intelligence.",
  "description_for_model": "Retrieve KoreNet incident reports and recent incidents. Read-only; proposes gated runbooks but never executes them.",
  "functions": [
    { "name": "getReport", "description": "Get the latest signed incident report." },
    { "name": "getIncidents", "description": "List recent persisted incidents." }
  ],
  "runtimes": [
    {
      "type": "OpenApi",
      "auth": { "type": "OAuthPluginVault", "reference_id": "korenet-fleet-jwt" },
      "spec": { "url": "https://aic.korenet.cloud/openapi.json" },
      "run_for_functions": ["getReport", "getIncidents"]
    }
  ],
  "capabilities": {
    "response_semantics": {
      "data_path": "$.incidents",
      "properties": { "title": "$.title", "subtitle": "$.severity" }
    }
  }
}
```

## 4. Fleet MCP consumers

The AIC MCP read tools are consumed by the operational-intelligence fleet:

| Agent | Use |
|---|---|
| Sentinel | Security-adjacent incident surveillance |
| MASS | Multi-agent surveillance correlation |
| Hachiko | Uptime / continuity watchdog |
| The Commander | Tactical orchestration context |
| Inspector Gadget | Audit + compliance evidence |
| The Scribe | Immutable incident evidence anchoring |
| KoreNet Fleet Intel | Operational SITREP |

## 5. Responsible AI wording

- AIC is decision-support only; it does not act on the financial or infrastructure estate.
- Every proposed runbook is labelled **PROPOSE-ONLY** and shows the exact confirmation phrase (`CONFIRM RUNBOOK EXECUTION: <runbookId>`) an operator must supply.
- Outputs are LICK-signed so their provenance is verifiable; agents must not present AIC output as an executed action.
