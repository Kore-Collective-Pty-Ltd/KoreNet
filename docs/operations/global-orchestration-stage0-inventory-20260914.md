# Global Orchestration Stage 0 Inventory

Status: SOURCE INVENTORY RECORDED / CLUSTER AND DATABASE SERVER IDENTITIES CORROBORATED / DECLARED SERVICE INVENTORY RECORDED / LIVE CONTRACT AND DATABASE SCHEMA INVENTORY PENDING.
Date: 2026-09-14. CorrelationId: 2f330cd7-41a8-4f52-b60a-8e373588bd65.
Authorization: owner requested Stage 0 read-only inventory.
No orchestrators invoked, secrets read, business records queried, or infrastructure
changed. Read-only database metadata queries are recorded below. This document is
not an execution packet or a certification.

## Scope And Data Examined

Local source inspection for the [governed proposal](global-orchestration-governed-proposal-20260913.md),
in the requested order: migration -> topology -> hydration. Findings describe the
working-copy source examined, not a deployed binary or all possible consumers.

| Surface | Source | Owning abstraction / behavior |
| --- | --- | --- |
| Global migration | [MigrationOrchestrator.cs](../../Common.Fabric/Services/MigrationOrchestrator.cs) | `IMigrationOrchestrator`; full migration includes account, currency, ledger and activation operations. Not a schema-only runner. |
| Global topology | [GlobalTopologyOrchestrator.cs](../../Common.Fabric/Services/GlobalTopologyOrchestrator.cs) | `IGlobalTopologyOrchestrator`; merge, sync, integration, stages, search and health. |
| Global hydration | [GlobalHydrationOrchestrator.cs](../../Common.Fabric/Services/GlobalHydrationOrchestrator.cs) | `IGlobalHydrationOrchestrator`; source merge, ledger/account sync, integration, stages and readiness. |
| Registration | [DependencyInjection.cs](../../Common.Fabric/DependencyInjection.cs) | Scoped registrations for the three interfaces. Registration alone does not prove invocation. |
| API workflow | [MigrationOrchestrationController.cs](../../KoreNet.API/Controllers/MigrationOrchestrationController.cs) | `/api/v1/migration/orchestration`; uses `IMigrationOrchestrationService`, not the three interfaces above. |
| API workflow engine | [MigrationOrchestrationService.cs](../../KoreNet.API/Services/MigrationOrchestrationService.cs) | Orders supplied workflow steps and calls user validation, fraud, Fabric DB and fleet services. Not evidence of the requested three-stage global sequence. |
| Fabric DB bridge | [FabricDbMigrationOrchestrator.cs](../../KoreNet.API/Services/FabricDbMigrationOrchestrator.cs) | Starts `Scripts/run_migration_orchestration.py`; forwards verify/skip/probe options. Do not invoke as read-only based on its name. |

## Verified Findings

Confidence: High for the cited source statements; deployed behavior not assessed.

- Exact interface-name search over C# source in `Common.Fabric` and `KoreNet.API`,
  excluding `bin` and `obj`, found declarations/implementations and DI registrations
  only. No other interface-name references were returned in that scope. Reflection,
  concrete-class callers and other projects are not ruled out.
- `ExecuteMigrationWorkflowAsync` writes cached state under `migrationId`, containing
  `stepName` and `stepResult`. `GetWorkflowStatusAsync` reads using `orchestrationId`
  and expects `stepsCompleted`, `totalSteps`, `currentStep`, `status`, `startedAt`.
  The visible producer/reader contract differs; runtime impact needs a focused test.
- `PauseWorkflowAsync`, `ResumeWorkflowAsync` and `CancelWorkflowAsync` log and audit,
  then return true. Their inspected bodies do not signal the running loop, change
  persisted workflow state or cancel a token. They cannot substantiate a stop gate.
- The API engine's biometric and blockchain cases assign `completed` and `anchored`
  strings without invoking the corresponding injected services in those cases.
  Unknown step types retain the initialized success flag and return `ACCEPTED`.
  These outcomes are not evidence of performed migration or blockchain anchoring.
- The API engine can continue a failed step when `ContinueOnFailure` is true and
  later return top-level `Success=true`. That is incompatible with the proposal's
  mandatory stop-on-failure sequence unless a separate controller enforces it.
- The Fabric DB bridge treats subprocess exit code zero as success; a parsed
  evidence report is optional. Validate evidence separately before stage advancement.

The prior proposal's global-class findings remain release blockers pending repair
and re-verification: destructive/bypass migration intent, unchecked integration
responses, and stage success reporting that does not establish record-level results.

## Additional Python Migration Entry Point

Source: [orchestrate_migrations.py](../../Scripts/orchestrate_migrations.py),
`CONN_STRING_ENV_VARS`, `EXPECTED_PHYSICAL_DATABASE`,
`assert_expected_database`, `MigrationOrchestrator.apply_revision` and `run`.
Inspected on 2026-09-14; confidence High for source behavior, not live execution.
This registry-driven schema runner is distinct from both the shared C# global
migration orchestrator and the API's Fabric DB subprocess wrapper.

- Logical targets are `fabric`, `entities`, `persistence`, `onboarding`,
  `topology`, `swift`, `crm` and `korenet`. Each allows generic connection-setting
  fallbacks. The explicit physical-name map constrains only `fabric` to
  `korenet_fabric`, `entities` to `korenet_entities`, and `crm` to `korenet_crm`.
  These are source expectations, not approved live database selections.
- `assert_expected_database` returns without rejecting when the target is not
  mapped or the database name cannot be parsed. It does not attest the connected
  server, `current_database()`, or application tenant. Thus the source checks
  cannot independently establish correct live target binding.
- In `apply_revision`, dry-run returns `PLANNED` before connection resolution.
  However, construction loads migration modules, and `apply_revision` calls
  `up()` or `down()` before that return. No dry-run was invoked in this inventory;
  all imported modules and generators would require side-effect review first.
- Normal execution calls `_ensure_history_table` before `_is_applied`; that
  helper issues CREATE TABLE and ALTER TABLE. A normal invocation is not a
  read-only way to discover migration history, even for an applied revision.
- `run` checks phase failures after processing the phase. Its sequential loop
  and per-target list comprehension do not stop immediately on a returned FAILED
  revision. `ABORTED_NO_CONN_STRING` contributes to the final failed summary but
  is not included in the phase's FAILED-only stop check. Do not treat the final
  status as evidence that dependent work was prevented.

Independent validation for this addition uses Python AST inspection of the source
configuration and control-flow ordering without importing the runner or migration
modules. No runtime migration behavior, SQL connectivity or deployment mapping is
claimed. Next database evidence must come from an approved metadata-only reader
or operator-provided metadata export, not this runner's normal execution path.

## Declared Targets: Not A Live Allow-List

All addresses below are source literals, not confirmed services or approved destinations.
The namespace encoded in these literals is `korenet`; no cluster or tenant binding
can be established from a cluster-local DNS suffix alone.

| Orchestrator | Declared service hosts (HTTP) |
| --- | --- |
| Topology | `korenet-api`, `korenet-koremesh`, `korenet-satellite-mesh`, `korenet-koretunnel`, `korenet-korebridge`, `korenet-blockchain-server`, `korenet-sentinel`, each under `.korenet.svc.cluster.local` |
| Hydration | `korenet-api`, `korenet-treasury`, `korenet-korevault-ledger`, `korenet-koresettlement`, `korenet-korevault`, `korenet-accounts`, each under `.korenet.svc.cluster.local` |
| Both | EventHub: `http://korenet-eventhub.korenet.svc.cluster.local`; Teams webhook: `http://korenet-teams-webhook.korenet.svc.cluster.local`; Graph bridge: `https://api.korenet.cloud/api/v1/graph` |

Topology region tokens: `ZA_PRIMARY`, `EU_WEST`, `EU_CENTRAL`, `US_EAST`, `US_WEST`,
`UK_SOUTH`, `APAC_SOUTHEAST`, `AFRICA_EAST`, `AFRICA_WEST`, `MIDDLE_EAST`,
`LATAM_SOUTH`, `OCEANIA`. These are not verified cloud regions or deployed clusters.

Hydration target categories include account classes (nostro, vostro, treasury,
settlement, escrow, correspondent, liquidity), ledger classes, vault pairings,
corridor entities, rail mappings and toggle states. Categories are not concrete
record IDs, database names, source provenance or permission grants.

## Data Limitations And Unknowns

No deployed endpoint schema, tenant routing, database ownership, workload identity,
record counts, backup/restore evidence, audit delivery or real source lineage was
retrieved. Absence of a caller in the bounded text search does not prove universal
unreachability. The controller's effective authorization depends on global ASP.NET
configuration and requires separate validation; route declarations do not prove
anonymous access. Source success labels are not operational completion evidence.

## Method And Independent Validation

Read method bodies and direct controller/service dependencies; cross-check exact
interface references against DI registrations. Inspect caller and callee separately
for API workflow routing and the Fabric DB subprocess bridge. Validate local links
and source anchors, and compute SHA-256 fingerprints of the examined files without
importing applications or invoking their methods. No financial calculations or
live-record statistics are reported.

SHA-256 fingerprints of the examined working-copy files (not build digests):

| Source | SHA-256 |
| --- | --- |
| Global migration source linked above | `1065f93b2b33d04b0e21667cd3ab0dc652bf503c64ec385da290bf2f5d384735` |
| Global topology source linked above | `e1c25b7dbf8ea365c3bf1a293d23054183ec1f3b65977e20fff23c297e7fb9d4` |
| Global hydration source linked above | `4f3d4b5adbb578781c16741c2624c934d036e0a509d2dd82d9839781e13e9132` |
| Registration source linked above | `23cb9ef4d1a94adb198f3580cd729fde9a4a1bff73e206a407ee684947037e3a` |
| API workflow controller linked above | `a539f9f2682ca7be9eff0cb01f7a52f1940fee0ac522ec9e9cdd662c9aeccc90` |
| API workflow engine linked above | `57a2d72fac7c33e668e187607dc0299d996c14f4943687e32f5eeee6aaea8eb7` |
| Fabric DB bridge linked above | `222d8aa0317d94b331935a5f6a62fbb4724d02bd400499235265d9f753be48db` |

## Next Read-Only Batch

### Approved Resource Scope And CSV Corroboration

Owner supplied tenant `c44685be-fd01-4433-a3b6-c46d3e11b82c`, context
`akskoreneet`, and the external inventory file
`C:/Users/BryanMaiden/Downloads/AzuremanagedClusters.csv`.
CSV SHA-256: `afe6816944c393d42eb4dd4d6b5fd51c816b305625d69dba3affa0b8ec60e8ef`.
Structured CSV parsing returned exactly one case-sensitive `NAME=akskoreneet`
match. Its resource link identifies:

`/subscriptions/5ebb02ce-71f3-409b-91d3-e33bd7352b03/resourceGroups/korenetprod/providers/Microsoft.ContainerService/managedClusters/akskoreneet`

The supplied row reports East US, Running and Kubernetes 1.32.6. These are
exported snapshot values; the CSV contains no export timestamp or tenant-ID
column, and blank fleet/namespace fields do not prove those features are absent.
Other CSV rows are not added to the approved cluster scope.

Read-only Azure `aks_cluster_get` for this exact resource returned the same
resource ID and `location=eastus`, with managed-identity tenant
`c44685be-fd01-4433-a3b6-c46d3e11b82c`. Its FQDN was
`akskorenee-korenetprod-5ebb02-z4laedmz.hcp.eastus.azmk8s.io`.
The hostname from non-raw, minified kubeconfig for `akskoreneet` matched that
FQDN exactly. No credential values were displayed or used as report evidence.

Confidence: High for the observed CSV/resource/context correspondence.
The managed-identity tenant is not an attestation of effective Kubernetes user
authorization or application data isolation. Database scope, workload contracts
and tenant filtering remain unverified. This resolves the cluster selection
input only; no migration, topology or hydration method was invoked.

Continue read-only discovery within the approved tenant and `akskoreneet` context:

1. List services/endpoints and workload image metadata for the declared targets,
   projecting out environment values and Secret contents.
2. Identify actual controller routes and effective auth/tenant requirements; use
   bounded approved GETs only after reviewing their side effects.
3. Inventory database names, schema/migration versions and source/destination owners
   through authorized metadata interfaces; no row extraction or mutations by default.
4. Produce a hashed target allow-list and gap matrix linking declared targets to
   observed runtime evidence. Mark missing access UNKNOWN rather than absent.

No migration, topology merge/sync, hydration, runbook registration or live execution
is authorized by Stage 0. Do not reuse NCD approvals. Proceed to rehearsal planning
only after targets and source ownership are established; retain the proposal's
separate approval and recovery requirements for any later mutation.

## Live Service Inventory: Approved Context

Read-only observation on 2026-09-14, context `akskoreneet`, namespace `korenet`,
within approved tenant/resource scope above. Kubernetes queries projected only
names, UIDs, types, selectors, ports, EndpointSlice conditions and workload image/
replica metadata. No Secrets, environment values, pod exec or application records
were requested. Source-declared addresses remain those recorded above; the running
assembly's configuration was not inspected.

An exact-name Service query with `--ignore-not-found` returned only `korenet-api`.
An independent namespace Service-name listing corroborated that result. These
declared exact names were not listed in this namespace at observation time:

```text
korenet-koremesh
korenet-satellite-mesh
korenet-koretunnel
korenet-korebridge
korenet-blockchain-server
korenet-sentinel
korenet-treasury
korenet-korevault-ledger
korenet-koresettlement
korenet-korevault
korenet-accounts
korenet-eventhub
korenet-teams-webhook
```

This is evidence about exact Service objects in this namespace, not proof those
capabilities are absent from the cluster or that an application invoked these URLs.
Do not automatically repoint calls to similarly named services.

### API Service And Workload

- Service `korenet-api`, UID `c0b3ce27-e70e-47ce-a80c-642ce4f3fd9e`, is ClusterIP,
  exposing HTTP `8080 -> 8080`. The source HTTP URLs omit the port and would request
  port 80. The declared URL and observed service port therefore do not match.
- Selector: `app.kubernetes.io/instance=korenet-api`,
  `app.kubernetes.io/name=korenet-api`.
- EndpointSlice `korenet-api-dz486` reports HTTP 8080 and pod targets
  `korenet-api-bc54f89d4-z9slv` and `korenet-api-bc54f89d4-tpvm8`, each
  `ready=true`, `serving=true`, `terminating=false`.
- Matching Deployment `korenet-api`, UID `e6af6700-452f-4d38-a09b-07d6668ffa16`,
  reports generation/observedGeneration 18/18, desired/ready replicas 2/2.
  Container `korenet-api` image:
  `korenetsacr.azurecr.io/korenet/api:20260816-a4aa62f5d682`.
- Readiness conditions and a deployment image tag do not prove the internal
  migration/topology/hydration routes exist, validate tenant scope or return
  authoritative records. Running pod image digests were not collected in this batch.

### Candidate Services: Not Approved Replacements

| Observed Service | UID | HTTP service port -> target | Qualification |
| --- | --- | --- | --- |
| koremesh | afa426d8-9f9e-466d-92f0-b10116ccc8df | 80 -> named http | Selector instance/name koremesh; contract unverified |
| korebridge | 01a3dbac-10ad-4305-97fc-e5e2ba0e7964 | 8008 -> 8008 | Selector instance/name korebridge; not port 80 |
| koretunnel | ec7f0a66-3464-48c7-b726-03647d234710 | 80 -> named http | Selector instance/name koretunnel; contract unverified |
| satellitemesh | 3008fa7d-2a9c-4e21-b3c9-80624242b05a | 80 -> 8080 | Selector instance/name satellitemesh; contract unverified |
| korenet-akskoreneet-treasury | 9948224a-61df-4161-b047-022fc6dca0e6 | 80 -> 8080 | Instance korenet-akskoreneet, name treasury |
| korenet-akskoreneet-korevault-ledger | 12571c23-0db8-4453-99ba-e22494cca5f4 | 80 -> named http | Instance korenet-akskoreneet, name korevault-ledger |
| korenet-akskoreneet-accounts-orchestrator | 08044443-311a-4739-8aee-b0219b00001a | 8080 -> 8081 | Instance korenet-akskoreneet, name accounts-orchestrator |
| koresettlement | ee36f278-1d3f-46fd-8d74-cd079bb8606d | ExternalName, no ports returned | Alias to koresettlement.default.svc.cluster.local; target not inspected |

The candidate selection is based on name similarity only. None has been substituted
for the declared target, health-probed through application code or approved for writes.

### Verification Method And Remaining Gates

Exact Service results were cross-checked against a separately retrieved namespace
listing. API selectors were followed to a Deployment and EndpointSlice. The alias
type and target were verified with a separate `get service koresettlement` query.
Confidence is High for observed Kubernetes metadata, not application compatibility.

Runtime reconciliation is blocked on exact application route contracts, tenant/auth
enforcement, source ownership, workload digest provenance and database selection.
Next steps: inspect the API's implemented routes read-only, validate candidate owners
and aliases, and obtain approved database identities for metadata-only inspection.
Do not run a migration, call POST integration/search helpers, alter DNS/ports, or
infer a schema from a service name. No live mutation or certification performed.

## Updated Conclusion

### Application Contract Review And Verification-Mode Boundary

Read-only source follow-up on 2026-09-14:

- Literal searches for `internal/topology` and `internal/hydration` in C# and
  Python source under `Common.Fabric`, `KoreNet.API` and `services` returned only
  the outbound calls in the two global orchestrators. A narrower search of
  `KoreNet.API/Controllers` for single-line `Route(...)` attributes containing
  topology/hydration returned no matches. These bounded searches did not locate
  handlers; they do not exclude dynamically composed routes, other projects or
  implementations in deployed images. Do not claim live 404s without runtime evidence.
- The [Fabric DB bridge](../../KoreNet.API/Services/FabricDbMigrationOrchestrator.cs)
  independently forwards `VerifyOnly` and `ProbeOrchestrate` options to the
  [migration wrapper](../../Scripts/run_migration_orchestration.py). The wrapper
  uses `FABRIC_DB_CONN` to select host/database/user and performs a preflight
  `SELECT current_database(), current_user`; no concrete approved database can
  be inferred from the variable name or documentation example.
- In the wrapper, `--verify-only` skips `phase_apply`, but the independent
  `--probe-orchestrate` flag still calls `phase_probe_orchestrate`. Therefore
  verify-only plus probe is not an acceptable Stage 0 invocation.
- The [orchestrate-all probe](../../Scripts/probe_sovereign_orchestrate_all.py)
  loads signing inputs, attempts token generation, includes sovereign override
  headers, and calls `requests.post` on `/api/v1/sovereign/stack/orchestrate-all`.
  This is an execution-facing POST, not read-only metadata discovery. It was
  inspected as text only and was not imported or run.

Confidence: High for these source-level branch and call relationships; runtime
route availability and database wiring remain UNKNOWN. No settings or gates were
altered. Even a SELECT-based verifier requires a reviewed metadata query set,
approved actual database identity, read-only transaction/session limits and
credential-safe output before use. Do not extract a secret simply to infer scope.

The named global components exist in source, but this inventory does not establish
an executable, governed chain between them. Source-level integration and control
gaps are identified. Global readiness remains NOT_ASSESSED until the runtime scope
and evidence are supplied and validated.

### Observed API Database Configuration References

Read-only Deployment metadata for `korenet/korenet-api` returned UID
`e6af6700-452f-4d38-a09b-07d6668ffa16`, matching the earlier workload observation.
Only reference names and keys were projected; environment values were not read.

| Environment setting | Secret reference | Key |
| --- | --- | --- |
| DATABASE_CONNECTION_STRING | korenet-secrets | database-connection-string |
| ConnectionStrings__FabricDb | korenet-secrets | postgres-connection-string |
| ConnectionStrings__PostgresConnection | korenet-secrets | postgres-connection-string |
| ConnectionStrings__Default | korenet-secrets | postgres-connection-string |
| POSTGRES_CONNECTION_STRING | korenet-secrets | postgres-connection-string |
| ConnectionStrings__GenesisDb | korenet-secrets | postgres-connection-string |
| GENESIS_DB_CONNECTION_STRING | korenet-secrets | postgres-connection-string |

The deployment imports `korenet-topology-hydration` and `korenet-uv-hydration`
ConfigMaps with no prefix. A separate key-name-only query of their data and
binaryData fields returned no `FABRIC_DB_CONN`. The explicit environment-name
projection also did not list that key. Thus these inspected Kubernetes declarations
do not supply the variable consumed by the Python migration wrapper; image defaults,
mounted files, dotenv loading or runtime injection were not examined and may differ.
Do not infer that the variable is absent inside the running process.

Sharing a Secret key reference does not independently establish the database host,
database name, schema, application usage or connection success. No Secret object
was read and no database connection was attempted during that Kubernetes inspection. Flag keys such as
`ACCOUNTS_ALIGNED`, `VAULTS_ALIGNED` and `TOPOLOGY_HYDRATION_ENABLED` are configuration
names, not proof that accounts, vaults or topology are aligned or hydrated.

Next database input: approved server/resource ID and actual database name(s), with
an authorized read-only metadata interface. Do not send passwords or connection
strings in chat. Database metadata inventory remains pending those identities;
neither the example `korenet_fabric` nor the `FabricDb` setting name is a verified
live database selection.

### Approved Server: Management-Plane Discovery

Owner supplied `korenetprog` for Stage 0. Read-only Azure resource queries on
2026-09-14 confirmed:

- Subscription `5ebb02ce-71f3-409b-91d3-e33bd7352b03` is Enabled and belongs to
  approved tenant `c44685be-fd01-4433-a3b6-c46d3e11b82c` (`az account show`).
- Server resource:
  `/subscriptions/5ebb02ce-71f3-409b-91d3-e33bd7352b03/resourceGroups/korenetprod/providers/Microsoft.DBforPostgreSQL/flexibleServers/korenetprog`.
- `az postgres flexible-server show` reports FQDN
  `korenetprog.postgres.database.azure.com`, PostgreSQL version `18`, state `Ready`.
- `authConfig.activeDirectoryAuth=Disabled`, `passwordAuth=Enabled`,
  `authConfig.tenantId=null`. Subscription tenant correspondence is established;
  the null database-auth tenant is not evidence of a different subscription tenant.

The management-plane database resource listing includes `korenet_fabric`,
`korenet_api`, `korenet_accounts`, `korenet_accounts_orchestrator`, `korenet_ledger`,
`ledger_finality`, `korenet_ledger_finality`, `korenet_reconcile` and `koreops`.
This is a selected candidate list, not the complete server catalogue. Separate
`db show` requests corroborated `korenet_fabric` and
`korenet_accounts_orchestrator` at this server's `/databases/<name>` resource IDs.
Confidence: High for returned resource identity and configuration metadata.

No SQL login, table/schema query, row read, Secret access or authentication change
was performed during management-plane discovery. `Ready` is Azure server state, not proof of client connectivity or
migration readiness. These resource names do not establish that the observed API
deployment uses any of them or that their records belong to the approved tenant.
The prior unknown server input is now resolved. Workload mapping, database choice
for each migration lane, schema versions and least-privilege SQL access remain
pending. Do not enable Entra authentication or retrieve a password merely to
complete this inventory. A separately authorized read-only connection or an
operator-provided metadata export can supply the next evidence without exposing
credentials in chat.

### Read-Only Database Metadata Follow-Up

On 2026-09-14 the existing `postgres_query` service returned
`current_database()=korenet_fabric`, `transaction_read_only=on` and
`server_version=18.6`. CorrelationId:
`2f330cd7-41a8-4f52-b60a-8e373588bd65`. This resolves the availability of a
credential-safe metadata reader for its configured database only. It does not
independently bind that connection to the approved `korenetprog` ARM resource,
the API workload or an application tenant. No credential was retrieved.

Source queries: `information_schema.schemata` excluding system schemas, and
`information_schema.columns` filtered with parameters for lowercased table names
`__efmigrationshistory` and `__ef_migrations_history`, ordered by schema/table/
ordinal position, bounded to 1000 rows. Both responses reported `truncated=false`.
Results reflect objects visible to the reader, not necessarily every server object.

| Visible history table | Returned columns |
| --- | --- |
| `public.__EFMigrationsHistory` | `MigrationId`, `ProductVersion` |
| `public.__ef_migrations_history` | `migration_id`, `product_version`, `applied_at` |
| `finality.__EFMigrationsHistory`, `gssc.__EFMigrationsHistory`, `kors.__EFMigrationsHistory`, `ledger.__EFMigrationsHistory`, `ledger_finality.__EFMigrationsHistory`, `sentinel.__EFMigrationsHistory` | `MigrationId`, `ProductVersion` |
| `ledger_finality.__efmigrationshistory` | `MigrationId`, `ProductVersion` |
| `readiness_core.__ef_migrations_history`, `verification_core.__ef_migrations_history` | `MigrationId`, `ProductVersion` |

Column types were `character varying`, except public Python-history `applied_at`
which was `timestamp with time zone`. Identifiers above preserve source casing;
quoted SQL identifiers are required where mixed-case names are used. These are
distinct relations, not interchangeable spellings of a single migration history.

Independent validation: a separate `pg_catalog` relation/attribute query matched
the information-schema table and column identities and types, and returned
`transaction_read_only=on`. Confidence: High for returned metadata;
server-resource binding and application tenant isolation remain UNKNOWN.
Table existence does not establish applied revisions, schema integrity, completed
migration, topology alignment or hydration.

### Public Migration History Evidence

A subsequent bounded SELECT read revision identifiers and product versions from
the two public history relations, preserving their distinct names. No business
records were queried. The complete tool response is retained in the VS Code
session evidence resource
`call_xtdVRzCQxyfDF9pdiMX1s9yq__vscode-1789353535367/content.json`
under session `adadda76-e877-45d0-95af-b29c655e41e0`, using the correlation above.
This evidence is session-local, not a published receipt or signed attestation.

| Source relation in reader-connected `korenet_fabric` | Recorded revisions | Distinct revision IDs |
| --- | ---: | ---: |
| `public.__EFMigrationsHistory` | 166 | 166 |
| `public.__ef_migrations_history` | 4 | 4 |

Calculated using separate SQL `COUNT(*)` and `COUNT(DISTINCT <id>)` queries.
Independent Python parsing of the original response reproduced both totals,
checked `rowCount` against the returned rows, confirmed `truncated=false`, and
found no duplicate `(history_table, migration_id)` pairs. Read-only mode remained
`on` during the aggregate query. Confidence: High for the observed history entries;
these requests are separate snapshots, not a single cross-query transaction.

The Python history records these exact IDs:

- `20260523000000_BootstrapMigrationHistory`
- `20260523000002_AddCitibankNySovereignOverrideBackfill`
- `20260726000001_OverdraftFacilitiesFabric`
- `20260726000002_OverdraftFacilitiesKorenet`

All returned Python-history product versions were
`korenet.persistence.migrations/7.7.7`. This is stored metadata, not independent
evidence of executed SQL, source hashes or intact migration effects. No comparison
against the full required migration registry has been completed. Do not infer that
an entities-target revision is missing from its proper database because it is not
in this Fabric-only history. The reader accepts no database-selection parameter;
this inspection cannot represent accounts, entities, CRM or other databases.

The [reader source](../../Tools/mcp-postgres-server/src/index.ts) chooses a configured
connection string before `PGHOST`/`PGDATABASE`/`PGUSER`. Neither source defaults nor
the observed database name attest its live server FQDN. The next required evidence
is a non-secret, authenticated connection-to-server/workload binding and equivalent
metadata access for each approved target. No Secret inspection, connection rewrite,
authentication change, migration execution or hydration is authorized by these results.

### Reader Binding And Target-Scoped Registry Comparison

Read-only deployment projection on `akskoreneet`, namespace `korenet-copilot`,
deployment `mcp-postgres`, returned UID
`61e6aa9a-30a8-409f-b1c0-ebbb931e1649`, service account `mcp-korenet-sa`, and
container `mcp-postgres`. Its `POSTGRES_CONNECTION_STRING` references Secret
`mcp-postgres-db`, key `POSTGRES_CONNECTION_STRING`; `envFrom` references
ConfigMap `mcp-common-config`. No explicit `PGHOST` or `PGDATABASE` was returned.
Only references and these non-secret setting projections were requested. The
Secret was not read. Because the reader source prioritizes a connection string,
this observation does not resolve its server FQDN. A declared deployment is also
not proof of which pod served a particular MCP request.

Static AST inspection of the [Python registry](../../korenet_infrastructure/persistence/migrations/__init__.py)
and its declared modules, without importing them, was compared with the captured
`public.__ef_migrations_history` response:

| Declared target | Revision | Recorded in reader-connected Fabric history |
| --- | --- | --- |
| fabric | `20260523000000_BootstrapMigrationHistory` | Yes |
| fabric | `20260523000002_AddCitibankNySovereignOverrideBackfill` | Yes |
| fabric | `20260726000001_OverdraftFacilitiesFabric` | Yes |
| korenet | `20260726000002_OverdraftFacilitiesKorenet` | Yes; logical target differs |

All literal Fabric-target revisions in this inspected registry are recorded in
that captured Python history. This is a revision-ID match only, not a schema or
migration-effect validation, source-hash attestation, or full ecosystem coverage.
The runner's source comment permits the logical `korenet` target to share Fabric;
the extra history entry does not prove a routing defect or current deployment
binding. Entities, CRM and persistence must be assessed against their own approved
physical targets; absence from this Fabric history is not a failed migration.
The persistence module's revision is an imported constant and was deliberately
left unresolved by this literal-only comparison rather than executing module code.

Validation: compare the constant declarations with the independently counted,
non-truncated captured history and assert every literal Fabric revision is present.
Confidence: High for this bounded source/history match. Runtime effects and
cross-database readiness remain UNKNOWN. Stage 0 does not authorize starting any
of the migration, topology or hydration execution paths.

### Bounded Overdraft Schema-Effect Check

Source: [Fabric overdraft migration](../../korenet_infrastructure/persistence/migrations/v007_overdraft_facilities_fabric.py)
delegates `up()` to the [shared overdraft definition](../../korenet_infrastructure/persistence/migrations/v006_overdraft_facilities.py).
On 2026-09-14, parameterized catalog queries through the existing reader inspected
only public overdraft metadata in `korenet_fabric`, with read-only mode `on`.
The connection-to-`korenetprog` binding remains unverified.

Verified scope:

- The declared `overdraft_facilities`, `overdraft_drawdowns`, `overdraft_releases`,
  `overdraft_extensions`, `overdraft_courtesy_deposits` and `overdraft_audit_log`
  tables are visible in `public`.
- Returned monetary columns named `amount`, `limit_amount`, `drawn_amount`,
  `provision_amount`, `old_limit` and `new_limit` have `numeric(20,2)` precision;
  facilities `interest_rate` has `numeric(9,4)`, matching the inspected source.
- Named indexes `ix_od_drawdowns_facility`, `ix_od_releases_facility` and
  `ix_od_extensions_facility` index their respective `facility_id` columns;
  `ix_od_audit_created` indexes audit `created_at DESC`, matching source declarations.
- Among these tables, only facilities exposes `tenant_id`, a nullable text column.
  Catalog inspection reports RLS disabled, not forced, and zero policies for each
  inspected relation. This does not prove unauthorized access: application filters,
  grants, role boundaries and tenant data were not inspected. Tenant isolation
  cannot be certified from this schema evidence.

Source evidence: session-local metadata response
`call_VVO58ShLrwQbj4OkSfHaSRBl__vscode-1789353535767/content.json`, session
`adadda76-e877-45d0-95af-b29c655e41e0`, correlation
`2f330cd7-41a8-4f52-b60a-8e373588bd65`; index and policy queries used the same
explicit table allow-list. The column response was non-truncated. Python assertions
checked relation names, numeric precision/scale and tenant-column metadata against
the stated expectations. Independent catalog validation uses `pg_tables` and
`pg_attribute`, separate from the original information-schema column query.

Confidence: High for the checked properties after independent validation, limited
to separate reader snapshots. This is not a full migration-effect PASS: defaults,
all column properties, foreign keys, conditional CRM dependencies, grants, tenant
filters and migration provenance remain unverified. No business records, balances
or customer data were queried. No schema or policy was changed.

### Core Overdraft Foreign-Key Check

The subsequent `pg_constraint` query returned the following core relationships in
reader-connected `korenet_fabric`, schema `public`, each with `convalidated=true`:

| Source | Referenced relation/key | Delete rule |
| --- | --- | --- |
| `overdraft_courtesy_deposits.facility_id` | `overdraft_facilities.id` | CASCADE |
| `overdraft_drawdowns.facility_id` | `overdraft_facilities.id` | CASCADE |
| `overdraft_extensions.facility_id` | `overdraft_facilities.id` | CASCADE |
| `overdraft_releases.facility_id` | `overdraft_facilities.id` | CASCADE |
| `overdraft_releases.drawdown_id` | `overdraft_drawdowns.id` | SET NULL |

These match the shared migration's unconditional foreign-key declarations. No
conditional CRM foreign key was returned on facilities. That is not a migration
failure finding without checking the intended CRM dependency scope. No application
delete behavior or business data was tested. `convalidated=true` is a catalog
property, not an independent row-level reconciliation or tenant-isolation proof.

Evidence: session-local response
`call_whQNksxG5ceyREv0T89AT3jo__vscode-1789353535923/content.json`, same session
and correlation as above. The response was non-truncated and database identity was
checked during parsing. Independent validation compares the referenced keys and
delete rules through information-schema constraint views. Confidence: High for
matching catalog relationships after validation; no claim beyond this scope.

## Stage 0 Exit Checklist

This is a consolidated evidence handoff, not Stage 0 acceptance. Refer to the
[governed proposal](global-orchestration-governed-proposal-20260913.md) for the
original exit requirements. No migration, topology or hydration execution follows
from a passed metadata check.

| Requirement | Evidence state | What is still needed |
| --- | --- | --- |
| Tenant, cluster and database server identity | Corroborated management-plane observations | Reviewed source/destination allow-list by namespace, workload, database and entity class |
| Reader/workload database binding | UNKNOWN; Secret reference only | Credential-free authenticated connection report identifying server FQDN, database, workload/reader identity and capture time; no connection-string value |
| Other database targets | NOT ASSESSED | Authorized target-selectable metadata reader or operator export for each approved database, including actual database identity and migration-history metadata |
| Migration evidence | Partial; public histories and bounded overdraft structure checked | Full target-specific registry comparison, remaining effects/defaults/dependencies and immutable source hashes |
| Topology contracts | Source/service-name mismatch recorded; runtime contracts incomplete | Verified owning services, port/route/auth contracts and versioned proposed graph; no repointing based on name similarity |
| Hydration provenance and tenant isolation | NOT ASSESSED | Approved sources, exact identity joins, tenant-control evidence and record-level reconciliation design; no balance hydration |
| Rehearsal and recovery | NOT PERFORMED | Isolated-copy scope, approved synthetic/redacted inputs, backup/restore evidence, negative tests and dry-run diff |
| Execution adapter and receipts | NOT EXECUTABLE | Reviewed adapter/parameter contract, canary and accepting roles; fresh stage-specific execution approval only after prerequisites pass |

The approved tenant, cluster and server inputs do not need to be supplied again.
The immediate unresolved input is the non-secret target-binding evidence and an
approved metadata path for the other databases. Repeating the current Fabric-only
query cannot resolve those identities. Preserve the completed observations and
resume from new evidence; do not rerun migration wrappers or extract credentials
as a discovery shortcut. Stage 1 remains blocked; stages 2 and 3 have not started.

