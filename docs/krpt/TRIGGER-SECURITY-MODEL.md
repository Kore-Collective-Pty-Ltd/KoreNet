# Trigger Security Model

## Repaired Controls

- [Registry](../../KoreNet.Common/Krpt/KrptTriggerRegistry.cs): numeric enum text, malformed scalar policy values, defaults, authority flags and role lists cannot silently become weaker defaults. Empty descriptive notes remain compatible.
- [Dispatcher](../../KoreNet.Common/Krpt/KrptDispatcher.cs): a caller-created grant cannot authorize a gated trigger without a configured approval gate. Correlation and nonblank approval reference bind to dispatch.
- [Approval lifecycle](../../KoreNet.Common/Krpt/KrptApprovalGate.cs): inspection is nonconsuming; final validation retains atomic single-use nonce consumption. Concurrent replay tests allow only one dispatch.
- [UETR API](../../KoreNet.API/Controllers/KrptUetrController.cs): fixed routes, ZeroTrust authorization, exact tenant binding and 16 KiB request limits.
- [UETR field handlers](../../KoreReconcile.Core/Validation/KrptUetrMissingHandler.cs): Validate-only, bounded field length, bound evidence and UTC timestamps; no raw UETR in results/audit and no financial mutation.

## Remaining Security Gates

Passing these tests is not proof of complete authorization. The library still
depends on trusted construction of grants and a real configured signature verifier.
Caller-provided approver identities and roles are not themselves independently
verified identity evidence. Grant-to-signed-payload binding needs an end-to-end
review before any privileged handler is enabled.

`InMemoryKrptNonceStore` is not durable across restarts or replicas. The dispatcher
does not supply a universal authenticated service-principal/RBAC/policy adapter,
PNR preflight or persistent financial idempotency. Do not expose arbitrary
dispatch as an authenticated financial execution endpoint on the strength of
these local checks.

External assertions remain unverified unless a trusted integration independently
establishes them. No UETR, UV, bank acknowledgement, balance or settlement is
manufactured. Existing human application controls and governed agent execution
remain distinct; this pass does not alter either authority model.

## Verification Limits

The [Release tests](../../KoreNet.Krpt.Tests/TestResults/krpt-implementation-release-20260914.trx)
exercise local refusal, audit, replay and tenant boundaries. The package audit
reported no known vulnerable packages for the KRPT test project at execution
time; it is not a repository-wide security assessment. No live penetration test,
credential verification or external-authority certification was performed.