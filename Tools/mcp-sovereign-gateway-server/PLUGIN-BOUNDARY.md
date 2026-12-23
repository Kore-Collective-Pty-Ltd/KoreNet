# Sovereign Gateway plugin boundary

The standalone Sovereign Gateway owns the canonical MCP endpoint `https://mcp-sovereign.korenet.cloud/mcp`. Sovereign Intelligence, Node Desk/USETTL, Omega777 GO LIVE and other clients consume it; they do not own its runtime or authorization policy.

## Migration contract

- Preserve Entra OAuth, existing scopes, KorePassport entitlement checks, signed approvals and server-side authorization. Never assume that a client app binding transfers an authenticated session.
- Keep existing consumer MCP declarations until host-level discovery and independent authentication are verified for each consumer. Remove redundant aliases only after testing; retain rollback releases.
- KoreRouter selects permitted routes, KoreOrchestrator coordinates workflows, KoreID/KorePassport verifies identity and entitlements. Node Desk applies explicit settlement combination policy; no fallback bypasses that policy.
- Preserve existing USETTL registry staging and deployment gates.

## Acceptance gates (not yet verified by this document)

1. Standalone plugin discovery and authenticated MCP initialize/tools/list.
2. Independent consumer app binding and OAuth tests, including expired token and denied entitlement.
3. Tool inventory comparison and read-only Fabric/executor checks before and after alias removal.
4. Node Desk combination-policy positive and negative tests; no financial execution during validation.
5. CI, reviewed merge, deployment and post-deployment verification. Roll back on regression.

This document defines the migration boundary; it does not assert that plugin publication, alias removal or production deployment has occurred.
