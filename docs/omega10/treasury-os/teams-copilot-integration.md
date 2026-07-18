# TOS — Teams & Copilot integration

TOS surfaces treasury intelligence to operators in Microsoft Teams via
(1) proactive alerts on LCR breaches / funding shortfalls and (2) a declarative
Copilot agent backed by the TOS OpenAPI. All operations are read-only or
propose-only; executing any funding runbook requires the human confirmation
phrase through `runbooks_execute` (+ PNR preflight). TOS moves no money.

## 1. Proactive alerts (Graph)

When TOS emits `tos.treasury.report.generated` with `lcrCompliant == false` or a
funding shortfall, the fleet alert router posts an Adaptive Card to the
**KoreNet Compliance & Operations** channel.

```json
{
  "type": "AdaptiveCard",
  "version": "1.5",
  "body": [
    { "type": "TextBlock", "size": "Large", "weight": "Bolder", "text": "💧 Treasury liquidity alert" },
    { "type": "FactSet", "facts": [
      { "title": "Base currency", "value": "${baseCurrency}" },
      { "title": "LCR", "value": "${lcr}" },
      { "title": "LCR compliant", "value": "${lcrCompliant}" },
      { "title": "Shortfalls", "value": "${shortfalls}" },
      { "title": "Available (base)", "value": "${totalAvailableBase}" },
      { "title": "CorrelationId", "value": "${correlationId}" }
    ]},
    { "type": "TextBlock", "wrap": true, "text": "Proposed (propose-only): ${proposals}. Execution requires the confirmation phrase via runbooks_execute." }
  ],
  "actions": [
    { "type": "Action.OpenUrl", "title": "Open treasury report", "url": "https://tos.korenet.cloud/api/v1/tos/report" }
  ]
}
```

## 2. Declarative Copilot agent

`teams/manifest.json` registers a Copilot skill backed by the TOS OpenAPI as an
API plugin. Example utterances:

- "What's our liquidity coverage ratio right now?"
- "Show treasury positions by currency."
- "Do we have any funding shortfalls in the next 24 hours?"
- "Where is our liquidity concentrated?"
- "What funding actions do you recommend?"

The plugin maps to `getReport`, `getPositions`, `getLiquidityCoverage`,
`getFundingGaps`, `getConcentration`, `getProposals`. The Copilot response
renders the treasury SITREP and lists proposed funding runbooks **with their
exact confirmation phrases** but never executes them.

## 3. API plugin manifest (Copilot)

```json
{
  "schema_version": "v2.1",
  "name_for_human": "KoreNet Treasury",
  "description_for_human": "Read-only treasury positions, liquidity coverage, funding gaps, and funding proposals.",
  "description_for_model": "Answer treasury questions using the read-only Treasury Operating System API. Never claim any funding/transfer/sweep was executed; TOS only observes and proposes gated funding runbooks that a human must confirm.",
  "namespace": "korenet_tos",
  "capabilities": {
    "conversation_starters": [
      { "text": "Treasury liquidity SITREP" },
      { "text": "Funding shortfalls next 24h" },
      { "text": "Liquidity concentration" }
    ]
  },
  "functions": [
    { "name": "getReport" },
    { "name": "getPositions" },
    { "name": "getLiquidityCoverage" },
    { "name": "getFundingGaps" },
    { "name": "getConcentration" },
    { "name": "getProposals" }
  ],
  "runtimes": [
    {
      "type": "OpenApi",
      "auth": { "type": "OAuthPluginVault", "reference_id": "korenet-fleet-jwt" },
      "spec": { "url": "https://tos.korenet.cloud/openapi.json" },
      "run_for_functions": ["getReport", "getPositions", "getLiquidityCoverage", "getFundingGaps", "getConcentration", "getProposals"]
    }
  ]
}
```

## 4. Agent integration (fleet)

The `mcp-treasury-os-server` exposes `tos_getReport`, `tos_getPositions`,
`tos_getLiquidityCoverage`, `tos_getFundingGaps`, `tos_getConcentration`,
`tos_getProposals`. Consumed by Lord Vader (nostro/treasury), Admiral Togo
(multi-rail routing needs liquidity), The Oracle (risk forecasting), Sovereign
Cloud, The Commander, The Scribe, and the Settlement Intelligence Engine.

## 5. RAI wording

The agent description states TOS is a **shadow-mode observability + forecasting**
tool: figures are exact-decimal projections of upstream truth, LICK-signed for
provenance, and never constitute a funding action. Treasury operators remain the
sole execution authority.
