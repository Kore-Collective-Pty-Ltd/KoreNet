# Service-to-Service Auth Contract — Proposal (2026-11-25)

Status: **APPROVED by owner 2026-11-25 ("confirm approve and continue").**
Implementation in progress: `ServiceAuth` + `Lick` schemes and
`MachineOrUser`/`ServiceCaller` policies landed in `0c88d2c237`; controller
annotation sweep in flight. This document resolves the
auth-architecture gap left open by the controller auth sweep: ~15 controller
groups remain anonymously reachable because their callers are machines
(cronjobs, orchestrators, service mesh, bank agents, webhooks) that cannot
present a user JWT. It proposes one contract per caller class so the sweep
residue can be closed without breaking legitimate machine traffic.

## Caller classes discovered

| Class | Examples (controllers/endpoints) | Current state |
|---|---|---|
| A. Human/operator UI | All `[Authorize]`-gated controllers after waves 4–5 | JWT (issuer `https://auth.korenet.cloud`, audience `korenet-fleet`, RS256) |
| B. Bank-facing statement pulls | `BankStatementController` 6 POSTs | Anonymous + in-code `x-lick-sig`/`x-lick-ts` HMAC check |
| C. Bounce/callback replays | `BounceBackController`, `PostSettlement ingest/*`, `bank/webhook` | Anonymous + in-code LICK/Bearer check, no signature verification on some |
| D. Cronjob/orchestrator-called | `GenesisCelestialPortalController` (~10 POSTs: `integrate/all`, `genesis/execute`, `cronjob/orchestrate`, `module/integrate`) | Fully anonymous |
| E. Internal service-mesh | `InternalFabricController`, `FleetHeartbeatController`, `FleetGovernanceController`, `InstitutionMeshController`, `UllUpstreamFacadeController`, `KoreChainAnchorController`, `QuantumHandshakeController`, `OrchestratorGfo777Controller`, `GlobalRestrictionsDeployController`, `ApiCompatibilityController`, `ToolsController`, `ModulesController` heartbeat | Class `[AllowAnonymous]` |
| F. Sentinel AI surface | 9 `Sentinel*Controller` files | Class `[AllowAnonymous]`; mostly canned responses, some state-changing (`threshold/update`, `cases/{id}/resolve`, `escalation/trigger`, `patterns/create`) |
| G. LICK facade | `V1UniversalRoutesController` (~55 actions) | Per-action `ValidateLickAuth()`; topology/sa-topology POSTs appear to skip it — possible gap |
| H. Portal-session auth | `BondPortalController` money actions (call/claim/drawdown/cede/tokenize/trade/cash-out), `PartnerOnboardingController` | Portal session / fully anonymous |
| I. Third-party webhooks | Stripe/Wise/Treasury/Linear/KoreBridgeRelayerEvents | Anonymous by design; need provider signature verification |
| J. AgentApiKey callers | `InternationalRailsController` (now `Bearer,AgentApiKey`), `SettlementCallbacksController.RtnEvidence` | Mixed scheme already working |

## Proposed contract

One authorization scheme per class, enforced by policy — no new anonymous
surfaces:

1. **Service JWT (client credentials)** for classes D, E, F, J.
   - Issuer `https://auth.korenet.cloud`, audience `korenet-fleet`, RS256 —
     same contract as agent JWTs per the Uniform Agent Identity Posture in
     AGENTS.md, but with a `roles`/`scope` claim distinguishing
     `service:<name>` from human users.
   - Cronjobs and orchestrators authenticate via workload identity → token
     exchange (Key Vault issuer), never a shared static key.
   - Policy: `RequireAuthenticatedUser` + scope check per controller group.

2. **LICK HMAC signature verification** retained for class B and the
   `ValidateLickAuth()` facade (G) — but moved to a proper ASP.NET Core
   authentication handler so it composes with `[Authorize(Policy=...)]`
   instead of ad-hoc in-code checks. Fix the topology/sa-topology gap by
   routing every action through the handler.

3. **Webhook signature verification** for class C and I: per-provider
   signature middleware (Stripe `Stripe-Signature`, Wise HMAC, bank callback
   shared-secret+HMAC with rotation). Until a provider's scheme is
   implemented, the endpoint stays anonymous **only** if it cannot mutate
   money state; `BounceBackController`'s `/api/v1/payments/settle`,
   `/api/v1/fx/convert` and ledger-reversal routes currently write audit
   records — they must get signature verification before remaining.

4. **Portal session** for class H: `BondPortalController` gets its own
   authentication handler validating the portal session token it already
   issues via `authenticate`; money actions require an authenticated
   session + per-action CSRF/origin check. `PartnerOnboardingController
   .apply` may stay anonymous (intake) but `verify`/`upload`/`onboard`
   require the application-scoped token returned by `apply`.

5. **ZeroTrustMiddleware exclusion list** (~25 money prefixes in
   `Program.cs` `UseWhen`) is the systemic piece: once classes D–J carry
   real schemes, the exclusions can be removed so ZeroTrust covers the
   money paths. Recommended order: (a) register service-JWT + LICK
   handlers, (b) annotate the flagged controllers with the new policies,
   (c) delete the `UseWhen` exclusions, (d) verify internal callers present
   tokens.

## What this unblocks

- `BondPortalController` money actions → portal-session policy (class H).
- `GenesisCelestialPortalController`, `Sentinel*`, internal mesh
  controllers → `service` JWT policy (classes D–F).
- `V1UniversalRoutesController` → LICK auth handler applied uniformly (G).
- Webhook/bounce receivers → signature-verification middleware (C, I).
- `BankStatementController` POSTs → keep LICK but via the shared handler (B).

## Decision requested from owner

1. Approve service-JWT (client-credentials, `service:<name>` scope) as the
   machine-caller contract — or nominate AgentApiKey/mTLS instead.
2. Approve per-provider webhook signature verification as the callback
   contract.
3. Confirm `PaymentTruth:StoreDirectory` / `KORENET_PAYMENT_TRUTH_STORE_DIR`
   will be configured in production before the SettlementTruth guard stores
   resolve (they fail closed without it — by design).
