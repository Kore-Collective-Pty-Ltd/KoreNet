# Omega777 cross-portal SSO — rollout acceptance

Scope: reuse the same tenant's Entra browser session across separate portal origins, without copying bearer tokens or sharing domain-wide session cookies. Each portal retains its own OAuth application/callback, authorization and local session. Entra may require MFA, consent, account selection or step-up. This change is not a new identity provider and does not itself grant access.

## Deployment prerequisites
- Enumerate the live ingress owners and image digests for each portal in config/fleet/portal-ecosystem-registry.yaml, plus payments, approvals, Executor, Finality, Ledger Truth and Sovereign Intelligence.
- Verify existing app registrations, exact registered callbacks, tenant pinning, per-portal role enforcement, session secret durability, and Conditional Access. Do not grant roles or weaken controls to make tests pass.
- Build and scan changed workloads using the existing governed pipeline; reconcile Helm/GitOps ownership and pin actual immutable image digests. Obtain independent MQSGA approval before deployment; canary first, then expand.
- The canonical public MCP endpoint is https://mcp-sovereign.korenet.cloud/mcp. Do not change browser portal hostnames or route around policy enforcement. PR #9082 and the canonical Gateway migration require their own reconciliation.
- This PR does not replace the existing iframe token handoff mechanism. It adds no new bearer-in-URL mechanism. Retire legacy query-token handoffs separately with a verified single-use, audience-bound exchange or top-level Entra navigation; do not break current embeds during this rollout.

## Live acceptance (human/operator with authenticated browser)
1. Start a clean browser profile. Sign in to Admin using the authorized Entra identity.
2. In the same profile, navigate directly to Super Admin, Treasury, Payments, Approvals, Banking, Vaults, Sentinel, Ledger Truth, and all remaining registered portal URLs. Record the actual origin, redirect chain (redacted), final protected view and verified identity at each.
3. Verify no repeated account picker under valid session and policy; distinguish interaction required from broken SSO. Test explicit account switch.
4. Repeat with a least-privilege account; denied portals must remain 403 or equivalent without privilege escalation. Test expired/revoked sessions, MFA step-up, wrong tenant, invalid callback and API 401.
5. Check Executor readiness, Finality and Ledger Truth read-only responses; authentication is not execution authority or settlement evidence.
6. Record release digest, observed deployment and sanitized test receipts. Roll back affected workloads via existing governed release mechanism on regression.

Status: source candidate, NOT DEPLOYED / LIVE SSO NOT VERIFIED until acceptance evidence exists.
