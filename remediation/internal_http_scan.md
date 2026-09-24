# Internal HTTP / API Usage Scan

This file contains a scan of repository files that reference `api.korenet.cloud`, `hooks.korenet.cloud`, `webhooksapi.azurewebsites.net`, `HttpClient`, or other patterns that indicate internal services calling the public API instead of internal gRPC/fabric interfaces.

Summary
- Matches found: 20 (see list below)

Priority files (code) — recommend refactor to gRPC clients or internal module calls:

- `Common.Fabric/Services/DeploymentConfigurationService.cs`
  - Creates an `HttpClient` and posts to `api/deployment-notifications`.
  - Action: replace with `IFabricClient` (gRPC) call for deployment notifications, or create a small gRPC endpoint on the admin/fabric side.

- `KoreNet.API/Controllers/BitcoinController.cs`
  - Depends on injected `HttpClient`.
  - Action: implement a gRPC client in `KoreNet.Client`/`FabricClient` and call internal RPCs.

- `KoreNet.Data/DependencyInjection.cs`
  - Instantiates `HttpClientHandler`.
  - Action: centralize HTTP usage to API surface only; replace internal calls with gRPC clients.

- `KoreNet.StripeWebhook/Program.cs`
  - Calls `builder.Services.AddHttpClient()`; webhook handler likely uses HTTP to talk to internal API.
  - Action: for internal communication, use gRPC client; keep HTTP client only for external webhook providers.

- Python utilities / scripts (non-exhaustive):
  - `.github/KoreNet/check_domain_status.py` (references `api.korenet.cloud`)
  - `analyze_jwt_config.py` (calls `https://api.korenet.cloud/api/Transfer/test-auth`)
  - `alternative_spectrocoin_endpoints.py` (builds URLs to `https://api.korenet.cloud`)
  - Action: these are operational scripts; if they must call the public API, leave as-is. If they are internal automation, consider adding a gRPC admin API or a CLI that talks to fabric.

Configuration & infra references (informational):
- `KoreNet.API/appsettings.Production.json` — Audience `api.korenet.cloud` and hooks/external endpoints listed.
- `KoreNet.StripeWebhook/appsettings.json` — `ApiUrl` points to `https://api.korenet.cloud/api/v1` (external surface config).

Docs & reports referencing `api.korenet.cloud` (no code changes needed unless docs are outdated):
- `90m_fnb_transfer_trace_report.md`, `7_7m_usd_flash_settlement_completion_report.md`, `20b_execution_log.txt`, and other operational notes reference API endpoint issues.

Recommendations
1. Treat REST/HTTP calls as the external ingress surface only (`KoreNet.API` and dedicated webhook services).
2. Implement gRPC clients and server stubs for internal-only interactions. Use the `protos/korefabric.proto` and `KoreFabric` service as the internal fabric contract.
3. For each priority file above, create a small PR that:
   - Adds a gRPC client interface (if not present) in `src/KoreNet.Client` or `src/KoreNet.Fabric.Client`.
   - Replaces direct `HttpClient` calls with gRPC client calls.
   - Adds unit tests or integration tests against a local fabric sandbox.
4. If automatic refactors are desired, start with mechanical changes: replace `using var httpClient = new HttpClient()` blocks with TODO comments and an injected gRPC client interface.

Next Steps I can do for you
- Generate TODO annotations in each offending code file (safe, non-destructive).
- Implement one sample refactor (e.g., `DeploymentConfigurationService`) replacing the `HttpClient` call with a `IFabricClient` gRPC call and a small test harness.
- Create per-file PR patches if you want me to implement them directly.

If you want me to proceed with automatic TODO annotations or implement the sample refactor, reply with which option you prefer.
