# Proposed KoreNet diagnostic egress allowlist — approval required

**Date:** 2026-11-08
**Programme:** Omega777 / Benjii Prime, PR #8271
**Status:** DOCUMENTED REQUEST, **NOT APPLIED** to ChatGPT's network controls, Azure, AKS, gateways, firewalls, DNS or ingress.
**Purpose:** enable scoped, auditable *outbound* access to established HTTPS endpoints from an authorized diagnostic client. No public management API exposure.

| Host / endpoint | Desired direction | Transport | Role | Required control |
|---|---|---|---|---|
| `https://benji-prime.korenet.cloud` | approved diagnostic client -> service | HTTPS 443 | Prime identity and authorized read-only status | Validate ownership, certificate, DNS, approved service policy and runtime audience |
| `https://benjiimirror.korenet.cloud` | approved diagnostic client -> service | HTTPS 443 | Mirror observer | Distinguish mirror from authority; NO command execution or authority substitution |
| `https://gadget.korenet.cloud` | approved diagnostic client -> service | HTTPS 443 | Inspector Gadget read-only security | Authorized scope, no uncontrolled scanning or sensitive evidence export |
| `https://mcp-sovereign.korenet.cloud/mcp` | approved MCP client -> service | HTTPS 443 | Sovereign integration, if separately connected and approved | OAuth/OIDC or approved bearer identity, narrow scopes, logging, client validation; no bypass |

## Operator checklist

- Verify each DNS name, domain ownership, TLS certificate, issuer and expiry; pin service identity and reject unexpected redirects. A reachable login page or HTTP 200 is not an authenticated service handshake.
- Establish the **actual** egress source (ChatGPT connected KoreNet integration / approved cloud runner / enterprise NAT) and its required network policy; never configure a blanket 0.0.0.0/0 inbound permit, expose internal `/api/v1/runtime/command`, or disable WAF/TLS/mTLS.
- Configure least-privilege outbound allow policy only in the *owner-managed* network control with change ticket, expiry/review, audit trail and rollback plan. Document the policy or request ID here after approval.
- Keep all state-changing routes private behind existing Q.U.E.S.T. and protected release workflow. For diagnostically permitted operations, verify actual Entra/OIDC, LICK, KoreID, known command scope, registry grants, signed routing and durable task receipts.
- Validate health and control-plane bindings from authenticated internal AKS or approved integration. Never equate endpoint reachability with Benjii swarm deployment.
- Record every result as PASS/FAIL/BLOCKED plus timestamp, source NAT/client, HTTP/TLS outcome (redacted), policy ID, and reviewer. **Do not store credentials** in PR, CI logs, Teams or this document.

## Authority limitation

An assistant cannot modify its own sandbox/web browser allowlist or the user's corporate network ACL using a repository write. This document only stages the **request** for the authorized network owner. No remote authorization, connectivity, or diagnostic dispatch has been confirmed.

Related execution guide: `docs/operations/2026-11-08-BENJII-PRIME-DIAGNOSTIC-FANOUT-SHADOW-EXECUTION.md`.
