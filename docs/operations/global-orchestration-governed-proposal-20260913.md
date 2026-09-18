# Global Migration, Topology And Hydration: Governed Proposal

Status: PROPOSED / NOT EXECUTABLE. Prepared 2026-09-13.
Scope: global estate, not the NCD portal migration runner.
CorrelationId: 36246c47-a672-437e-aec0-e92b7612bd36.
Execution performed: none. Signatures requested: none.

## Decision Requested

Approve preparation of a source-bound, staged migration -> topology -> hydration
campaign. This document authorizes nothing by itself. Begin with read-only
inventory and rehearsal design; release each mutation stage only after its
own evidence, human review, registered adapter and signed execution packet exist.
Do not invoke the existing full orchestrator methods as a shortcut.

## Evidence And Current Blockers

These are local source observations, not assertions about the deployed binaries:

| Component | Observed behavior | Release consequence |
| --- | --- | --- |
| [MigrationOrchestrator](../../Common.Fabric/Services/MigrationOrchestrator.cs) | `MigrateLegacyAccountsAsync` posts `DecommissionLegacy=true`, `GodMode=true`, `FullAutonomy=true`; successful HTTP calls increment migrated/decommissioned counters without reading record-level results. Other public operations include currency migration, ledger migration and system activation. | Do not execute `ExecuteFullMigrationAsync`. Require an explicitly scoped, non-destructive migration plan and record-level reconciliation; do not authorize the embedded bypass flags. |
| [GlobalTopologyOrchestrator](../../Common.Fabric/Services/GlobalTopologyOrchestrator.cs) | `IntegrateTopologyDependenciesAsync` increments `wired` without checking response status. `OrchestrateTopologyAsync` records failed HTTP stages but returns success after the loop. | Require failure propagation, response-contract validation and verified graph evidence before advancement. |
| [GlobalHydrationOrchestrator](../../Common.Fabric/Services/GlobalHydrationOrchestrator.cs) | Integration increments `wired` without response validation; stage orchestration can return success with failed stage entries. Pre-genesis readiness checks health URLs rather than verifying hydrated records. | Require source provenance, exact identity joins, durable outcomes and record reconciliation. HTTP health is not proof of hydration. |

The [domain migration manifest](../../config/runbooks/rb-krn-domain-migration-001.yaml)
is `DRAFT`, `executable=false`, `disabledForExecution=true`, with no bound script.
The live executor catalog read during this assessment also reported
`RB-KRN-DOMAIN-MIGRATION-001` and `RB-KRN-CONT-MIGRATION-001` disabled/non-executable.
Its runbook-ID filter for MIGRAT/HYDRAT/TOPOLOG returned specific KoreID registry,
KoreID foundation and executor evidence-storage migrations, but no named global
topology/hydration handler. Those narrow migration registrations are not authority
to execute this campaign. A differently named composite handler has not been ruled
out; the exact dispatcher/parameter contract must be verified before registration.

Live registry observation: 2026-09-13T03:14:42.978Z.
Source record: `runbooks_listRegistered` response in this session.
No target inventory, deployed endpoint contracts or source data snapshots were
retrieved for this proposal. Historical memories were not treated as live evidence.

## Proposed Sequence

| Stage | Work | Required exit evidence |
| --- | --- | --- |
| 0. Inventory and rehearse | Enumerate approved tenants, clusters, namespaces, databases, entity classes and source/destination owners. Pin code/image/schema versions; discover actual endpoint contracts and permissions. Classify writes and forbidden actions. Rehearse on an isolated copy with synthetic or approved redacted data. | Human-reviewed allow-list; immutable inventory hash; explicit exclusion list; tested backup/restore; negative tests; complete dry-run diff. Empty inventory is NOT_ASSESSED, never PASS. |
| 1. Global migration | Migrate only the approved non-destructive schema/data subset, first in a bounded canary scope. Preserve original identifiers, monetary precision and source records. No decommissioning or legacy deletion. | Source/destination snapshots; exact counts with duplicate rules; checksums; identity mappings; referential-integrity and amount/currency reconciliation; durable per-item results. Unresolved mismatches halt the stage. |
| 2. Global topology | Discover nodes/edges from approved registries and actual service discovery; validate route ownership, endpoints, tenant boundaries and dependency relationships before applying reviewed graph changes. | Versioned before/after graph; no unapproved edges, orphan nodes or tenant crossings; expected endpoint schema/auth checks; reversible graph diff; stage-1 receipt bound to the request. |
| 3. Global hydration | Hydrate only reviewed records from authoritative sources using exact KoreID/UETR/source IDs and version bindings. Never infer ownership or funding from names, matching amounts or editable flags. | Per-record provenance and lineage; idempotent replay evidence; exact ledger/account/vault reference reconciliation; missing/stale/ambiguous sources quarantined; stage-2 receipt bound to the request. |
| 4. Close out | Independently reconcile the campaign against the approved inventory and actual execution results. Retain original artifacts and hand exceptions to their human owners. | Signed execution receipts for all released stages, verified audit delivery and Teams message references, final reconciliation, residual-gap report and human acceptance. No automatic certification. |

Preliminary topology discovery may inform stage 0; it does not reorder the
requested mutation sequence. A stage that fails, is cancelled, times out or lacks
evidence must not trigger its successor. No success inferred from an HTTP 200,
number of requests sent, signature over a summary, or absence of exceptions.

## Execution Contract To Prepare

Before any mutation, a reviewed, registered adapter must validate a complete
parameter schema binding all of the following:

- Exact tenant and target allow-lists, source/destination identities and ownership.
- Immutable source commit/image digest, plan/schema hashes and inventory hash.
- Stage name, prior-stage completion receipt hash and expected source versions.
- Per-stage operation allow-list, bounded concurrency, timeout and retry policy.
- Deterministic idempotency keys and persisted checkpoints; retries cannot duplicate writes.
- Before-state snapshot and restore evidence references, canary scope and rollback triggers.
- Execution intent with no financial execution or authority bypass, plus an explicit dry-run/live mode.
- CorrelationId, causationId, timestampUtc, eventType and attributable human approval.

Use the existing executor's exact runbook confirmation, short-lived RS256 approval
bound to the full parameter hash, nonce anti-replay, PNR preflight and owner kill
switch. Fail closed on missing/malformed config, unavailable preflight, unauthorized
tenant, unregistered handler, stale snapshots or mismatched hashes. Check cancellation
between stages and before each bounded write batch. Never reuse a dry-run signature
for live work or use a prior NCD/Argo approval for this campaign.

This proposal does not introduce a runnable manifest or invent a registered runbook
ID. Registration/tool-scope changes require explicit owner review. No signature
command is appropriate until the exact adapter, targets and parameter file are ready.

## Exclusions And Recovery

Excluded from this proposal: money movement, settlement/GL/nostro posting, bank
instructions, currency conversion/retirement, mint/burn, legacy record deletion,
account decommissioning, production system activation, financial balance hydration,
`GodMode`, `FullAutonomy`, `InfinityFunds`, sovereign overrides and gate changes.
Any necessary business operation in that class requires a separate human-owned scope
and approval; this proposal cannot confer it.

On failure, stop advancement and retain the evidence and checkpoints. Restore only
the affected non-financial scope using its approved recovery plan and current-version
checks. Never overwrite concurrent legitimate changes. Do not assume DDL/data writes
are reversible or compensate by reversing financial records. Where restoration cannot
be proven safe, quarantine the affected scope and escalate for human decision.

## Audit And Acceptance Gates

Publish structured audit events through the existing approved EventBus paths and
route infrastructure, compliance and auth errors to their mapped topics. Require
durable delivery/replay evidence and explicit Teams receipt references; a logging call
is not delivery proof. Record secrets only by approved references, never their values.
Separate accepted approval, started execution, completed execution and independently
verified outcome in the evidence package.

Required tests: failure/timeout/cancellation stops sequencing; non-2xx/malformed
responses rejected; cross-tenant and stale binding rejection; partial batch recovery;
idempotent retries; missing source and zero-work refusal; backup restore rehearsal;
audit-outage handling; kill-switch/PNR refusal; concurrency limits and exact money
preservation. Add stage-specific tests before proposing any live packet.

## Outstanding Inputs

Owner must supply or approve the tenant/cluster/database scope, source/destination
inventory, data ownership, included entity classes, migration window, canary size,
reconciliation tolerances (no silent rounding), recovery objectives and accepting
human roles. Existing implementation defects above and runtime handler discovery
remain engineering prerequisites. No claim of global readiness or certification
can be made from the evidence examined here.

## Recommended Next Decision

Approve stage-0 read-only inventory and preparation within a named estate scope.
Review the resulting concrete plan before registering or signing mutation stages.
Migration -> topology -> hydration remains the intended sequence, not an executable
instruction generated by this document.

## Stage-0 Source Inventory: 2026-09-14

Status: PARTIAL / SOURCE-ONLY. Owner instruction to continue is used for read-only
proposal preparation, not approval of target mutations. No live infrastructure or
database query was made in this inventory pass. No orchestrator was imported,
constructed or executed.

### Invocation Boundaries

Source search covered C# files under `Common.Fabric` and `KoreNet.API`, excluding
`bin` and `obj`. Exact interface references were found only in their interface
declarations, implementing classes and scoped DI registrations in
[DependencyInjection.cs](../../Common.Fabric/DependencyInjection.cs).

| Intended stage | Interface and implementation | Invocation evidence in searched scope |
| --- | --- | --- |
| Migration | `IMigrationOrchestrator` / `MigrationOrchestrator` | Registered; no other exact interface reference found |
| Topology | `IGlobalTopologyOrchestrator` / `GlobalTopologyOrchestrator` | Registered; no other exact interface reference found |
| Hydration | `IGlobalHydrationOrchestrator` / `GlobalHydrationOrchestrator` | Registered; no other exact interface reference found |

This is not proof that runtime invocation is impossible: concrete-class calls,
reflection, other projects and deployed binaries were not exhaustively examined.
Registration alone does not establish an exposed, authorized execution path.

The [migration API controller](../../KoreNet.API/Controllers/MigrationOrchestrationController.cs)
uses `IMigrationOrchestrationService`, not `IMigrationOrchestrator`.
Its [workflow service](../../KoreNet.API/Services/MigrationOrchestrationService.cs)
depends on user, biometric, fraud, blockchain, progress, caching, Fabric DB and
fleet services. It is a different workflow abstraction; do not substitute its
`execute` route for the requested global sequence without an explicit adapter
and contract review. No endpoint from either abstraction was invoked here.

### Declared Endpoint Candidates

These are literals in the three source classes, NOT a live inventory or an
approved target allow-list. Short names do not establish a database, namespace,
cluster, tenant or data owner. Kubernetes DNS names do not establish reachability.

| Source mapping | Declared service names | Address form |
| --- | --- | --- |
| Migration `LegacyEndpoints` | `korenet-treasury`, `korenet-accounts`, `korenet-ledger`, `korenet-korevault-ledger`, `korenet-accounts-orchestrator` | Relative names; actual authority depends on the `FabricGateway` HTTP client configuration |
| Topology `TopologyServiceEndpoints` | `korenet-api`, `korenet-koremesh`, `korenet-satellite-mesh`, `korenet-koretunnel`, `korenet-korebridge`, `korenet-blockchain-server`, `korenet-sentinel` | `http://<service>.korenet.svc.cluster.local` |
| Hydration `HydrationServiceEndpoints` | `korenet-api`, `korenet-treasury`, `korenet-korevault-ledger`, `korenet-koresettlement`, `korenet-korevault`, `korenet-accounts` | `http://<service>.korenet.svc.cluster.local` |
| Topology/hydration event and Teams endpoints | `korenet-eventhub`, `korenet-teams-webhook` | `http://<service>.korenet.svc.cluster.local` |
| Topology/hydration Graph endpoint | `https://api.korenet.cloud/api/v1/graph` | External HTTPS URL; caller identity and authorization not verified |

The region labels and hydration target labels embedded in these classes are
configuration declarations, not evidence that matching resources or records exist.
No account IDs, balances, provider ownership or migration counts are inferred.

### Scope Resolution Before Live Discovery

Use the [hybrid shared contract](../../config/fleet/hybrid-shared-contract.option3.yaml)
and its referenced service inventory/adapter profiles as discovery inputs. Preserve
tenant context, correlation lineage and separate PASS/FAIL/MISSING/UNKNOWN states;
missing evidence must not be converted into success. The contract is not a
substitute for an owner-approved source/destination inventory.

For each candidate above, resolve and record: service owner, tenant ID, cluster
context and UID, namespace, actual Service and workload selectors, immutable image,
read-only discovery endpoint and response schema, backing database identity, source
record version, intended destination and least-privilege access. Leave unresolved
fields explicitly UNKNOWN. Do not read secrets to fill them or probe mutating
routes such as merge/sync/search helpers with hidden POST side effects.

Next deliverable: reviewed candidate-to-runtime mapping with explicit exclusions.
Live estate discovery still needs the approved tenant/cluster/database boundaries
listed under Outstanding Inputs. Schema migration, graph writes, hydration writes,
runbook registration, deployment and certification remain outside this source pass.

### Reproduction

```powershell
rg -n --glob '*.cs' --glob '!**/bin/**' --glob '!**/obj/**' 'IMigrationOrchestrator|IGlobalTopologyOrchestrator|IGlobalHydrationOrchestrator' Common.Fabric KoreNet.API
```

The source files are mutable workspace evidence. Revalidate their hashes and the
deployed release before using this inventory to construct any execution packet.

## Approved Runtime Discovery: Core Slice, 2026-09-14

Owner approved read-only discovery after the source inventory. This pass enumerated
configured context names and inspected only the non-admin `akskoreneet` context,
namespace `korenet`. No context was switched, admin alias used, secret read, database
queried, workload changed, or orchestrator invoked. Other configured contexts remain
NOT_ASSESSED; their names are not proof of distinct clusters or access rights.

Observed namespace identifiers:

- `kube-system`: `ceec36d9-8979-4aa5-8949-a3670c9004fd` (cluster identity evidence,
  not an Azure resource ID or tenant identity).
- `korenet`: `5b1b0891-a62a-4827-a1c4-0b04eba35df6`.

### Exact-Name Service Lookup

The Kubernetes API lookup requested the names below with `--ignore-not-found=true`
and a 30-second request timeout. It returned these Services:

| Service | UID | Selector | Service port -> target port |
| --- | --- | --- | --- |
| korenet-api | c0b3ce27-e70e-47ce-a80c-642ce4f3fd9e | app.kubernetes.io/instance=korenet-api; app.kubernetes.io/name=korenet-api | HTTP 8080 -> 8080 |
| korenet-ledger | c0ac0684-c5f0-4bdd-9536-a82f2ce5fae0 | app=korenet-ledger | HTTP 80 -> 8080 |

The same successful exact-name request returned no Service for:
`korenet-treasury`, `korenet-accounts`, `korenet-korevault-ledger`,
`korenet-accounts-orchestrator`, `korenet-koremesh`, `korenet-satellite-mesh`,
`korenet-koretunnel`, `korenet-korebridge`, `korenet-blockchain-server`,
`korenet-sentinel`, `korenet-koresettlement`, `korenet-korevault`,
`korenet-eventhub`, `korenet-teams-webhook`.
This means absent under those exact names in this context/namespace at inspection,
not absent from the global estate. Alias/namespace mappings must be proven before
substitution; relative migration endpoint resolution remains unverified.

### API Port Mismatch

Both global topology and hydration source dictionaries still declare
`http://korenet-api.korenet.svc.cluster.local` without a port. That URL defaults to
HTTP port 80; the observed Service exposes 8080, not 80. This is a verified
source-to-Service-port mismatch under ordinary direct HTTP resolution, not a live
request failure: no orchestrator call or HTTP probe was made, and any deployed
client handler/proxy rewrite has not been assessed.

EndpointSlice `korenet-api-dz486` reports HTTP port 8080 and targets
`korenet-api-bc54f89d4-z9slv` and `korenet-api-bc54f89d4-tpvm8`, each with
`ready=true`, `serving=true`, `terminating=false`. Endpoint readiness is not proof
that `/internal/topology/*` or `/internal/hydration/*` routes exist or that their
response contracts and tenant authorization are correct.

### Release Consequence

Keep mutation stages blocked. Resolve each declared endpoint against the intended
runtime owner and port before proposing adapter changes. Preserve the sequence
migration -> topology -> hydration, but do not infer a usable execution path from
DI registration or Service readiness. Tenant mapping, other clusters, database
identities, record-level sources, workload image provenance, route contracts and
the ledger Service's backing endpoint readiness remain UNKNOWN in this slice.

### Reproduction And Evidence Scope

Read-only Kubernetes tool results in this session are the sources for the table and
EndpointSlice observations. Reproduce against the explicit non-admin context:

```powershell
kubectl --context akskoreneet -n korenet get service korenet-api korenet-ledger -o json
kubectl --context akskoreneet -n korenet get endpointslices -l kubernetes.io/service-name=korenet-api -o json
kubectl --context akskoreneet get namespace kube-system korenet -o json
```

Confidence is high for the returned configuration snapshot, limited to that time
and namespace. No global completeness, financial readiness or certification is
claimed. The next bounded read is the owning workload metadata and exact route
contract for the API service; expansion across other contexts must retain the same
explicit identity and no-secret-read boundaries.

### API Workload And Route Follow-Up

A deployment lookup using the API Service's selector returned deployment
`korenet-api`, UID `e6af6700-452f-4d38-a09b-07d6668ffa16`, with service account
`korenet-api`, ready replicas `2/2`, and container image
`korenetsacr.azurecr.io/korenet/api:20260816-a4aa62f5d682`.
This is the declared deployment image tag; its running digest and source equivalence
to the current workspace were not verified. The service-account name does not prove
tenant membership or RBAC grants.

A C# source search in `KoreNet.API` (excluding `bin`/`obj`) found topology route
attributes in [V1UniversalRoutesController.cs](../../KoreNet.API/Controllers/V1UniversalRoutesController.cs)
under `api/v1/topology/global/*`, including hydration check/repair, sync and
orchestrate. [SovereigntyFleetGenesisController.cs](../../KoreNet.API/Controllers/SovereigntyFleetGenesisController.cs)
also declares `api/v1/topology/validate`. No literal `internal/topology` or
`internal/hydration` match appeared in that bounded search. Composed controller
routes, other projects and runtime routing are not ruled out by literal search.
These differently named routes have not been reviewed for contracts, side effects
or authorization and were not called. They are not validated substitutes for the
shared orchestrators' requested paths.

## Route Contract Review: 2026-09-14

Verdict: NOT VERIFIED FOR EXECUTION. Source-only review of primary migration,
topology and hydration routes; no endpoint invoked, infrastructure deployed or
database accessed. The earlier runtime port observation remains historical evidence,
not a fresh connectivity test. Secondary UV/quantum/Graph/event integrations are
outside this primary-route review. No full-estate coverage is claimed.

### Caller Contract Matrix

| Caller route | Request | Caller result handling | Server match in inspected source |
| --- | --- | --- | --- |
| POST `{endpoint}/migrate-accounts`, `/migrate-currencies`, `/migrate-ledger`, `/validate-migration`; POST `{service}/activate` | Anonymous JSON payloads with operation/scope flags; account migration includes production, decommissioning and bypass flags. LICK headers attached by migration code. | Primary migration methods use HTTP success as evidence; account migration increments migrated/decommissioned counters per endpoint rather than parsing record evidence. | No matching migration path literals located in the inspected API/shared projects; generic `activate` routing was not exhaustively resolved. |
| POST `/internal/topology/merge` | `region`, `mergeId`, `nodeTypes`, `timestamp` | A successful request increments node and edge counters once, without parsing a graph. | No exact internal-path handler located in the bounded search. |
| POST `/internal/topology/sync` | `syncId`, `region`, `timestamp` | Counts successful region requests, not verified graph records. | No exact handler located. |
| POST `/internal/topology/integrate` | `integrationId`, `dependency`, `timestamp` | Increments `wired` even for non-2xx responses if no exception is thrown. | Public `/api/v1/topology/global/*` actions are not equivalent contracts. |
| POST `/internal/topology/orchestrate/stage` | `orchId`, `stage`, `timestamp` | Records OK/FAIL from HTTP status but returns overall success unconditionally after the loop. | No exact handler located. |
| POST `/internal/hydration/merge` | `target`, `mergeId`, `timestamp`, `repeat` | Counts HTTP successes as hydrated entities; response body not validated. | No exact handler located. |
| POST `/internal/hydration/sync` | `syncId`, `timestamp`, sent to each hydration target service | Returns `AllSynced=true` even when requests fail; ledger/account counts represent successful endpoints. | Other destination services' source was not inspected; API literal search found no handler. |
| POST `/internal/hydration/integrate` | `integrationId`, `dependency` | Increments `wired` without checking HTTP status. | No exact API handler located. |
| POST `/internal/hydration/orchestrate/stage` | `orchId`, `stage`, `timestamp` | Records failed stages but returns overall success unconditionally after the loop. | No exact API handler located. |
| GET `/api/v1/topology/search/uetr/{uetr}` and `/api/v1/hydration/search/uetr/{uetr}` | UETR interpolated directly into the path | HTTP status determines Found; returns literal `resolved` / `HYDRATED` fields without parsing evidence. Helpers also POST Graph correlation and events. | No exact API handler located in literal search; these helpers must not be treated as side-effect-free probes. |

Sources: [migration](../../Common.Fabric/Services/MigrationOrchestrator.cs),
[topology](../../Common.Fabric/Services/GlobalTopologyOrchestrator.cs),
[hydration](../../Common.Fabric/Services/GlobalHydrationOrchestrator.cs).
Literal search does not rule out composed routes, rewrites, reflection, other
projects or different deployed binaries. It establishes that compatibility has
not been demonstrated, not a measured live 404.

### Transport And Authorization

[Program.cs](../../KoreNet.API/Program.cs) configures `FabricGateway` with
`FabricGateway:BaseUrl`, then `FABRIC_GATEWAY_BASE_URL`, then the fallback
`https://api.korenet.cloud`, and a 30-second timeout. The migration endpoint names
are relative URL path segments under this base, not Kubernetes hostnames. For
example, the fallback resolves to
`https://api.korenet.cloud/korenet-accounts/migrate-accounts`.
Live configured base URL and any gateway forwarding contract were not verified.

The [FabricGatewayController](../../KoreNet.API/Controllers/SovereignGatewayControllers.cs)
inspected here exposes `GET /api/v1/fabric/query`, with
`Authorize(AuthenticationSchemes = "Bearer,AgentApiKey")`, not migration forwarding.
Topology/hydration use separately named HTTP clients and absolute portless URLs.
No explicit `AddHttpClient` registration for those names was found in the searched
projects. Their primary calls do not explicitly attach tenant, authorization or
correlation headers; global handlers might, but were not established by this review.

### Ranked Findings

1. **High: false-positive execution results.** Integration counters ignore non-2xx;
    both stage loops can return success with failed stages; hydration sync always
    returns AllSynced true. Call counts are not migrated/hydrated record counts.
    These findings are directly visible in the caller methods and block readiness.
2. **High: public candidates do not implement the requested operations.** In
    [V1UniversalRoutesController](../../KoreNet.API/Controllers/V1UniversalRoutesController.cs),
    the topology global check/repair/sync/align/bind/orchestrate actions accept
    `[FromBody] object? request`, do not use it in their shown bodies, and call
    `BuildTopologyGlobalContextAsync` for discovery and drift analysis. They do not
    execute the requested per-region or per-stage internal request contract.
    `TopologyGlobalSync`, for example, reports synced based on observable coverage,
    not a completed synchronization write. Do not alias internal routes to these.
3. **High: unsupported financial/status claims.** `EcosystemHydrate` embeds
    `vaultSync.status=VAULT_SYNCED` and `nostroHydrate.nostroStatus=FUNDED` as literals.
    [TopologyValidate](../../KoreNet.API/Controllers/SovereigntyFleetGenesisController.cs)
    returns `success=true`, `TOPOLOGY_VALIDATED` and `nodesValidated=777` without
    performing topology validation in its shown body. Neither result is proof of
    funding, repair or completed validation.
4. **High: authorization mismatch.** The examined V1 global topology/hydration
    candidate actions declare `[AllowAnonymous]`, contrary to their controller's
    broad prose claim of LICK authentication. Actual upstream/middleware controls
    remain unverified; the action attributes do not establish the required
    tenant-bound, authenticated execution boundary.
5. **High: unresolved address/path bindings.** The API Service port observation
    conflicts with the portless callers, and the exact internal server contracts
    have not been located. Deploying similarly named Services cannot fix those
    contracts by itself.

The discovery helper invokes
[TopologyDiscoveryService.DiscoverAsync](../../KoreNet.Topology/Services/TopologyDiscoveryService.cs),
which opens PostgreSQL and builds an observed graph. Its existence does not prove
the mutation effects claimed by similarly named response fields. A complete
side-effect and data-access audit of that service was not performed.

### Required Release Evidence

Before any deployment intended to satisfy these callers: identify the actual owner
for each route; pin server implementation/image; define typed request and response
schemas, tenant/auth headers and version/idempotency fields; validate non-2xx and
malformed responses; propagate cancellation and partial failure; reconcile exact
record-level outcomes. Exercise route composition through the real ASP.NET endpoint
table in an isolated test host, including anonymous/foreign-tenant rejection and
zero-work/failure cases. Verify deployed source/image equivalence separately.

This review makes no code or authorization changes. Existing proposal exclusions
and signed-runbook gates remain unchanged. Route repair and deployment require a
separate scoped implementation and verified server contract, not a success alias.

## Local Failure-Handling Implementation: 2026-09-14

Status: PARTIAL / TESTED LOCALLY / NOT DEPLOYED. The source-review findings above
describe the inspected baseline; the following changes address part of that
baseline in the working tree, not in a verified deployed image.

- Integration calls reject non-2xx responses and stop before later dependencies.
- Stage loops stop at a failed HTTP stage and report only previously completed
    stages. Full workflows stop at failed sync/integration/stage boundaries.
- Hydration sync no longer reports AllSynced when dependencies fail.
- Merge/sync cancellation propagates instead of being swallowed or retried as an
    ordinary failure. HTTP responses and concurrency semaphores are disposed.
- Event publication and hydration Teams notification require HTTP acknowledgment;
    rejected delivery and caller cancellation propagate to the caller. Delivery
    errors are logged, not silently ignored.
- Health probes propagate caller cancellation. Ordinary transport failures return
    unhealthy state and log the service key and exception type.

[GlobalOrchestratorFailureTests.cs](../../Common.Fabric.Tests/GlobalOrchestratorFailureTests.cs)
executes the real orchestrators with mocked HTTP transport, audit and signing
dependencies. The final focused run passed 30 tests with no failures or skips.
Coverage includes partial stage progress, full-workflow stop conditions, merge/sync
cancellation, rejected audit delivery, cancellation during publication, rejected
Teams delivery and failed/cancelled health probes. No live orchestrator was invoked.

```powershell
& 'C:/Program Files/dotnet/dotnet.exe' test Common.Fabric.Tests/Common.Fabric.Tests.csproj --no-restore --filter FullyQualifiedName~GlobalOrchestratorFailureTests --nologo -v quiet -tl:off -clp:ErrorsOnly
```

The initial build emitted an existing Microsoft.AspNetCore.OpenApi assembly-version
conflict warning (10.0.3 versus 10.0.11). It did not prevent compilation or this
focused test run; no dependency-version changes were made here.

These fixes do not create the missing server contracts. HTTP acknowledgment still
does not establish record-level counts, persisted hydration, downstream Teams
receipt or durable replay. Outbound tenant/authentication/lineage contracts,
endpoint configuration, migration backing stores, response schemas and idempotent
write semantics remain unresolved. The existing full-workflow Success=false posture
is preserved; its broader completion messaging and optional UV/quantum wiring were
not repaired by this slice. No claim of end-to-end completion is made.

No production deployment, runbook registration, credential change, migration,
financial execution or authority-boundary change was performed. Before continuing
into server implementation, establish approved per-route sources, destinations,
tenant boundaries and typed record-level evidence; do not substitute fabricated
success responses or silently enable the excluded full migration operations.

### Follow-Up: Full-Workflow Outcome Reporting

The earlier 30-test result is superseded by a focused run of 34 passing tests,
zero failures and zero skips. The previous paragraph describing unrepaired
completion messaging is historical: premature full-workflow COMPLETE events and
the hydration COMPLETE notification have now been removed locally.

Both full workflows retain their existing `Success=false` result. At the end of
their current flow they audit and publish `TOPOLOGY_FULL_ORCHESTRATION_INCOMPLETE`
or `HYDRATION_FULL_INCOMPLETE`, with `success=false`, correlation/causation,
timestamp and severity. Hydration's final Teams notification explicitly says
INCOMPLETE. Caller cancellation through the optional-work catch propagates rather
than returning a normal result; cancellation is checked again before the final
outcome is emitted. No previously disabled success or execution path is enabled.

New tests execute the real full-workflow methods with fake HTTP responses and
inspect emitted JSON. They verify incomplete results never emit the full COMPLETE
event, the incomplete payload carries matching correlation/operation IDs, and
cancellation during optional UV work propagates. These are local mocked-transport
tests, not evidence of deployed route behavior, cryptographic attestation or
record-level reconciliation.

The optional UV/quantum/transaction/signing methods themselves remain outside this
fix; they must not be invoked live under this proposal. The missing typed server
contracts, source ownership, endpoint/auth configuration and record-level outcomes
still prevent end-to-end release. No production action or migration was performed.

### Follow-Up: Partial Merge Retry Progress

The latest focused local run passed 38 tests, zero failures and zero skips.
Four added regressions first failed against whole-batch replay, then passed after
the retry fix. They cover transient and persistent target rejection in both
topology and hydration merge operations using mocked HTTP transport.

Merge calls now retain successful target acknowledgments in per-call concurrent
collections. Later batches contain only unresolved regions/targets. Successful
acknowledgments accumulate without double-counting; failures/conflicts describe
the unresolved targets after the final attempted batch. The existing three-attempt
limit remains unchanged, and cancellation is checked before each retry batch.

This is not durable idempotency: no checkpoint survives a process restart or a
new invocation. No server response schema or record-level verification was added.
The legacy node/edge/entity count fields still represent acknowledged requests,
not verified database records. A non-2xx or transport failure can still follow a
server-side write; retry safety for those unresolved requests requires a verified
server idempotency/reconciliation contract. No live merge was executed, no server
was deployed, and no missing dependency was replaced with a fabricated endpoint.

### Follow-Up: Validated UETR Lookup Results

The latest focused run passed 50 tests with no failures or skips using isolated
build artifacts, avoiding a shared Common.Fabric DLL lock without stopping other
build processes. Four lookup regressions first reproduced fabricated matches from
unavailable/empty responses and then passed with response validation.

Topology and hydration lookups now reject non-success HTTP responses, require
complete camel-case JSON matching their existing result records, reject duplicate
and unknown properties, require the exact requested UETR and a non-default
timestamp, and reject inconsistent Found/state fields. Explicit not-found results
require empty state/path fields. Valid response values are returned unchanged;
neither resolved paths nor HYDRATED status are manufactured. Blank identifiers are
rejected and identifiers are URL-escaped. Graph correlation must acknowledge the
request before a successful search event is published.

Tests cover valid matches and explicit not-found, escaped identifiers, missing
fields, wrong UETR, duplicate keys, malformed JSON/HTML, default timestamps,
contradictory results and Graph correlation rejection. The wire requirements are
caller-side acceptance rules, not evidence that an authenticated compatible server
exists. No upstream route, data model, financial execution or runtime permission
was invented or enabled. Transport/validation exceptions propagate to callers;
an end-to-end error-routing and server-provenance contract is still required.

The implementation slice is ready for scoped source review, not a claim that the
global migration -> topology -> hydration campaign is complete or deployable.

## Merged Caller Fixes And Deployment Preparation

The caller-side repair was merged in
[PR 7332](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/pull/7332) as
`b2ef8d24247019f5bb1bdcf50e6aa346f9ae211b`. The two orchestrator files and
regression test matched the isolated, 50-test candidate byte-for-byte after merge.
This historical proposal was excluded from that commit to preserve conflicting
upstream documentation.

Deployment preparation on 2026-09-14 found the existing
[API release run](https://github.com/Kore-Collective-Pty-Ltd/KoreNet/actions/runs/34845773598)
for that source still executing its Test Suite. No target image digest was
available from the inspected run. Its push-triggered workflow builds an image;
the manual deployment job targets Container Apps, not the intended AKS workload.
No duplicate build or Container Apps deployment was dispatched.

### Verified AKS Candidate Boundary

- Context `akskoreneet`, namespace `default`, deployment/container
    `korenet-korenet-api`, deployment UID `865d11e1-2c4b-49db-a4f9-68f4edd46236`.
- Observed generation and observedGeneration both 492; desired/ready replicas 2/2.
- Services `korenet-api` and `korenet-korenet-api` both select
    `app.kubernetes.io/instance=korenet,app.kubernetes.io/name=korenet-api` on port 8080.
- Ready pods `korenet-korenet-api-58df7c49c6-cp598` and
    `korenet-korenet-api-58df7c49c6-klhvr` attest rollback image
    `korenetsacr.azurecr.io/korenet-api@sha256:90610167a734813283eb2ac43a5137c7d5bbe8ebe69a1421f171581bdd1a6c50`.
- The separately named deployment `default/korenet-api` runs another digest and
    was not selected as this rollout target. Neither is automatically the
    `korenet/korenet-api` Service used by the global orchestrators' literal URLs.

The live registry reports `RB-DEFAULT-KORENET-API-ROLLOUT-001` executable and
enabled. The inspected
[adapter](../../Tools/runbook-executor/src/defaultKoreNetApiRolloutRunbook.ts)
requires target/rollback digests and execution intent; `execute` defaults to a
read-only dry run. Its live patch includes FNB account-secret references as well
as the image. Read-only live inspection confirmed both references already equal
`korenet-secrets/FNB__TreasuryAccountId` and
`korenet-secrets/FNB__CorporateAccountId`, respectively. No secret values were read.
Recheck those bindings before signing; a changed binding expands the mutation scope.

### Remaining Release Gates

Await the build outcome, resolve and independently verify its digest/source
provenance, validate the candidate image, review the complete API release diff,
and refresh rollback readiness. Only then prepare the exact dry-run packet for
the registered adapter. Dry-run and live execution each require a fresh signed
approval and the corresponding exact runbook confirmation; prior NCD approvals
do not apply. No target digest or signing packet was fabricated in this pass.

Deploying this API image ships caller repairs only. It does not create missing
internal server endpoints, fix the `korenet` namespace API port mismatch, establish
tenant/auth bindings, provide durable idempotency or complete global migration and
hydration. Those are separate unresolved implementation prerequisites; no global
orchestrator is approved for activation by this deployment preparation.