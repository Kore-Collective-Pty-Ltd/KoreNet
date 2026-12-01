# KoreNow existing-payment evidence

`GET /api/korenow/payments/{paymentId}/status` is a read-only, LICK-authenticated
view of the existing Payment Confirmation Fabric convergence report. Configure
`KORENOW_EVIDENCE_URL` with the authorized HTTPS service URL (including any base
path). The deployment references `korenet-evidence` ConfigMap key
`confirmationFabricUrl`. Provision that configuration through the existing
deployment process; no live deployment or payment is performed by these changes.
The named `KoreNowEvidence` HTTP client retains the configured service transport
and authentication policy. A missing URL, upstream denial or unavailable service
fails explicitly; it never becomes a successful payment status.

Evidence-service startup now registers the existing strict Azure Service Bus
publisher factory as part of the same tested composition root. It does not replace
Common.Fabric's canonical `IMessageBus` or introduce Redis/RabbitMQ transport.
Configure a managed Service Bus namespace and the existing Key Vault-projected
`Messaging:EncryptionKey` / `MESSAGING_ENCRYPTION_KEY`; missing or unresolved
configuration fails before the application can report ready. No key is generated
or embedded by this registration. The evidence HTTP client refuses redirects so
authentication headers are not forwarded to another destination.

The legacy `IKoreNowService.GetPaymentStatusAsync` uses the same evidence reader.
It no longer fabricates `COMPLETED`, zero amount, USD, or timestamps. Amount,
currency and initiation/completion timestamps are null because the convergence
endpoint does not supply them. Consumers must handle these nullable fields.

The response preserves:

- `status`: the fabric's exact convergence state.
- `settlementFinal`: internal/universal settlement evidence state.
- `bankReceived` and `bankAccepted`: independent external bank evidence states.
- `evidence`: the complete source-linked convergence report, including proof
  references, missing evidence requests, conflicts and restrictions.
- `correlationId`: propagated through the upstream request, audit and events.

Genesis and universal settlement establish internal truth only to the extent
supported by the canonical confirmation fabric's evidence. Internal settlement
proof never manufactures an external bank acknowledgement, beneficiary credit,
available funds or delivery finality. Proven legs require source references;
contradictory or malformed upstream reports are rejected. The existing fabric
authority and finality rules are unchanged.

Successful observations fan out to `ledger-events` and `agent-sync` as
`korenow.payment.evidence.read`, not financial posting commands. Errors go to
`korenet-payment-errors` and Teams notifications via the existing event publisher.
Observation IDs are stable hashes of the payment ID and exact evidence response,
so retrying a partially delivered observation uses the same message identity.
An unhealthy event transport fails the read explicitly rather than silently
claiming successful fan-out. Delivery receipts at downstream consumers are not
implied by this read endpoint.
This endpoint does not submit, retry, release or settle any existing payment.
Diagnosing a specific missing bank ACK still requires its payment ID/UETR and
the bank's authorized status/statement evidence.

Offline validation:

```powershell
dotnet test KoreNow.Module.Tests\KoreNow.Module.Tests.csproj --filter FullyQualifiedName~PaymentEvidenceTests
```

## Candidate container build

Build with the repository root as context and `KoreNow.Module\Dockerfile`.
The Dockerfile-specific ignore file limits the context to the actual project
dependency graph, shared MSBuild settings and declared specification files.
Restore runs after those sources are present, including `KoreNet.Messaging`
and transitive `RailSync.Contracts`; it no longer restores an incomplete graph.
The runtime image defaults to the .NET base image's non-root application user.
These build changes do not deploy or alter any workload identity.

The operator selected the existing `korenow/korenow` SQL-cutover deployment as
the authoritative public owner. Deployment must preserve that workload's existing
identity. The competing Helm-managed `default/korenow` ingress must be remediated
through its approved ownership path, not by silently routing traffic back to the
older deployment or deleting Helm-managed resources ad hoc.
