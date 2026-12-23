# Service Bus SQL Server Archive

Apply `schema.sql` to the selected SQL Server database through the approved
operator migration process before starting this service. The service performs
no DDL. SQL Server 2016+ is required for the 1700-byte nonclustered key limit
and JSON validation. No PostgreSQL source data is copied by this change.

## Configuration

- `SQL_SERVER`: SQL Server host, normally `tcp:<host>,1433`.
- `SQL_DATABASE`: explicitly selected archive database; no default database.
- `SQL_AUTHENTICATION`: `ActiveDirectoryToken` by default; optionally
  `ActiveDirectoryMsi`, `ActiveDirectoryServicePrincipal` or `SqlPassword`.
- `SQL_USER`: optional client ID in MSI mode; required SQL/application identity
  in password or service-principal mode; prohibited in token mode.
- `SQL_PASSWORD`: required only for password or service-principal modes; supply through an approved
  secret reference. Values are ODBC-brace escaped, never logged.
- `ARCHIVE_TENANT_ID`: mandatory tenant UUID.
- `SERVICE_BUS_NAMESPACE_FQDN` (or `KORENET_SERVICEBUS_NAMESPACE`): required even
  with a SAS connection string; the SAS endpoint must match.
- `ARCHIVE_TARGETS`: existing `topic:subscription` entries; `|DLQ` remains a
  separate archive identity. Bind these subscriptions to the configured tenant.
- `ARCHIVE_QUEUE_TARGETS`: optional queue names for the same lossless archive
  path; `|DLQ` archives that queue's dead-letter subqueue. Queue evidence uses
  the reserved archive entity prefix `queue:` so it cannot collide with topic
  subscription keys.
- `SQL_CONNECT_TIMEOUT_SECONDS` / `SQL_STATEMENT_TIMEOUT_SECONDS`: optional
  timeout overrides for saturated login gateways and large archive batches;
  the defaults are 60 and 120 seconds. `SQL_CONNECT_PARALLELISM` bounds concurrent SQL logins inside one replica (default 2) so mass receiver startup cannot create a login storm.
- `ARCHIVER_TEAMS_WEBHOOK_URL`: optional approved HTTPS notification secret.
  Missing/failed routing is visibly logged. Diagnostics go to
  `korenet-infrastructure-errors`; marked diagnostics do not republish failures
  recursively. The service identity needs send permission for that topic.

The connector always uses Driver 18, encryption and certificate validation.
PostgreSQL connection environment variables are not accepted. Default token
authentication uses DefaultAzureCredential (including federated Workload Identity)
with the SQL scope and ODBC access-token attribute 1256. Tokens are refreshed
through the SDK for each connection and never logged. SQL_USER/SQL_PASSWORD are
rejected in token mode; AZURE_CLIENT_ID selects the approved identity. Explicit
MSI mode requires an IMDS identity available to the ODBC driver.

The deployment template references a required operator-provisioned ConfigMap
`sb-event-archiver-sql` with SQL_SERVER, SQL_DATABASE, ARCHIVE_TENANT_ID and any
non-secret SQL_AUTHENTICATION/SQL_USER settings. No config or secret is created
by this change. The optional dedicated secret `sb-event-archiver-sql-auth` may
provide SQL_PASSWORD and ARCHIVER_TEAMS_WEBHOOK_URL. The existing image tag is unchanged: replace it with the built
SQL Server image digest before applying the template. Never apply SQL settings
to the old PostgreSQL image.

## Storage and Acknowledgements

`railsync.sb_event_archive` is keyed by tenant UUID, namespace, topic,
subscription (including DLQ suffix), and BIGINT sequence number. Every lookup
includes the full key. Binary collation keeps key comparisons case-sensitive.
Subscriptions without tenant tags require an operator-verified single-tenant
binding; this is not a router for mixed-tenant subscriptions. Any present
`tenantId`/`tenant_id` application property must match the configured UUID;
conflicting or malformed tags are rejected before connecting to SQL Server.
Database grants must prevent writes outside the service's authorized scope;
this table does not install row-level security or alter shared permissions.

- Body: exact AMQP DATA bytes -> VARBINARY(MAX), plus SHA-256 hex.
- Enqueue time: timezone-aware ISO text with microseconds -> NVARCHAR(40), plus
  DATETIMEOFFSET(7) using server-side conversion (avoids pyodbc timezone loss).
- Message ID, subject, correlation ID, content type and application properties:
  typed JSON -> NVARCHAR(MAX), preserving null, bytes and scalar types. Consumers
  must decode this typed representation rather than assume plain strings.
- Archive time: SQL Server DATETIMEOFFSET(7) default; not an event timestamp.

SERIALIZABLE with UPDLOCK/HOLDLOCK guards insert-if-absent against racing workers.
Forced delayed durability (or unknown durability state) is rejected before
archive writes; the database must use DISABLED or ALLOWED without opting into
delayed commits. The static schema also rejects FORCED mode.
Duplicates are accepted only if every evidence field matches exactly, including
the bytes themselves, not just the hash. Conflicts roll back and remain
unacknowledged. No evidence is overwritten. Parameter markers are `?` throughout.
Runtime identities require SELECT/INSERT, not UPDATE/DELETE or schema privileges.

One peek-locked message is received at a time, without prefetch, and locks renew
for up to 300 seconds. Commit must succeed before complete. An ambiguous commit,
write failure or conflict causes abandonment; failed completion affects only
that message. Abandon failures are reported, leaving broker expiry/redelivery
to recover. Unsupported AMQP VALUE/SEQUENCE bodies and unsupported property
types are not coerced or acknowledged. Repeated conflicts need human review
before the broker's delivery limit sends them to DLQ. Existing DLQ receivers
remain bound to their DLQ until reviewed; this service never explicitly
dead-letters conflicting evidence.

## Offline Tests

From repository root:

```powershell
python -m pip install -r services/sb-event-archiver/requirements-test.txt
python -m pytest -q -c NUL -p no:cacheprovider --confcutdir=services/sb-event-archiver services/sb-event-archiver/test_archiver.py
python -m compileall -q services/sb-event-archiver
```

Tests use isolated fake adapters; no real Service Bus receive/ack, SQL connection
or production operation occurs. A SQL Server integration test for schema
execution, concurrent key locking, rollback, ODBC roundtrip and selected
authentication remains an operator acceptance requirement. Readiness marks
startup schema reachability only, not ongoing receiver or database health.
