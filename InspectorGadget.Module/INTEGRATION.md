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

## Verified candidate

Source repair: `1794cbbea056de0cdd121f2697ba9ae30244c7c1`.
ACR build `df8k0` produced
`korenetsacr.azurecr.io/inspectorgadget@sha256:d43b43dfa3c8190ad9fe6b236da354a3480618e5e9b59e11ba683a0d78a95797`.
The deployment manifest pins that candidate.

ACR smoke run `df8k2` verified the exact published module assembly checksum,
Common.Fabric dependency and .NET runtime under UID 1000 with a read-only root
filesystem. It did not start the full host, contact upstream services or execute
operations. The 22 HTTP/EventBus unit tests verify integration behavior
independently. Neither test set is a production readiness certificate.

Observed live `default/inspectorgadget` still serves its older image. No
registered fixed-scope Inspector rollout was established in this task, and no
matching signed execution approval was supplied. Candidate publication and a
checked-in image pin do not mean production deployment has completed.
