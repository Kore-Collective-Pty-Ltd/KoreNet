# Trigger Test Matrix

Verification on 2026-09-14 is local and non-submitting.

## Latest Integrated Verification

- [Parallel integration Release receipt](../../KoreNet.Krpt.Tests/TestResults/krpt-parallel-integrated-20260914.trx): 6,793 passed, zero failed/skipped, including PostgreSQL container tests.
- Parent API Debug build: zero errors, four warnings. The missing-source failure recorded below has been resolved.
- Seven catalog/discovery tests passed after parallel metadata integration.
- [Signature runtime tests](../../KoreNet.Krpt.Tests/KrptSignatureFailureRuntimeTests.cs) exercise actual RSA producer/controller/audit flow, refusal, cancellation and tenant isolation.
- [Outbox registration tests](../../KoreNet.Krpt.Tests/KrptUetrOutboxRegistrationTests.cs) and [integration tests](../../KoreNet.Krpt.Tests/KrptUetrOutboxIntegrationTests.cs) cover tenant binding, explicit acceptance, bounded replay and disabled-by-default activation.

No broker/Teams production delivery or complete-domain acceptance is implied.
The table below retains the earlier pass receipt.

| Check | Evidence | Result | Limitation |
| --- | --- | --- | --- |
| Full KRPT Release suite | [TRX](../../KoreNet.Krpt.Tests/TestResults/krpt-implementation-release-20260914.trx) | 6,683 passed; 0 failed/skipped | Not repository-wide or live integration acceptance |
| Compiled handler inventory | [Conformance tests](../../KoreNet.Krpt.Tests/KrptConformanceTests.cs) | 21 unique IDs across two assemblies; 517 declarations | Other assemblies and live host activation not proven |
| Catalog schema/discovery | [Python tests](../../tests/test_krpt_discovery.py) | 7 passed | Source matching is not semantic completeness |
| UETR conditions and routes | [Field tests](../../KoreNet.Krpt.Tests/KrptUetrFieldValidationTests.cs) | Included in full suite | Local controller/sink doubles, not bank evidence |
| Approval nonce lifecycle | [Approval tests](../../KoreNet.Krpt.Tests/KrptApprovalGateTests.cs) | Refusal preserves nonce; successful dispatch consumes once; concurrent replay refused | Process-local store and test verifier |
| Existing UETR/reconciliation/host checks | [Test project](../../KoreNet.Krpt.Tests/KoreNet.Krpt.Tests.csproj) | Included in full suite | Supplied-evidence tests do not prove live reconciliation |
| Python syntax and CI YAML | AST parse and YAML parse | Passed | Pylance tool unavailable in this session |
| Editor diagnostics | Touched registry/dispatcher/approval/test/CI files | No errors reported | Not repository-wide static analysis |
| NuGet advisory check | dotnet list package --vulnerable --include-transitive | No vulnerable packages reported for test project | Advisory database snapshot; not whole-estate audit |
| Actual API build | [API project](../../KoreNet.API/KoreNet.API.csproj) | BLOCKED | Fabric.Data references two missing source files |

The first Release run exposed an empty-notes compatibility regression introduced
by stricter parsing. The loader was narrowed and the complete Release suite rerun
successfully. The receipt linked above is the successful replacement run.

Financial atomicity, value conservation across real stores, broker retry/DLQ,
cross-replica replay, source authentication, live Sentinel policy and bank status
transitions remain unverified. No successful local assertion upgrades those gates.