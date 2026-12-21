# Knowledge graph and non-Omega SQL conversion

## Converted source owners

- Enterprise Knowledge Graph uses the SQL Server adapter, SQL-named configuration,
  pyodbc dependency and ODBC Driver 18 container packaging. Nodes and edges are
  saved through locked upserts in one serializable transaction. ODBC result sets
  are drained before commit so deferred constraint errors cannot be lost.
- 18 reviewed non-Omega event stores use a shared SQL Server event-store implementation
  packaged into their existing service-local containers. Public repository APIs
  remain unchanged. SQL appends commit before event publication; replay reads
  durable events and validates aggregate identity and contiguous versions.
- Tenant registration slugs are persisted with their registration event and
  protected by a filtered unique index. Restart does not lose slug ownership,
  and competing duplicate registrations cannot both commit.

The group includes KorePay, Tenant Platform, KoreBilling, KoreChain Settlement,
KoreCollateral, KoreCollect, KoreCustody, KoreFees, KoreFX Treasury, KoreGL,
KoreInsure, KoreLend Platform, KoreLimit, KorePricing, KoreRecon, KoreReg,
KoreTax and SARS eFiling.

SARS eFiling retains its distinct envelope: `data`, declaration event names and an
ISO timestamp string. An explicit SARS codec restores that exact representation,
validates known event types and requires timezone-qualified timestamps. The SQL
replay checks construct events with the real `DeclarationCreated` factory rather
than assuming every domain has subclass-based events. The SARS manifest requires
`sqlConnectionString`; the old PostgreSQL secret key is not a fallback.

The shared event backend has an explicit allow-list for these event tables.
It is not a compatibility wrapper that redirects arbitrary PostgreSQL queries.
Other event-store owners must be reviewed and tested before adopting it.

## Schema contracts

Graph tables are `dbo.ekg_node` and `dbo.ekg_edge`. IDs and endpoints are bounded
Unicode identifiers of 256 characters, names 512 characters and type labels 64
characters. JSON labels/properties remain unbounded and are validated with
`ISJSON`. A persisted lowercase name column supports the name index. Edge foreign
keys prevent orphaned endpoints. Production source data must be checked against
these lengths and relationships before migration; no truncation is permitted.

KorePay and Tenant Platform target `dbo.pay_events` and `dbo.tenant_events`.
Aggregate/event/correlation IDs are 128 characters, event types 256, tenant slugs
64. Event envelopes remain `nvarchar(max)` with JSON validation. Exact key
collation, positive stream versions, unique event IDs and stream primary keys
protect identity and append order. These are reviewed destination contracts,
not proof of source/destination data parity.

Each service's `sql/001_*.sql` migration is additive and rerunnable. Runtime startup
probes provisioned tables; it does not apply DDL. Preserve populated graph and
event history during rollback. No destructive automated rollback is provided.

## Configuration and runtime boundaries

`KORENET_SQL_CONNECTION_STRING` selects SQL persistence. KorePay/Tenant Platform
manifests require their existing service secret's `sqlConnectionString` key.
Those references do not establish that the SQL credentials are provisioned.
Legacy PostgreSQL-only event-store settings are rejected rather than silently
falling back to memory. Unconfigured development event storage remains volatile.
Configured SQL startup/replay/append failures propagate and use existing error
routing. Successful unit tests are not evidence of live EventBus or Teams delivery.

Graph load preserves the original graph-projection semantics. Saved snapshots
upsert records; they do not delete absent records automatically. No payment,
settlement, bank instruction, RBAC grant, agent authority or production schema
was changed by the isolated tests.

## Local verification

The complete knowledge-graph suite passed 19 tests, including an isolated SQL
upsert/reload/JSON preservation test and failed-edge transaction rollback.
Evidence: `C:/Temp/knowledge-graph-sql-tests.xml`.

KorePay's existing service suite passed 64 tests; Tenant Platform's passed 25.
Evidence: `C:/Temp/korepay-sql-switch.xml` and
`C:/Temp/tenant-platform-sql-switch.xml`.

Additional SQL checks exercise the actual domain-event types in separate
processes, migration reruns, replay, stale versions, persistent slug lookup,
duplicate identity/slug rollback and parsed container/manifest wiring.
Evidence: `C:/Temp/nonomega-sql-tests.xml`.

The completed expanded replay run passed 20 checks with zero failures, errors or
skips. These include all 18 actual domain-event codecs, packaging consistency and
the shared SQL backend regression. The saved per-service JUnit results independently
confirm 816 passing tests across the 18 converted services, with zero failures,
errors or skips. These results are local validation only, not production data parity
or deployment evidence.

## Remaining scope

This is not a completed estate migration. Other non-Omega PostgreSQL stores,
portal-specific queries, bank-ledger integrations and their source datasets
remain separate conversion owners. The earlier Omega report-family conversion
does not imply that these remaining stores are SQL-backed.

Before deployment: measure source data lengths, map approved destination schemas,
copy actual records through the approved migration path, verify key sets and
envelope/property hashes, validate replay and isolation, build immutable images,
configure SQL identity and obtain the registered rollout's operator confirmation
and PNR preflight. No production deployment or data cutover was performed here.