# KoreNet Control Tower · Omega Supreme / OmniFinal

## Scope
Unified operator portal for **ESSL**, **ALIE**, **Reality Creation Engine (RCE)** and **Control Tower/Meta-Engine**. This initial source implementation deliberately separates a configured UI campaign register from actual durable campaign and mission states. This package does not assert production launch.

## Unified architecture
The design catalogue in `src/catalog.mjs` defines all five standards (Omega111 Apex Elite Supreme Totality, Omega777 Full Master Sovereign, Primeval Grandmaster, Omega Supreme Quantum Nexus Totality and OmniFinal), eight capability modes and seventeen command domains. Configured catalogue entries do not establish regulatory authority, deployment, authorization or certification. Passport refers to internal credentials; legal travel-document recognition and diplomatic status are not asserted. OmniFinal separates source observations from authenticated evidence of actual finality. Domain-to-source associations are informational, not a readiness certification.

## Integration contract
Serve the UI behind existing KoreNet Entra authentication and host the read-only API endpoint `GET /api/control-tower/snapshot` on the **same origin**. The endpoint must enforce resource-scoped `KoreNet.Read` and emit data shaped as:

```json
{"sections":[{"name":"payments.metrics","status":"UNAVAILABLE"}],"convergence":{"missing":["sql"]}}
```

Use the existing `management.dashboard` and `gateways.convergence` gateway adapters. Their responses require authenticated readback, provenance and explicit nested-error handling. Do not proxy unauthenticated upstream gateway calls, expose service keys in the browser or silently synthesize data. The fixed gateway GET route is implemented in `Tools/mcp-sovereign-gateway-server/src/index.ts` and projects existing `management.dashboard` (including convergence), `executor.readiness` and `executor.requirements` through `commandTowerRead.ts`. It denies installation/shared bearer and requires validated delegated `KoreNet.Read`. Null convergence means unavailable, not zero missing. The browser portal still requires the existing authenticated same-origin backend-for-frontend to relay a validated **caller-bound** gateway token server-side; no installation bearer, credential in JS or cross-tenant fallback is permitted. Routing, SSO and deployment are not verified. Until then the UI correctly reports unavailable observations.

## To run
`npm install && npm run dev` in `apps/control-tower`. `npm run build` produces static assets for the existing KoreNet deployment pipeline. The shell must be hosted within the authenticated KoreNet portal with its existing Entra session and CSRF controls; direct public hosting is not approved.

## Verification
Run `npm test` for catalogue and snapshot-validation tests. A successful test is local source evidence, not production acceptance.

## Execution and entitlement view
The Execution & Entitlements view separates delegated scopes, gateway configuration, Bob registry/transport, operator resource entitlement, dedicated execution binding, PNR and approval. It exposes only read evidence and never authorizes a write. The approved conditional path is a separate exact-scope administrator grant, delegated consent, role assignment, signed runbook approval, dedicated mTLS execution binding, PNR and independent outcome readback. Neither Omega7777 nor presence of KoreNet.Write grants execution. The Estate Rollout view is explicitly selectable between an item or the entire estate. Every declared family requires actual enumeration and evidence; no mission or deployment is submitted by selecting the scope.

## Governance / acceptance
No production write functions are available here. Future Missions, Fleet, Evidence and Approvals tabs require server-side entitlements, durable operations IDs, idempotency, lineage, actual inbound ACKs and immutable audit logging. Actual execution must use governed signed runbooks with independent CI, runtime health and release evidence. Require tested SSO, tenant isolation, security scans, accessibility and mobile smoke tests before production publication.

## Estate alignment
Infinity Prime+++; Eternal Supreme Celestial Quantum Transcendental. GAPA, KIP, PCI DSS, ISO 27001, MQSGA and Full Sovereign Certified are unassessed assurance targets. GT-0 is gated-live, not submitted. See companion estate convergence PR #10001.

## Combined shorthand
`Omega7777` resolves the complete design scope. `Actions777` (also `omega7777 and expanded only`) inherits the base and adds evidence-gated maximum engineering targets. The UI selects the descriptive profile only, never authorization or execution. The source snapshot `src/omega7777-profile.json` mirrors the canonical `services/shared/omega7777_profiles.v1.json` from estate PR #10001. The test checks content equality when both are present. Keep the descriptors synchronized with the estate registry. All runtime statuses remain not verified until actual evidence.

## Local verification
Eight catalogue and UI-contract tests plus four isolated gateway projection tests passed. The gateway projection tests run under Node's TypeScript transform locally; full gateway TypeScript build and integration are separate CI gates. Local frontend dependency installation was blocked by the unavailable npm cache; verify the Vite build on the actual GitHub runner. The BFF and ingress must be deployed and independently exercised with a valid Entra session before the route is usable from the browser.

Actions777 additionally requires verified upstream, downstream and fibre dependencies. VIP, Microsoft 365, portal.korenet.cloud and tenant.korenet.cloud are explicit targets. Older identifier aliases continue to resolve for compatibility.

Omega7777 now groups every explicit modifier into Skills777 and Tiers777, with mandatory reconciliation of all authoritative capabilities, skills, levels, tiers and variants. Restricted, unknown and retired entries remain inventoried, not activated or certified.
