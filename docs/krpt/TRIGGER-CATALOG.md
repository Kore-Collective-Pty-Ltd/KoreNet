# Trigger Catalog

Use [the existing canonical registry](../../config/krpt/canonical-trigger-catalog.json)
and its [JSON Schema](../../config/krpt/canonical-trigger-catalog.schema.json).
The registry declares intent, not implementation. Unknown contract metadata is
reported as null plus `unspecifiedContractFields` by
[the discovery script](../../Scripts/krpt_discovery.py); it is never auto-filled
with invented policies, owners, evidence or handler success.

## Compiled Inventory

[The compiled inventory test](../../KoreNet.Krpt.Tests/KrptConformanceTests.cs)
enumerates concrete `IKrptTriggerHandler` types in the Common and Reconcile
assemblies and verifies unique catalog membership. It does not instantiate all
handlers, verify DI registration, scan all assemblies, or prove live dispatch.
The [Release receipt](../../KoreNet.Krpt.Tests/TestResults/krpt-implementation-release-20260914.trx)
contains the exact type-to-ID mapping.

| Family | Compiled IDs |
| --- | --- |
| SYSTEM | HEALTHCHECK, READINESS, LIVENESS, DEGRADED |
| CONFIG | DRIFT |
| CRYPTO | VERIFY |
| SCHEMA | VALIDATION |
| OBSERVABILITY | SLO_BREACH, LATENCY_BREACH, ERROR_RATE, METRIC |
| UETR | MATCHED, UNMATCHED, MISSING, INVALID |
| RECON | MATCH, MISMATCH |
| DATA | RETENTION |
| DR | VERIFY, RECONCILE |
| SECURITY | DUPLICATE_EVENT |

Each row expands as `KRPT.<family>.<id>`. The sixteen originally identified
handlers remain represented; none was replaced by a generic handler.

## Added Contracts

`MISSING` requires an authenticated tenant-bound source observation whose value
is null, empty or whitespace. `INVALID` requires a present value rejected by
the existing UUID-text format validator. A valid unequal identifier is still
handled by `UNMATCHED`. These conditions are mutually distinct.

Both additions retain the actual observed value, use bounded input, reject
unbound evidence and unsupported modes, and emit redacted audit records. Their
full required metadata is recorded directly on their canonical entries.
`enabled: true` means source-enabled fixed routes, not deployed or verified.

## Candidate Decisions

- Do not introduce `BANK.NODE_DISCOVERY` as an alias for `BANK.DISCOVERED`; bank participation workflows are not node health observations.
- Do not rename the existing `SYSTEM.START`/`STOP` declarations to STARTUP/SHUTDOWN without a verified producer contract.
- Do not equate legacy cryptographic receipt tokens, OmniView events or repair records with canonical runtime triggers. The registry records these collisions under `legacyAliases`.
- Do not create mint/burn/settlement success handlers from declarations alone. Exact domain transitions, evidence and authorization adapters are required.
- Remaining baseline names have not all received individual applicability decisions. They are unresolved, not rejected or implemented by this pass.