# Integration dependency behavior

`Services/IntegrationService.cs` is the existing integration client for status
reads and authenticated upstream operation calls. This change does not add
operations, alter permissions or bypass upstream execution controls.

- Every outbound request carries an `x-correlation-id`.
- Non-success HTTP responses, transport failures, timeouts, invalid status JSON,
  null/empty typed responses and invalid latency values fail explicitly.
- Failure messages do not expose upstream response bodies or exception text.
- Errors are structured and published through the existing `IMessageBus` to
  `korenet-infrastructure-errors`. Error-delivery failures are separately logged
  and surfaced rather than converted into success.
- Sentinel, mesh, satellite and MASS success reflects reported component health,
  not merely successful transport. An upstream negative operation result stays
  negative even when HTTP transport succeeds.
- Missing optional latency remains `-1` (unavailable), not an invented zero.
- Missing/malformed metrics and nodes do not become empty success records.

Verification:

```powershell
dotnet test InspectorGadget.Module.Tests\InspectorGadget.Module.Tests.csproj
dotnet build InspectorGadget.Module\InspectorGadget.Module.csproj
```

Tests use isolated HTTP handlers and an in-memory audit transport double. They
do not submit production operations, invoke surveillance endpoints or move
financial value.

Production deployment remains a separate governed action. An immutable candidate,
exact production target and rollback baseline, appropriately scoped registered
runbook, operator confirmation, signed approval and passing PNR preflight are
required. A previous go-live-server confirmation does not authorize this service.
