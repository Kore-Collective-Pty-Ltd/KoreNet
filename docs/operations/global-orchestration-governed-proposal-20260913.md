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