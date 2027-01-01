# KoreNet Control Tower · campaign portal

## Scope
Unified operator portal for **ESSL**, **ALIE**, **Reality Creation Engine (RCE)** and **Control Tower/Meta-Engine**. This initial source implementation deliberately separates a configured UI campaign register from actual durable campaign and mission states. This package does not assert production launch.

## Integration contract
Serve the UI behind existing KoreNet Entra authentication and host the read-only API endpoint `GET /api/control-tower/snapshot` on the **same origin**. The endpoint must enforce resource-scoped `KoreNet.Read` and emit data shaped as:

```json
{"sections":[{"name":"payments.metrics","status":"UNAVAILABLE"}],"convergence":{"missing":["sql"]}}
```

Use the existing `management.dashboard` and `gateways.convergence` gateway adapters. Their responses require authenticated readback, provenance and explicit nested-error handling. Do not proxy unauthenticated upstream gateway calls, expose service keys in the browser or silently synthesize data. A completed backend adapter must map the real provenanced responses to this minimal shape; **the route is not implemented in this package**. Until then the UI fails closed with a truthful unavailable-source message.

## To run
`npm install && npm run dev` in `apps/control-tower`. `npm run build` produces static assets for the existing KoreNet deployment pipeline. The shell must be hosted within the authenticated KoreNet portal with its existing Entra session and CSRF controls; direct public hosting is not approved.

## Governance / acceptance
No production write functions are available here. Future Missions, Fleet, Evidence and Approvals tabs require server-side entitlements, durable operations IDs, idempotency, lineage, actual inbound ACKs and immutable audit logging. Actual execution must use governed signed runbooks with independent CI, runtime health and release evidence. Require tested SSO, tenant isolation, security scans, accessibility and mobile smoke tests before production publication.
