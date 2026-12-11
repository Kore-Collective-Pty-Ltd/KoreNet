# Authenticated MCP and bidirectional Teams binding

Status: source configured; runtime acceptance pending. This is not a certification or an authorization to execute financial operations.

- KALEF and MQSGA use the existing stdio LICK bridge with TLS, per-agent bearer and HMAC signing. The four JWT subjects explicitly listed in services/kalef/k8s.yaml map to Benjii Prime, Emperor Satoshi, Copilot Prime and Bryan Fury. Only enumerated read tools are granted; no wildcard, write or certification-signing grants are added. Inject each caller's own token and LICK key via the approved secret provider; never share keys across agents.
- Teams personal and group chat use the existing authenticated Bot Framework POST /api/messages route and KoreNetTeamsBotWithMemory. The inbound message establishes the conversation reference, the bot replies in the same turn, and the existing Redis store supports later conversation continuity. Channel traffic uses the existing Graph event / Service Bus / teams-inbound-responder pipeline. Work IQ Teams and Graph are already registered; do not add a phantom teams-mcp alias.
- Proactive sends are not approved by this change. Verify service-to-service authentication, tenant and bot identity binding, recipient authorization and durable activity idempotency before enabling proactive sends or automated fan-out. Do not broaden Graph consent or automatically answer unapproved chats. Conversation contents must not be logged.

## Runtime acceptance (required)

1. Verify each of the four distinct agent JWT/Lick pairs using tools/list and an authorized read-only tool; verify missing, wrong, stale and replayed signatures are refused.
2. Verify Teams app installation and configured Entra/Bot Framework identities for personal, groupChat and team scopes; test an approved personal conversation and group chat with a harmless status request and capture inbound activity ID, matching reply activity ID, tenant and persona. Verify same-thread routing, cross-tenant rejection and loop/dedup protection. Test an approved channel separately; no bulk messaging.
3. Retain CI logs, running image digests and authenticated acceptance receipts in the audit store. No live state changes, bank operations or certification claims from chat alone.
