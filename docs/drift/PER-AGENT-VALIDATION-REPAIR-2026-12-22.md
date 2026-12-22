# Per-Agent LICK HTTP Validation Repair — 2026-12-22

The HTTP path of fleet self-heartbeats had **never worked**: `http=0/N` in
emitter stats since introduction, masked by the fully-operative service-bus
path (`bus=56/56` throughout — fleet liveness was never actually at risk).
Root-caused to four independent defects layered on top of each other; every
one had to be fixed before any per-agent signature could validate end to end.

## The four defects

1. **Header mismatch** — the emitter sends `x-lick-agent`; the ingress
   middleware only read `x-lick-signer`. Every agent post fell back to the
   default signer `bryan-maiden`, so per-agent key resolution never even
   started. Fixed by aliasing the header in the middleware.

2. **Resolution short-circuit** — `LickKeyService.ResolveCandidateKeyBytesAsync`
   returned as soon as universal env keys existed, so per-agent vault keys
   were never consulted over HTTP. Fixed: the service now resolves the
   signer's own key IN ADDITION (30-min cache, fail-closed on miss), via an
   injected signer→secret-name resolver wired from the fleet registry
   (botId GUID → `fleet-{slug}-lick-hmac-key`). Common.Fabric stays
   registry-agnostic; the API layer injects the mapping.

3. **DI registration order** — `AddCommonFabric` re-registered
   `ILickKeyService` with plain `AddScoped` AFTER the factory, silently
   overriding it (last-wins). The registry-aware factory now registers after
   `AddCommonFabric`.

4. **Key decode divergence** — per-agent vault secrets are 64-char hex
   strings, which are *also valid base64*. The emitter decodes them as raw
   hex (32 bytes); the server would have decoded as base64 (48 bytes).
   `DecodeAgentKey` replicates the emitter contract exactly.

Plus the authorization-layer blocker found only after validation passed:

5. **`LickAuthenticationHandler`** (invoked by the `ServiceCaller` policy on
   the heartbeat endpoint) verified through `ILickSigner` — universal-key
   only — so every correctly-signed per-agent post passed middleware
   validation yet still earned a bare 401. The handler now validates through
   `ILickKeyService` like the middleware, with `ILickSigner` as fallback.

## Evidence

- Before: `http=0/56 bus=56/56` every cycle; ~150 `LICK auth failed` per hour.
- After: **`http=56/56 bus=56/56`** sustained across consecutive cycles;
  validation `isValid=True` for all 56 agent signers.
- OMEGA 7.7.7 gates re-run after rollout: **12/12 PASS**,
  `allMandatoryPassed: true`
  (`deployments/sovereign_evidence/omega777-golive-gates-20261222T233324Z.json`).
- Deployed image: `korenet-api@sha256:763c23a7…` (tag
  `20261223-lickhandler-peragent`), digest-pinned on both API deployments.

## Notes

- The bus consumer's `unknown agentId` noise (`omegaprime`, `kalef`) is real
  emission from services not in the fleet registry. Whether they belong in
  the registry is an owner decision — adding agents changes the liveness
  gate denominator and agent manifests are governance-gated.
- External (ingress) heartbeat posts still do not reach the .NET backends —
  the api.korenet.cloud fanout routes them elsewhere. That is M02 ingress
  split-brain territory; the operative emission path is in-cluster and now
  fully redundant (bus + HTTP).
- The HTTP path being redundant-but-broken was itself the hazard: a bus
  outage would have silently eliminated all self-reporting. Both channels
  are now independently viable.
