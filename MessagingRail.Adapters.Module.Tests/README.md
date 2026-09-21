# Messaging Rail Read Contracts

Run `dotnet test MessagingRail.Adapters.Module.Tests/MessagingRail.Adapters.Module.Tests.csproj`.

This component suite compiles the production gateway and its minimal shared
contracts directly. All HTTP calls use an in-process handler; no bank, ledger,
credential store, or production endpoint is contacted. It does not replace the
full module build or authenticated deployment tests.

Covered behavior:

- Health performs a bounded backend GET. PASA/RTGS connector health checks
  `/health/ready` and requires `status=ready`, `ledger=true`, `signer=true`.
- Every health response states `bankConnectivityVerified=false`. Connector
  readiness is not bank admission, acceptance, or settlement.
- Unconfigured noninstitutional rails cannot borrow the RTGS connector's health.
- Ledger failures and malformed responses return errors, not successful empty
  lists. A valid empty array still returns a successful empty array.
- Details and UETR correlation use the connector's exact lookup endpoint and
  verify the returned rail and UETR.
- Identifiers, amount, currency, state, reference and creation timestamp come
  from the returned record. Direction is unknown; value date is null when not
  supplied. `receivedAt` uses ledger `createdAt`, disclosed by metadata.

Queries support UETR, reference, message type, date range and result limits. UETR
queries use exact lookups, including records outside the latest list window.
Date filters compare recorded ledger creation timestamps; date-only bounds use
UTC and an inclusive final day. Timestamp bounds require an explicit offset.
Unknown or repeated filters and invalid limits return HTTP 400.

Limits: institutional list fallback is bounded to 500 rows, matching the existing
connector list API. A full window plus filters or a request exceeding 500 rows
returns `ledger_query_coverage_incomplete`, never an unsupported absence claim.
This change does not implement pagination, change submission
endpoints, grant execution rights, alter bank authentication, or resolve every
repository audit finding. The legacy PayShap submission actions that manufacture
submission responses remain a separate open defect. No rollout is implied by
these source tests.