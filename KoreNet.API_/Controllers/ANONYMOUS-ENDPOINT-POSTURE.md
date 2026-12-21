# Controller Anonymous-Access Posture (G-P0-001)

Record of every remaining class-level `[AllowAnonymous]` in
`KoreNet.API/Controllers`, and the remediation applied to the rest.

The machine-readable allow-list enforced by
`KoreNet.API.Tests/FinancialControllerAuthorizationGuardTests.cs` lives at
`config/audit/class-level-anonymous-allowlist.json` — the three controllers
below are its only permitted entries. Adding a class-level `[AllowAnonymous]`
anywhere else fails the guard test; removing one without updating the JSON
leaves a stale entry to clean up.

**Why `[AllowAnonymous]` matters here:** `Common.Fabric/Security/ZeroTrustMiddleware.cs`
skips *all* zero-trust validation (trusted-CIDR, mTLS superadmin cert, IP allowlist,
continuous auth) for any endpoint carrying `IAllowAnonymous` metadata. A class-level
`[AllowAnonymous]` therefore disables both MVC authorization and the ZeroTrust gate
for every action on the controller.

## Retained class-level `[AllowAnonymous]` — self-authenticating receivers

These controllers cannot use the standard auth schemes because their callers present
bespoke credentials that no registered scheme validates. Each performs real
in-code authentication and fails closed.

| Controller | Route(s) | In-code authentication | Posture |
|---|---|---|---|
| `LinearWebhookController` | `POST /api/v1/webhooks/linear` | `Linear-Signature` HMAC-SHA256 over raw body; secret from `LINEAR_WEBHOOK_SIGNING_SECRET` / config / Key Vault; 503 fail-closed when unconfigured; 401 on bad signature | Public-by-design webhook (Linear cannot present a KoreNet JWT). Path is also ZeroTrust-exempt (`/api/v1/webhooks`). |
| `KoreBridgeRelayerEventsController` | `POST /api/v1/korebridge/relayer-events` | Shared bearer token (`KoreBridge:RelayerToken` / `KOREBRIDGE_RELAYER_TOKEN` / KV `KOREBRIDGE-RELAYER-TOKEN`), constant-time compare, 503 fail-closed when unconfigured; optional second factor `X-Webhook-Signature`/`X-Webhook-Timestamp` HMAC when `KoreBridge:RelayerSignatureSecret` provisioned | Service-to-service relay callback. Credential is a shared token, not a JWT/ServiceAuth key — no registered scheme accepts it. TODO(owner): provision signature secret (tracked in code comment). |
| `BounceBackController` | `/api/v1/bounce-back/*` | LICK headers (`X-KoreNet-LICK-Signature`/`x-lick-sig`, `X-KoreNet-LICK-Timestamp`/`x-lick-ts`) HMAC-SHA256 over `{timestamp}.{rawBody}` with ±120s freshness, OR an authenticated Bearer JWT (`User.Identity.IsAuthenticated`); fails closed when `LICK_HMAC_KEY` unconfigured | Bounce/callback replay receiver; documented deliberate. Its LICK canonical form differs from fleet `LickHmac` (`{canonical}\n{ts}`), so the `Lick` scheme would reject its signatures — `[Authorize]` would break legitimate callers. TODO(owner): signature-verification hardening tracked in code. |

## Remediated 2026-12 (this change)

| Controller | Was | Now | Method-level `[AllowAnonymous]` retained on |
|---|---|---|---|
| `OmegaVisibilityController` | class `[AllowAnonymous]` | `[Authorize(AuthenticationSchemes = "Bearer,AgentApiKey")]` | `GET health`, `GET modules/health` |
| `VisibilityController` | class `[AllowAnonymous]` | `[Authorize(AuthenticationSchemes = "Bearer,AgentApiKey")]` | `GET health`, `GET modules/health` |
| `VisibilityMetricsApiController` | class `[AllowAnonymous]` | `[Authorize(AuthenticationSchemes = "Bearer,AgentApiKey")]` | `GET health` |
| `VectorZuluFlowCompatibilityController` | class `[AllowAnonymous]` | `[Authorize(AuthenticationSchemes = "Bearer,AgentApiKey,VectorZulu")]` | `POST …/authorize` (self-auth: VectorZulu JWT + tenant + LICK), `GET /api/v1/insurance/health`, `GET /api/v1/claims/health` |
| `MtlsUniversalController` | class `[AllowAnonymous]` | `[Authorize]` | none — see note |

Notes:

- `MtlsUniversalController` (`POST /api/v1/auth/mtls-universal`) returns
  `authenticated: true` with superadmin permission claims for *any* caller input —
  it performs no certificate or signature verification. Requiring authorization
  fails it closed for anonymous callers, but the stub itself should be replaced
  with real mTLS validation or deleted (TODO(owner) left in code).
- `OmegaVisibilityController` and `VisibilityController` are duplicate surfaces on
  the same route (`api/v1/visibility`) — pre-existing route ambiguity, unchanged
  by this remediation; flagged for owner.
- Scheme choice `"Bearer,AgentApiKey"` matches the enforced convention for financial
  read surfaces (asserted by `KoreNet.API/Tests/VectorZuluFlowCompatibilityTests.cs`
  for `VaultBalanceController`, `NostroAccountController`, `FnbIso20022Controller`).
- `"VectorZulu"` is the named JwtBearer scheme registered in `Program.cs` for the
  vector-zulu tenant; included so the tenant's own status-polling calls keep working.

## Previously remediated (catalog evidence, verified still fixed)

`ApiCompatibilityController`, `ApoController`, `BankConnectorController`,
`BankOfAmericaController`, `BankProxyController`, `BofaTreasuryJournalStubController`,
`BondPortalController`, `CoreLedgerDepositController`, `SettlementReportingController`,
`InvestecOpenBankingController` — all now carry `[Authorize]`/`[Authorize(Policy=…)]`
at class level with method-level attributes where genuinely public.
