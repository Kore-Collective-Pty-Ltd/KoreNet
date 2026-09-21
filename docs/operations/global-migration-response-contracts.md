# Global Migration Caller Response Contracts

These are caller-side acceptance requirements, not proof that the corresponding server routes exist or that a migration has run.

## Endpoint Configuration

`GlobalTopologyOrchestrator` and `GlobalHydrationOrchestrator` honor the `BaseAddress` of their respective named `HttpClient`. Path prefixes are preserved; trailing slashes are normalized. The default API address is `http://korenet-api.korenet.svc.cluster.local:8080`. User information, queries and fragments are rejected. Endpoint maps are instance-local. Other service, Graph and event endpoints are unchanged.

## Migration Reports

The existing `MigrationOrchestrator` result records define the accepted response fields. All constructor fields are required, using lower-camel-case JSON. Unknown/duplicate fields, null reports and incorrectly typed numbers are rejected.

| Route suffix | Response record | Additional validation |
| --- | --- | --- |
| `migrate-accounts` | `LegacyAccountMigrationResult` | Nonnegative counts; nonempty, unique reported network identifiers; migrated records require a reported network; nondefault timestamp |
| `migrate-currencies` | `CurrencyMigrationResult` | Nonnull arrays with nonempty, unique identifiers; success agrees with all-currencies-migrated; nondefault timestamp |
| `migrate-ledger` | `LedgerMigrationResult` | Nonnegative counts; success requires reported integrity; nondefault timestamp |
| `activate` | `NewSystemActivationResult` | Nonblank system ID; nonnull unique service identifiers; success includes the requested service; all endpoint reports agree on system ID; nondefault timestamp |
| `validate-migration` | `MigrationIntegrityResult` | Nonnegative discrepancies; resolved cannot exceed found; completion requires successful verification and no unresolved discrepancies; nondefault timestamp |

Totals are checked for overflow. Identifier arrays are deduplicated across reports with ordinal comparison. Source timestamps are retained conservatively as the oldest reported timestamp. Activation flags come from reports rather than constants. Whole-system decommissioning and autonomy flags have no attestation in these contracts and are not asserted; `false` in those legacy Boolean fields means not established here, not a change to runtime configuration.

HTTP acknowledgments are no longer converted into migrated/voided record counts, invented currency names or resolved discrepancies. Malformed evidence and request failures propagate. The full workflow stops after the first failed phase and does not start UV, quantum or signing work from its failure handler. Cancellation propagates. No automatic retries or new execution paths are introduced.

## Limitations and Execution Boundary

- Endpoint-reported counts are not deduplicated record-level evidence. Tenant ownership, source/destination mapping, record lineage, endpoint overlap and report freshness require independently verified contracts.
- The legacy monetary result fields have no currency/unit metadata. Their exact decimal sums are not evidence of comparable monetary units, and account plus currency totals may overlap. Do not use these aggregate values as financial proof.
- Request semantics are unchanged, including decommissioning, currency retirement, ledger voiding, activation and validation's `AutoResolve=true`. These methods are not read-only probes. Tests use isolated HTTP doubles and do not submit real operations.
- New failures carry correlation metadata through `IAuditTrail`. That abstraction is log-only without configured persistence; it does not establish Service Bus or Teams delivery. Those integrations and durable server idempotency remain outstanding.
- All concurrent requests in a phase are awaited; failure does not prove that another endpoint did not apply its request. Do not automatically retry uncertain outcomes.
- This release changes callers only. Production rollout still requires a source-bound image, fresh rollback evidence, signed approval, exact runbook confirmation and passing server-side PNR/kill-switch checks. Deploying the code does not authorize running a migration.

## Verification

`Common.Fabric.Tests/GlobalOrchestratorFailureTests.cs` covers response evidence, partial results, overflow, cancellation, phase stopping, failure auditing, endpoint overrides and configuration isolation. Run:

```powershell
& 'C:/Program Files/dotnet/dotnet.exe' test Common.Fabric.Tests/Common.Fabric.Tests.csproj --filter FullyQualifiedName~GlobalOrchestratorFailureTests --nologo --tl:off
```