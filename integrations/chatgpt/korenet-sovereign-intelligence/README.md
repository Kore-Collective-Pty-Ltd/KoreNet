# ChatGPT Connector — KoreNet Sovereign Intelligence

Agent-plugins.org package for connecting ChatGPT to the KoreNet Sovereign MCP endpoint.

- `plugin.json` — plugin descriptor (display name, category, default prompt)
- `mcp.json` — MCP server binding: `https://mcp-sovereign.korenet.cloud/mcp`, streamable-http, bearer auth

## Status

- Endpoint verified live (2026-11-06): returns proper MCP `-32001 Unauthorized` for missing/invalid bearer — JSON-RPC surface is healthy.
- Auth model: bearer API key (`headerScheme: bearer`). Issued at the MCP gateway / APIM layer — no mTLS required on this surface.
- Remaining step: provision the ChatGPT bearer key for `korenet-sovereign` and enter it in the ChatGPT connector settings, then upload `korenet-sovereign-intelligence.zip`.

## K-ALEF note

The Omega-50 K-ALEF MCP tool surface (`services/kalef`, 21 `omega50_*`/`kpaef_*`/`korenet_*`/`mqsga_*`/`agent_*` tools) is reachable through the KoreNet MCP federation (`config/fleet/mcp-hub.json`, `kalef` entry `deployed:true`). If the sovereign endpoint does not yet route to `kalef`, add it as an upstream in the MCP hub so ChatGPT discovers the learning/evolution tools.
