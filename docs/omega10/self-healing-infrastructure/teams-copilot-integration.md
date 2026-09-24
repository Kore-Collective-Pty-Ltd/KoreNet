# SHI — Teams & Copilot integration

SHI surfaces platform-health intelligence to operators in Microsoft Teams via
(1) proactive alerts posted through Microsoft Graph and (2) a declarative
Copilot agent backed by the SHI OpenAPI. All actions are read-only or
propose-only; executing any remediation runbook requires the human confirmation
phrase through `runbooks_execute` (+ PNR preflight).

## 1. Proactive alerts (Graph)

When SHI emits `shi.health.report.generated` with `overallState` of `UNHEALTHY`
or `CRITICAL`, the fleet alert router posts an Adaptive Card to the **KoreNet
Compliance & Operations** channel.

```json
{
  "type": "AdaptiveCard",
  "version": "1.5",
  "body": [
    { "type": "TextBlock", "size": "Large", "weight": "Bolder", "text": "🩺 Platform health: ${overallState}" },
    { "type": "FactSet", "facts": [
      { "title": "Overall score", "value": "${overallScore}" },
      { "title": "Unhealthy services", "value": "${unhealthy}" },
      { "title": "Root causes", "value": "${rootCauses}" },
      { "title": "CorrelationId", "value": "${correlationId}" }
    ]},
    { "type": "TextBlock", "wrap": true, "text": "Proposed (propose-only): ${remediations}. Execution requires the confirmation phrase via runbooks_execute." }
  ],
  "actions": [
    { "type": "Action.OpenUrl", "title": "Open health report", "url": "https://shi.korenet.cloud/api/v1/shi/report" }
  ]
}
```

## 2. Declarative Copilot agent

`teams/manifest.json` registers a Copilot skill backed by the SHI OpenAPI as an
API plugin. Example utterances:

- "Is the platform healthy right now?"
- "Which services need attention?"
- "What's the root cause of the current degradation?"
- "What remediations do you recommend?"

The plugin maps to the read-only operations `getReport`, `getServices`,
`getRootCauses`, `getRemediations`. The Copilot response renders the health
SITREP and lists proposed runbooks **with their exact confirmation phrases and
risk tiers** but never executes them.

## 3. API plugin manifest (Copilot)

```json
{
  "schema_version": "v2.1",
  "name_for_human": "KoreNet Self-Healing",
  "description_for_human": "Read-only platform health, root-cause, and remediation proposals.",
  "description_for_model": "Answer platform-health questions using the SHI read-only API. Never claim a remediation was executed; SHI only observes, diagnoses, and proposes gated runbooks that a human must confirm.",
  "namespace": "korenet_shi",
  "capabilities": {
    "conversation_starters": [
      { "text": "Platform health SITREP" },
      { "text": "Which services need attention?" },
      { "text": "Recommended remediations" }
    ]
  },
  "functions": [
    { "name": "getReport" },
    { "name": "getServices" },
    { "name": "getRootCauses" },
    { "name": "getRemediations" }
  ],
  "runtimes": [
    {
      "type": "OpenApi",
      "auth": { "type": "OAuthPluginVault", "reference_id": "korenet-fleet-jwt" },
      "spec": { "url": "https://shi.korenet.cloud/openapi.json" },
      "run_for_functions": ["getReport", "getServices", "getRootCauses", "getRemediations"]
    }
  ]
}
```

## 4. Agent integration (Autonomous Operator)

The **Autonomous Operator** agent consumes SHI via the `mcp-self-healing-server`
tools (`shi_getReport`, `shi_getServices`, `shi_getRootCauses`,
`shi_getRemediations`). Per the tiered-authority policy it may action TIER-0/1
observations autonomously, but any TIER-1/2 remediation runbook is executed only
through the gated runbook-executor after a human confirms.

## 5. RAI wording

The agent description states SHI is an **observability + diagnostics** tool:
findings are probabilistic and LICK-signed for provenance; remediation is always
proposed, never auto-applied. Operators remain the sole execution authority.
