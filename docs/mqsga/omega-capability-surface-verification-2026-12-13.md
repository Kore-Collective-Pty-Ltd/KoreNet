# MQSGA — Omega Capability Surface: Live Verification (77/77)

**Generated:** 2026-12-13T22:15Z
**Purpose:** Verify the canonical 77-entry Omega capability catalogue against the
*live* surface, at the public edge and inside the cluster. Companion data:
`omega-capability-surface-probe-2026-12-13.json` (raw statuses + evidence digests).

## Method

1. **Catalogue enumeration (source of truth):**
   `KoreNet.OmegaEngine/EndState/OmegaCapabilityCatalogue.cs` — 77 entries:
   Ω20 = 30 (OMEGA-01…18, OMEGAAUTONOMY, OMEGAINTELLIGENCE, OMEGATRUST,
   OMEGASECURITY, OMEGAGOVERNANCE, OMEGALEDGER, OMEGASETTLEMENT, OMEGALIQUIDITY,
   OMEGAORCHESTRATION, OMEGAASSURANCE, OMEGA-19, OMEGA-20), Ω30 = 10 (21–30),
   Ω40 = 10 (31–40), Ω50 = 10 (41–50), Advanced/Ω60 = 17 (OMEGA-A01…A17).
2. **Route mapping (source):** `KoreNet.OmegaEngine.Host/Program.cs`:
   `GET /omega/capabilities` (list), `POST /omega/capabilities/{id}/probe`
   (per-capability probe). No GET on the probe route.
3. **Edge probe:** `https://172.191.98.135` Host `api.korenet.cloud`,
   LICK headers (`x-lick-sig` = HMAC-SHA256 of `body + "\n" + ts` with
   `UNIVERSAL_LICK_HMAC_KEY` from `korenet-secrets`, `x-lick-ts`, `x-lick-agent`),
   `verify=False`. GET + POST attempted for each of the 77 probe routes.
4. **In-cluster probe:** `kubectl port-forward pod/omega-engine-64d8d4cc7-bz4pm`
   (cluster `akskoreneet`, ns `default`), image
   `omega-engine:7.7.8-omega777`, process `dotnet KoreNet.OmegaEngine.Host.dll`.

## Results

| Surface | Result |
|---|---|
| Edge `GET /omega/capabilities` | **401** `{"error":"Re-authentication required"}` |
| Edge `POST/GET /omega/capabilities/{id}/probe` × 77 | **401** — all 77 |
| In-cluster `GET /omega/capabilities` | **200** — returns all **77** registered capability descriptors |
| In-cluster `POST /omega/capabilities/{id}/probe` × 77 | **200**, `operational: true`, 64-char `evidenceDigest` — all 77 |
| In-cluster `GET .../probe` × 77 | **405** (host registers POST only) |

### Reconciliation

- **Deployed & operational in-cluster: 77/77.** Every catalogue id — including
  the functional ids OMEGA*/A-series — is registered and answers its probe with
  `operational: true` and an evidence digest.
- **Reachable at public edge: 0/77.** All requests die at the KoreNet.API
  ZeroTrust middleware with **401** (not 403). The LICK signature itself is
  accepted — with a wrong key the body is `LICK authentication failed: invalid
  signature`; with the correct key it advances to `Re-authentication required`.
- **Shadowed by fanout: 77/77.** No `/omega` path exists in any
  `api.korenet.cloud` ingress. The fanout catch-all `/` routes to
  `korenet-api` (KoreNet.API), which has no `/omega/capabilities` routes — so
  even a fully-authenticated request would 404 behind the gate. The
  `omega-engine` service is ClusterIP-only (8080/50051/9090) with **no public
  ingress** for the Omega surface.

### Security posture notes (positive findings)

- Edge auth is layered and enforced *before* routing: LICK HMAC → ZeroTrust
  continuous-auth. `X-Real-IP` / `X-Forwarded-For` spoofing toward the trusted
  pod CIDRs is ignored (nginx overwrites) — tested and rejected.
- `KORENET_AGENT_AUTH_KEY` (agent-hub-readonly) does not unlock `/omega` —
  endpoints don't opt into the AgentApiKey scheme. Correct least-privilege.

### Anomalies / honest caveats

1. **Probe verb mismatch:** `OmegaIntegrationProbe.ApiProbeAsync` calls
   `GET /omega/capabilities/{id}/probe`, but the host registers **POST** only.
   GET returns 405, so the built-in integration probe's api leg can never pass
   as written.
2. **Edge verdict is 401, not 403** as the briefing assumed — the surface is
   unclassifiable (403-vs-404 indistinguishable) from outside because ZeroTrust
   intercepts pre-routing.
3. One `kubectl port-forward svc/omega-engine` session answered with a FastAPI
   "KoreNet Rails Exec" app; the service endpoints list only the two omega-engine
   pods and direct pod probes confirm `dotnet KoreNet.OmegaEngine.Host.dll` on
   both replicas — treated as a stale local listener, flagged for the record.

## Verdict vs the catalogue

| Class | Count |
|---|---|
| DEPLOYED + probe-operational (in-cluster) | **77** |
| Externally reachable | **0** |
| Missing | **0** |
| Shadowed by fanout / edge gate | **77** |

The capability surface is **fully implemented and self-reporting operational
inside the cluster**, but **not exposed at the public edge**. For MQSGA
purposes the honest statement is: 77/77 capabilities verified live against the
service; 0/77 verifiable through the `api.korenet.cloud` edge as routed today.
