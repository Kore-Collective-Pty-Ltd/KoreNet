# ACM — Teams & Copilot integration

ACM surfaces compliance intelligence to compliance officers in Microsoft Teams
via (1) proactive alerts on sanctions hits / critical posture and (2) a
declarative Copilot agent backed by the ACM OpenAPI. All operations are
read-only or propose-only; opening any remediation case requires the human
confirmation phrase through `runbooks_execute` and a human compliance officer.
ACM makes no compliance decision.

## 1. Proactive alerts (Graph)

When ACM emits `acm.compliance.report.generated` with `overallRisk` of `HIGH`
or `CRITICAL` (e.g. a sanctions hit), the fleet alert router posts an Adaptive
Card to the **KoreNet Compliance & Operations** channel.

```json
{
  "type": "AdaptiveCard",
  "version": "1.5",
  "body": [
    { "type": "TextBlock", "size": "Large", "weight": "Bolder", "text": "🛡️ Compliance alert: ${overallRisk}" },
    { "type": "FactSet", "facts": [
      { "title": "Screening hits", "value": "${screeningHits}" },
      { "title": "KYC flagged", "value": "${kycFlagged}" },
      { "title": "Monitoring alerts", "value": "${monitoringAlerts}" },
      { "title": "Overdue obligations", "value": "${overdueObligations}" },
      { "title": "CorrelationId", "value": "${correlationId}" }
    ]},
    { "type": "TextBlock", "wrap": true, "text": "Proposed (propose-only): ${proposals}. A human compliance officer + runbooks_execute are required to open any case." }
  ],
  "actions": [
    { "type": "Action.OpenUrl", "title": "Open compliance report", "url": "https://acm.korenet.cloud/api/v1/acm/report" }
  ]
}
```

## 2. Declarative Copilot agent

`teams/manifest.json` registers a Copilot skill backed by the ACM OpenAPI as an
API plugin. Example utterances:

- "Are there any sanctions hits right now?"
- "Which parties have incomplete KYC?"
- "Show today's transaction-monitoring alerts."
- "Do we have any overdue regulatory obligations?"
- "What compliance remediations do you recommend?"

The plugin maps to `getReport`, `getScreening`, `getKycGaps`, `getMonitoring`,
`getObligations`, `getProposals`. The Copilot response renders the compliance
SITREP and lists proposed remediation runbooks **with their exact confirmation
phrases** but never opens a case or files anything.

## 3. API plugin manifest (Copilot)

```json
{
  "schema_version": "v2.1",
  "name_for_human": "KoreNet Compliance",
  "description_for_human": "Read-only sanctions/PEP screening, KYC gaps, transaction monitoring, and remediation proposals.",
  "description_for_model": "Answer compliance questions using the read-only AI Compliance Mesh API. Never claim any party was held, any SAR was filed, or any payment was blocked; ACM only observes and proposes gated runbooks that a human compliance officer must confirm.",
  "namespace": "korenet_acm",
  "capabilities": {
    "conversation_starters": [
      { "text": "Compliance SITREP" },
      { "text": "Sanctions hits" },
      { "text": "Incomplete KYC parties" }
    ]
  },
  "functions": [
    { "name": "getReport" },
    { "name": "getScreening" },
    { "name": "getKycGaps" },
    { "name": "getMonitoring" },
    { "name": "getObligations" },
    { "name": "getProposals" }
  ],
  "runtimes": [
    {
      "type": "OpenApi",
      "auth": { "type": "OAuthPluginVault", "reference_id": "korenet-fleet-jwt" },
      "spec": { "url": "https://acm.korenet.cloud/openapi.json" },
      "run_for_functions": ["getReport", "getScreening", "getKycGaps", "getMonitoring", "getObligations", "getProposals"]
    }
  ]
}
```

## 4. Agent integration (fleet)

The `mcp-compliance-mesh-server` exposes `acm_getReport`, `acm_getScreening`,
`acm_getKycGaps`, `acm_getMonitoring`, `acm_getObligations`, `acm_getProposals`.
Consumed by The Dominatrix (compliance enforcement), Lex + The Jurist (legal),
Inspector Gadget (audit), The Scribe (evidence), Sovereign Cloud, The Commander,
and the Autonomous Incident Commander.

## 5. RAI wording

The agent description states ACM is a **shadow-mode screening + monitoring** tool:
findings are deterministic and LICK-signed for provenance; it never makes a
compliance decision, holds a party, blocks a payment, or files a report. Human
compliance officers remain the sole decision + filing authority.
