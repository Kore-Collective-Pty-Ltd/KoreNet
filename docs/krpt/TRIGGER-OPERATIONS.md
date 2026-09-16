# Trigger Operations

## Validation Commands

From the repository root, using the installed .NET 10 SDK and Python environment:

```powershell
dotnet test KoreNet.Krpt.Tests/KoreNet.Krpt.Tests.csproj --configuration Release --tl:off
python -m pytest tests/test_krpt_discovery.py -q
python Scripts/krpt_discovery.py --out artifacts/krpt/implementation-20260914
dotnet list KoreNet.Krpt.Tests/KoreNet.Krpt.Tests.csproj package --vulnerable --include-transitive
dotnet build KoreNet.API/KoreNet.API.csproj --tl:off
```

The [CI workflow](../../.github/workflows/fail-closed-tests.yml) includes a separate
catalog/schema validation job. Local success does not establish remote CI success.

## UETR Controls

Both new routes accept `KrptUetrObservation`: value, evidence reference, source
system, organization, entity and UTC observation timestamp. Null `value` is
permitted so the missing-field assertion can inspect it; other required context
must be present. Preserve supplied values. Use real records when operating the
endpoint; do not submit test identifiers as production evidence.

The routes reuse `Krpt:Uetr:TeamsChannelId` and the existing publisher registration
in [Program.cs](../../KoreNet.API/Program.cs). Missing channel configuration or
audit delivery prevents a successful response. Credentials must remain in the
existing managed configuration path and never appear in request logs.

## Failures and Replay

HTTP 422 means the supplied assertion was not supported or its evidence failed
validation, not that a payment failed. HTTP 403 means tenant binding was rejected;
503 indicates catalog contract drift. Audit errors can mean delivery is ambiguous.
Repeated requests can produce repeated audits; no persistent HTTP deduplication
or automatic retry is provided by this addition.

A consumed approval nonce remains consumed after handler failure. Reconcile the
outcome before requesting a fresh authorization. Never bypass the governed
execution service or reuse a signed approval for another action.

## Metrics and Release

`KoreNet.Krpt.Dispatcher` exposes trigger, success, failure and blocked counters
plus duration in seconds. Labels are bounded to canonical IDs or `unknown`;
tenant, correlation, raw UETR and user input are not metric labels. Exporter
wiring and alert thresholds require production acceptance evidence.

No release was performed. The API build blocker and acceptance gaps must be
resolved before a rollout proposal. Rollback must use the previously verified
artifact through existing release controls; no rollback target was invented.