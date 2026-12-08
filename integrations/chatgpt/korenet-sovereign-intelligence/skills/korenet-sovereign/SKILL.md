---
name: korenet-sovereign
description: Query the KoreNet sovereign fleet through the sovereign gateway — fleet discovery, treasury/settlement reads, bank network, memory, knowledge graph, eventbus, development, governance, and delegated Benjii Prime orchestration. Every result carries a provenance envelope; surface it honestly.
---

> ChatGPT note: use the Entra-authenticated KoreNet connection (servers `korenet-sovereign`, `node-desk`, `payroll`, `sovereign-bridge`, `mcp-hub` — all the same governed edge `https://mcp-sovereign-entra.korenet.cloud/mcp`). Only tools returned by `tools/list` exist on this connection; state-changing and financial-execution tools stay policy-gated.


# KoreNet Sovereign Intelligence

Use the `korenet-sovereign` (or `sovereign-bridge` / `mcp-hub`) MCP server on the
Entra-authenticated edge; the signed-in Entra identity determines access.

## Provenance taxonomy — always surface verbatim
- INTERNAL_AUTHORITATIVE — General Benjii Command Center (platform's own)
- AUTHORIZED_DELEGATE — Benjii Prime local implementation
- LOCAL_IMPLEMENTATION — KoreNet services
- SYNCHRONIZED_MEMORY_REPLICA — VectorMesh memory
- GLOBAL_ORIGINAL_UNVERIFIED / UNAVAILABLE — honest non-claims

## Tool map
korenet.* (discover/status/mcp_call/mcp_tools) · agents.* (registry + memory) · benjii.* (QUEST-signed orchestration) · global_benjii.* (Command Center) · treasury.* · bank.* · eventbus.* · knowledge.* · development.* · governance.* · identity.passport

## USettle Node Desk (linked module)
The `node-desk` MCP server exposes the USettle Node Desk module — the
USETTL consortium (banks as members) plus desk crossings — and delegates
back through this gateway:
nodedesk.status · nodedesk.usettl_members / usettl_member / usettl_admit ·
nodedesk.crossing_create / crossing_status / crossings_list ·
nodedesk.sovereign_status / sovereign_call · nodedesk.controlplane_call ·
nodedesk.teams_notify
See the `node-desk` skill. State-changing tools require exact confirmation
phrases; crossings are members-only.
