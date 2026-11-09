# Integration Gateways — KoreID / KoreCRM / Kore Academy (§57)

Real HTTP gateways to the estate identity, CRM and Academy services.
Every call is journaled to `audit.integration_calls` (target, latency,
status, outcome, correlation id). Payloads and credentials are never
journaled.

## Spec → code map

| Concern | File |
|---|---|
| Gateway base + three gateways | `Services/Integrations/IntegrationGateways.cs` (`IScopedService`) |
| Status + journal surface | `Services/Integrations/IntegrationStatusService.cs` |
| `audit.integration_calls` | `Entities/IntegrationEntities.cs` |
| REST surface `api/integrations/*` | `Controllers/IntegrationsController.cs` |
| MSSQL schema | `sql/045_integrations.sql` |
| Tests | `UniversalOnboarding.Module.Tests/IntegrationGatewayTests.cs` |

## Configuration — fail closed

| Key | Meaning |
|---|---|
| `Integrations:koreid:BaseUrl` | KoreID verify/resolve base URL |
| `Integrations:korecrm:BaseUrl` | KoreCRM party upsert/fetch base URL |
| `Integrations:academy:BaseUrl` | Academy completion/assignment base URL |
| `Integrations:<name>:TimeoutSeconds` | per-call timeout (default 15, clamped 1–120) |
| `Integrations:<name>:TokenRef` | Key Vault bearer reference — never an inline secret |

**Unconfigured = fail closed.** Constructing a gateway without `BaseUrl`
throws `InvalidOperationException` — no silent no-op integration. The
status endpoint declares each gateway's posture (`fail-closed` vs
`live HTTP`) rather than faking health.

## Operations

- **KoreID** — `POST /api/identity/verify`, `GET /api/identity/{koreId}`
- **KoreCRM** — `POST /api/parties`, `GET /api/parties/{ref}`
- **Academy** — `GET /api/completions/{trainee}/{course}`,
  `POST /api/assignments`

Timeout → `TIMEOUT` journal + `TimeoutException`. Non-2xx → `ERROR`
journal (status + truncated body) + `HttpRequestException`. Both are
journalled before throwing — the audit trail survives failure.
