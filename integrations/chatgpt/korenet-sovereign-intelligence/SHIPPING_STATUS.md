# Shipping status — 0.20.5

Verified 11 December 2026. Overall: package validated; production rollout remains incomplete.

## Verified
- Native ChatGPT Gateway App binding restored to asdk_app_6b1c4422e7b48191b96f1208601f26b1.
- Live Gateway tools authenticated as bryan@korenet.cloud through Entra OAuth with KoreNet.Read and KoreNet.Write.
- All 50 skills, 13 MCP declarations, crest, and suggested prompts preserved. Declaration presence does not prove every downstream service is operational.
- Authenticated tools/list succeeded for memory, presence, knowledge-graph and runbook-executor.
- runbooks_listRegistered succeeded through runbook-executor (466 registrations, including duplicate registrations).
- Gateway TypeScript build and 25 binding, OAuth and tool-palette regression tests passed.
- Public MCP initialize succeeded for GBCC, GO LIVE, knowledge graph, memory, presence and sovereign signing. Initialize alone does not verify write or execution permissions.

## Binding repair
The registry key runbook previously resolved to the nonexistent mcp-runbook Service. The source now resolves it to mcp-runbook-executor, retaining the registry name, identity propagation and execution controls. Deployment configuration also supplies FLEET_MCP_RUNBOOK_URL explicitly. This source repair requires an approved gateway rollout before the runbook alias works in the live deployment.

## Remaining production gates
- Gateway rollout and post-deployment runbook alias verification are pending; no exact authorized gateway deployment runbook was found among the current registrations.
- Bob executor readiness remains disabled: a separately provisioned gateway read certificate, key, CA and explicit enablement are required. No downstream executor credentials were reused.
- Public runbook ingress requires mTLS and returns "No required SSL certificate was sent" without it. Use the authenticated gateway route.
- The desired secretless image and Entra federation are configured in source, but the live secretless backend rollout is unverified. The working ChatGPT public OAuth client needs no client secret; this does not establish that the gateway backend is already secretless.
- WorkIQ/M365 retains its own authentication requirement; Gateway sign-in does not automatically confer Microsoft Graph consent or authorize other audiences.
- Governed execution still requires applicable signed approvals, owner PNR and permitted runbook scope. No financial operation was executed during this audit.

Correlation: fde1356a-69fa-452b-98cc-05e607461392.

