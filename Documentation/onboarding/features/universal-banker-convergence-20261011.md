# Universal Banker monitoring and convergence

## Scope and status

This enhancement adds SQL-backed monitoring and evidence-based convergence
inspection inside the existing Universal Onboarding module. It does not deploy
the module, create IAM entitlements, change agent authority, execute banking
actions, configure external subscriptions or establish a live monitoring schedule.

The repository fan-out contract names `omegaprime`, not `egaprime`. The relevant
source is `config/fleet/ecosystem-fanout.v1.yaml`, trunk `global-audit`, with
OmegaPrime, Apex Elite, OmegaFinal, KoreAudit, Scribe, KoreChain and Application
Insights targets. These are routing identities, not proof of live connectivity.
The contract's `universal` profile is descriptive and does not grant authority.

## Integration path

1. An existing authenticated orchestration owner resolves a tenant and calls
   `UniversalBankerMonitoringService.RecordAsync` with an accountable actor,
   correlation ID, UTC observation time and explicit canonical targets.
2. The service reads current credentials, licences, mandates, missions and
   institution acceptances from the existing SQL Server context. Cross-tenant
   records are excluded. It detects stale active records and mandates missing
   current certification, licence, mission or institutional acceptance.
3. The result is canonicalized and hashed using the existing `DsmHasher`.
   The full payload hash is stored in the audit record's already-hashed `DsmHash`
   field. The audit and pending lifecycle event commit in the same serializable
   SQL transaction, using a bounded per-tenant chain reference.
4. The existing outbox publisher and configured `IEventTransport` own egress.
   No parallel sender, event bus, database or scheduler is introduced.
5. The consumer/gateway verifies target acknowledgements and supplies trusted
   `BankerTargetReceipt` records to `UniversalBankerConvergenceService.InspectAsync`.
   The inspector checks tenant, event, target, payload hash, receipt validity
   window, evidence reference and integrity attestation.

Both services implement `IScopedService` and use the existing assembly-scanning
registration. No shared host, context, controller, gate or existing test was edited.
No new SQL tables or migrations are needed for these services.

The calling orchestration owner and authenticated receipt adapter are still
required integrations. These services have no newly exposed HTTP routes and
must not be invoked using untrusted actor headers or client-asserted verification
booleans. Receipt `IntegrityVerified` is a trusted adapter result, not signature
verification performed by the inspector itself.

## Routing and delivery truth

The monitoring event is `banker.monitoring.snapshot`. It includes the canonical
correlation/causation/time/source envelope, severity, tenant scope, entity findings,
requested targets and routing-contract reference. It explicitly states that no
authority was granted and no enforcement was changed.

Requested global-audit topic metadata is `korenet-global-audit-events`. It is an
intended routing destination, not an override of the existing transport. The
actual broker destination is controlled by existing `EventTransport:TopicName`
configuration, defaulting to `onboarding.lifecycle.v1`. A consumer must route the
event to approved target subscriptions without violating tenant isolation.

`PENDING` is the monitor's delivery state. The inspector separates:

| Evidence | Representation |
| --- | --- |
| No persisted broker send | `UNOBSERVED` |
| Local journal delivery only | `JOURNALED`, not broker delivery |
| Failed send and no successful send | `FAILED` |
| Persisted Service Bus `SENT` record with destination/message reference | `SENT`, not target acknowledgement |
| Matching audit, broker send and exactly one valid target receipt | Target `ACKNOWLEDGED` |
| Missing, expired, duplicated, wrong-tenant or mismatched receipt | Target `UNVERIFIED` |
| Audit hash/context mismatch | Integrity `FAILED`; no target acknowledgement accepted |

An outbox `published` flag alone proves neither send nor consumption. Target
acknowledgements do not establish complete ecosystem readiness or production
banking authority. Authority findings remain explicit convergence blockers.

## Audit and isolation

The monitor does not revoke, suspend, renew, grant or modify domain access records.
It records findings for the existing incident/security/IAM owners to action under
their own approved workflows. Expired records remain expired; certification never
becomes bank access. The audit chain key is hashed to fit the existing 64-character
column even for maximum-length tenant identifiers.

Convergence inspection verifies the full payload hash and the stored audit event
hash, accounting for SQL `datetime2` timezone-kind loss. This verifies local
snapshot integrity; it does not prove WORM retention, a sovereign signature,
complete historical chain integrity or external receipt authenticity.

## Validation evidence

On 2026-10-11 the isolated .NET 10 build succeeded. The SQL-enabled Universal Banker
suite passed **41 tests, zero failures, zero skips**, including monitoring expiry,
tenant isolation, canonical targets, full-payload audit binding, maximum tenant
length, journal-versus-broker evidence, downstream receipts, tampering and SQL
Server reload behavior. The disposable LocalDB database was removed by the test.

Structured result:
`C:/Temp/korenet-banker-monitor/sql-results/BryanMaiden_BRYANDEV_2026-10-11_20_38_17_net10.0.trx`.

The broader module run before the opt-in test was added reported **413 passed,
4 failed, 1 skipped**. One startup test could not locate repository settings from
the isolated artifacts directory. Three BankProfile tests called SQL-only
`AutonomyLatch` methods while using EF InMemory. These failures occur outside the
new service slice; no shared gate was bypassed or altered. Full module acceptance
remains blocked until its owners resolve or validate those test paths.

Reproduce:

```powershell
& 'C:/Program Files/dotnet/dotnet.exe' build UniversalOnboarding.Module.Tests/UniversalOnboarding.Module.Tests.csproj --artifacts-path C:/Temp/korenet-banker-monitor/artifacts '-p:DefaultItemExcludesInProjectFolder=obj/**' --verbosity minimal
$env:KORENET_RUN_AZURE_SQL_TESTS = 'true'
& 'C:/Program Files/dotnet/dotnet.exe' vstest C:/Temp/korenet-banker-monitor/artifacts/bin/UniversalOnboarding.Module.Tests/debug/UniversalOnboarding.Module.Tests.dll /TestCaseFilter:FullyQualifiedName~UniversalBanker /Logger:trx /ResultsDirectory:C:/Temp/korenet-banker-monitor/sql-results
Remove-Item Env:KORENET_RUN_AZURE_SQL_TESTS
```

## Omega and production disposition

| Surface | Status |
| --- | --- |
| OmegaPrime/Apex Elite/OmegaFinal/KoreAudit routing identities | DISCOVERED canonical contract; requested-target validation IMPLEMENTED/TESTED |
| SQL authority monitoring | IMPLEMENTED/TESTED; actual invocation/scheduling not CONFIGURED |
| Master Quantum Sovereign Global Audit snapshot binding | REUSED hash-chain writer; payload integrity IMPLEMENTED/TESTED |
| Existing EventBus/outbox trunk | REUSED; runtime send/target fan-out not measured |
| Downstream convergence/receipt inspection | IMPLEMENTED/TESTED; authenticated receipt ingestion BLOCKED |
| Full OmegaFinal/ecosystem convergence | BLOCKED; no live integration claim |
| Production deployment retry | Repository lookup found no matching Universal Onboarding/Banker runbook; no deployment executed |

Resolve authenticated orchestration and target receipt adapters, configure and
measure existing transport/subscription routes, establish alerting and a governed
monitoring schedule, resolve full-module failures, and identify an approved rollout
with immutable image and rollback evidence before production execution. Exact
operator runbook confirmation and passing PNR preflight remain required. No READY
or DEPLOYED claim is made for the requested ecosystem.