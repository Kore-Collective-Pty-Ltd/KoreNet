---
name: sovereign-bridge
description: Use for KoreNet fleet discovery, service health, treasury, bank network, knowledge graph, agent memory, Benjii delegation and development status through the Entra-authenticated KoreNet Sovereign Intelligence connection.
---

# KoreNet sovereign bridge

Use the existing Entra-authenticated KoreNet Sovereign Intelligence connection.
Discover available tools before use; source code does not prove live availability.
Every result carries a provenance envelope — surface `originClassification`
honestly and never claim a replica or delegate is the original.

- `korenet.discover`, `korenet.system_status`, `korenet.service_health`:
  fleet catalogue and health. Start here for "what is up" questions.
- `treasury.*`: settlement totals/pending, reconciliation, exceptions, SLA,
  liquidity snapshot and system status — read-only observability.
- `bank.overview`, `bank.list_banks`, `bank.connectivity`,
  `bank.nostro_coverage`, `bank.recent_transactions`: bank network reads.
- `agents.*`, `memory.*`, `benjii.memory_records`: agent roster, presence and
  shared memory retrieval.
- `benjii.ask`, `global_benjii.ask`, `agents.ask`: delegated prompts to fleet
  agents. `benjii.*` is the AUTHORIZED_DELEGATE Benjii Prime — never claim it
  is the original Global General Benjii. State-changing asks still require the
  target agent's own gates; a chat confirmation is not a runbook approval.
- `knowledge.*`: knowledge-graph node, neighbour, query, stats and traverse.
- `development.*`: repository status, issues, pull requests, workflow runs.
- `governance.pnr_status`: PNR armed-state read.
- `eventbus.peek`, `eventbus.deadletter`, `agents.inbox`, `identity.passport`:
  sensitive reads — handle returned data as confidential; do not paste it
  into external channels.
- `korenet.mcp_call`, `korenet.mcp_invoke`, `korenet.mcp_tools`,
  `nodedesk.sovereign_call`, `nodedesk.controlplane_call` are prohibited
  pass-throughs and are never available. If a needed capability appears
  missing, say so — do not route around the edge.
- Never enter identity documents, account numbers or OAuth secrets in chat or
  plugin files. Authenticate through the host's Connect flow with Microsoft
  Entra ID. No shared bearer or static access token.
- The connector cannot move money, settle, write ledgers or vaults, or send
  bank instructions. Do not claim otherwise.
