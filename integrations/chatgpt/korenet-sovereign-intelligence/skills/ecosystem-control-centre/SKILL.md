---
name: ecosystem-control-centre
description: "Use to navigate KoreNet ecosystem domains, menus, connection status, tool-set presets and mission/campaign handoffs; preserve unresolved service mappings."
---

# Ecosystem control centre

Read references/domain-catalogue.json and references/operation-contract.md. Route every supplied name through its listed skill; preserve ambiguous labels. Amitis and ISDO need exact service identity before invocation. A family source reference is not evidence that every product in that family is implemented or connected.

Offer menu views: Operations, Connections, Source gaps, Missions/Campaigns, Approvals, Evidence, Engineering and Recovery. Search/filter by domain, organisation, account/vault, chain, environment and readiness. Show DECLARED, AUTH_REQUIRED, NOT_EXPOSED, UNVERIFIED, DEGRADED or VERIFIED from actual observations, with last check and next action. Keep the menu compact and expand only the selected domain.

Use tool-hub-discovery to search the full available catalogue and discover relevant fleet servers, following pagination. Resolve the actual tool and schema before proposing a tool set. Read references/toolset-presets.json as intent-based presets; these are not runtime tool grants or automatically saved host preferences. On supported dynamic sessions select actual discovered tool names with the current revision and re-list them. Fall back only to the already exposed pinned dispatch interfaces, preserving their gates.

For cross-domain work, create a mission plan with dependencies, owners, evidence and checkpoint references. Show proposed actions, approval expiry, reversibility, expected receipts and rollback before execution. Separate a chat menu from native UI, and a plan from a running backend mission.

Suggested request: Open the ecosystem menu, filter to connected treasury and custody tools, and show unresolved service mappings.

Read references/operation-contract.md before actions. Preserve current connection and execution controls.
