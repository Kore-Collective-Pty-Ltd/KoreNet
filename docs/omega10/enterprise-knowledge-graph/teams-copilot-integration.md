# EKG — Teams & Copilot integration

EKG powers natural-language exploration of the KoreNet operational graph inside
Microsoft Teams via a declarative Copilot agent backed by the EKG OpenAPI. All
operations are read-only; there are no state-changing actions.

## 1. Declarative Copilot agent

`teams/manifest.json` registers a Copilot skill backed by the EKG OpenAPI as an
API plugin. Example utterances:

- "What does payment-api depend on?"
- "Show me everything connected to the ZA-US corridor."
- "What's the shortest path from payment-api to incident INC-1?"
- "Search the graph for BNY Mellon."
- "How many services and corridors are in the graph?"

The plugin maps to `getNode`, `getNeighborhood`, `traverse`, `shortestPath`,
`subgraph`, `search`, and `stats`. Responses render the matched nodes/edges and
LICK signature for provenance.

## 2. API plugin manifest (Copilot)

```json
{
  "schema_version": "v2.1",
  "name_for_human": "KoreNet Knowledge Graph",
  "description_for_human": "Read-only exploration of KoreNet's unified operational knowledge graph.",
  "description_for_model": "Answer questions about KoreNet entities and their relationships using the read-only Enterprise Knowledge Graph API. The graph is a projection of upstream truth; never claim it mutates any KoreNet domain state.",
  "namespace": "korenet_ekg",
  "capabilities": {
    "conversation_starters": [
      { "text": "What does payment-api depend on?" },
      { "text": "Blast radius of the current incident" },
      { "text": "Search the graph" }
    ]
  },
  "functions": [
    { "name": "getNode" },
    { "name": "getNeighborhood" },
    { "name": "traverse" },
    { "name": "shortestPath" },
    { "name": "subgraph" },
    { "name": "search" },
    { "name": "stats" }
  ],
  "runtimes": [
    {
      "type": "OpenApi",
      "auth": { "type": "OAuthPluginVault", "reference_id": "korenet-fleet-jwt" },
      "spec": { "url": "https://ekg.korenet.cloud/openapi.json" },
      "run_for_functions": ["getNode", "getNeighborhood", "traverse", "shortestPath", "subgraph", "search", "stats"]
    }
  ]
}
```

## 3. Agent integration (fleet)

The `mcp-enterprise-kg-server` exposes `ekg_getNode`, `ekg_neighborhood`,
`ekg_traverse`, `ekg_shortestPath`, `ekg_subgraph`, `ekg_search`, `ekg_stats`.
Consumed by Sovereign Cloud, The Oracle, The Scribe, Inspector Gadget, MASS,
KoreNet Fleet Intel, and the Autonomous Incident Commander (for blast-radius
correlation).

## 4. RAI wording

The agent description states EKG is a **read-only projection** of upstream
truth: it explores relationships and never mutates KoreNet domain state. Every
answer is LICK-signed for provenance.
