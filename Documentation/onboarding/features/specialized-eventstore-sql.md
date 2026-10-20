# Specialized event-store SQL conversion

## Source changes

Four additional stores now use SQL Server through the existing shared event backend:

| Owner | SQL table | Preserved contract |
| --- | --- | --- |
| KoreBank Ledger | `dbo.bankledger_events` | Explicit `memory=True` for tests only; SQL otherwise required; strict event decoder; readiness probe; ambiguous append errors require reconciliation |
| KoreCard Issuing | `dbo.card_events` | Existing repository API and event types; SQL-backed restart replay; invalid persistence fails rather than returning an empty successful stream |
| KoreID Platform | `dbo.identity_events` | Existing identity repository and CQRS projection; `all_streams` rebuilt from durable stream discovery/replay |
| KoreTradeX Platform | `dbo.trade_events` | Required-persistence setting; `durable`/`backend` reporting; existing strict trade decoder |

The bank-ledger destination is intentionally separate from KoreLend's
`dbo.banking_events`. Source-to-destination mapping must be preserved during the
approved migration; this source change does not move records.

Each service packages the shared SQL adapter and Microsoft ODBC Driver 18, uses
pyodbc rather than psycopg, and has a versioned additive schema under
`sql/001_events.sql`. Indexed identifiers are bounded Unicode values; envelopes
remain unbounded JSON. Source lengths, keys, timezone values and replayed state
must be verified before cutover. Startup only probes provisioned schemas.

The shared converter now handles 22 reviewed event-store owners. Existing converted
owners only receive refreshed backend copies; the converter does not reset their
manifests or unrelated changes. KoreTradeX's current SQL secret reference is
`korenet-secrets/KORENET_SQL_CONNECTION_STRING`. The other three new owners use
their service secret's `sqlConnectionString`. All are required references; this
does not prove the secrets exist or identify their production database.

## Validation

| Service suite | Passed | Failed |
| --- | --- | --- |
| Bank ledger | 25 | 0 |
| Card issuing | 41 | 0 |
| KoreID | 26 | 0 |
| KoreTradeX | 32 | 0 |

The specialized SQL Server run passed six checks: actual event replay for each of
the four stores, shared backend replay/slug regression, and SQL packaging consistency
for all 22 reviewed stores. This run did not rerun all 18 previously converted SQL
domain checks; their earlier 20-check acceptance remains separately recorded.

Evidence files:

- `C:/Temp/bank-ledger-sql-tests.xml`
- `C:/Temp/card-issuing-sql-tests.xml`
- `C:/Temp/koreid-sql-tests.xml`
- `C:/Temp/trading-sql-tests.xml`
- `C:/Temp/specialized-sql-replay.xml`

SQL checks use disposable LocalDB databases and actual domain events. They verify
schema reruns, restart replay, stream inventory, stale-version rejection and duplicate
rollback. The identity check also verifies `all_streams`; the bank-ledger check probes
readiness; the trading check verifies SQL durability reporting. No external payment,
bank instruction, identity issuance or production ledger action is submitted.

## Remaining work

This completes the reviewed event-store family, not all estate persistence.
Portal-specific stores, bank-side connectors, ingestors, archivers and other direct
PostgreSQL owners require separate query/schema/data validation. No production
database was migrated and no container was built or deployed during this stage.

Before rollout, confirm destination ownership and schema mapping, provision approved
SQL identity/secret projection, migrate real history, compare identifiers/envelope
hashes/replayed state, validate least privilege and rollback, build immutable images
and use the existing confirmed runbook with passing PNR preflight. Missing approvals
or bank authority must not be fabricated. The prior source-only conversion must not
be represented as an automatically completed production cutover.