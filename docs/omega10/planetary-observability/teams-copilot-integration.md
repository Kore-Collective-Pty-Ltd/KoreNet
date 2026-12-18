# POM — Teams & Copilot Integration

POM has **no dedicated MCP server** and no committed Teams app manifest today.
Agents and Copilot consume POM through its REST OpenAPI surface
([openapi.yaml](openapi.yaml)) as an API-plugin, and receive proactive
notifications as Adaptive Cards driven by the `pom.report.generated` event.
POM is read-only / propose-only and moves no money.

## Proactive Adaptive Card (planetary status)

Posted to a Teams channel when a report is generated (degraded/critical
escalated). Fields are taken from the report / event.

```json
{
  "type": "AdaptiveCard",
  "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
  "version": "1.5",
  "body": [
    { "type": "TextBlock", "size": "Large", "weight": "Bolder", "text": "🌍 Planetary Observability Report" },
    {
      "type": "FactSet",
      "facts": [
        { "title": "Overall status", "value": "${overallStatus}" },
        { "title": "Overall health", "value": "${overallHealth}" },
        { "title": "Regions", "value": "${regionCount}" },
        { "title": "Services", "value": "${serviceCount}" },
        { "title": "Correlated incidents", "value": "${incidents}" },
        { "title": "Anomalies", "value": "${anomalies}" },
        { "title": "Proposals", "value": "${proposals}" },
        { "title": "Correlation ID", "value": "${correlationId}" }
      ]
    },
    { "type": "TextBlock", "wrap": true, "isSubtle": true, "text": "Read-only observability. Any listed proposal requires a human confirmation phrase + PNR preflight to execute." }
  ]
}
```

## Declarative Copilot agent

```json
{
  "$schema": "https://developer.microsoft.com/json-schemas/copilot/declarative-agent/v1.0/schema.json",
  "version": "v1.0",
  "name": "KoreNet Planetary Observability",
  "description": "Read-only planet-scale observability for the KoreNet fleet: global health, SLO burn, anomalies, correlated incidents, and propose-only remediation.",
  "instructions": "You are a read-only observability assistant. Report capacity-weighted global health, SLO error-budget burn, MAD region anomalies, and correlated incidents from POM. You never execute remediation; you may surface propose-only runbooks with their confirmation phrases but must state that a human must confirm and the PNR preflight must pass. Always include the correlationId.",
  "capabilities": [],
  "actions": [
    { "id": "pomApi", "file": "pom-api-plugin.json" }
  ]
}
```

## API plugin manifest (backed by POM OpenAPI)

```json
{
  "$schema": "https://developer.microsoft.com/json-schemas/copilot/plugin/v2.1/schema.json",
  "schema_version": "v2.1",
  "name_for_human": "KoreNet Planetary Observability",
  "description_for_human": "Read-only planetary observability analytics for the KoreNet fleet.",
  "description_for_model": "Analyze fleet observability snapshots and produce planetary reports. Read-only; proposals require human confirmation. Always pass an x-correlation-id.",
  "namespace": "korenetPom",
  "functions": [
    { "name": "analyzeSnapshot", "description": "Analyze a caller-supplied observability snapshot and return a signed planetary report." },
    { "name": "getGlobalHealth", "description": "Per-service capacity-weighted global health." },
    { "name": "getSloBurn", "description": "SLO error-budget burn-rate analysis." },
    { "name": "getAnomalies", "description": "MAD region anomalies and correlated incidents." },
    { "name": "getReport", "description": "Fetch the fleet snapshot upstream and produce a full planetary report." }
  ],
  "runtimes": [
    {
      "type": "OpenApi",
      "auth": { "type": "OAuthPluginVault" },
      "spec": { "url": "openapi.yaml" },
      "run_for_functions": ["analyzeSnapshot", "getGlobalHealth", "getSloBurn", "getAnomalies", "getReport"]
    }
  ]
}
```

## Responsible AI

- **Read-only / shadow-mode.** POM computes intelligence and proposes; it moves no money and changes no state.
- **Propose-only remediation.** Runbook proposals surface a `runbookId` and confirmation phrase only. Execution requires a human-supplied `CONFIRM RUNBOOK EXECUTION: <runbookId>` phrase and a passing PNR preflight via the runbook-executor.
- **Traceability.** Every response and proactive card carries a `correlationId`; authoritative reports are LICK-signed.
- **No fabrication.** POM fails closed when its upstream snapshot is unavailable rather than inventing data.
