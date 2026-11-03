# Relationship Graph (§20 edges, §62 views)

Spec-to-code map for the authoritative relationship graph persisted in MSSQL.

## What it does

Maintains a typed, temporal edge set between onboarded parties and serves two
read models:

- **Graph view** — bounded adjacency subgraph around any root party.
- **Hierarchy view** — the §62 tree: KORENATION_ENTITY → KINGDOM → COUNTRY →
  REGULATOR/BANK → ENTITY → USER.

## Edge vocabulary (§20)

`OWNS`, `CONTROLS`, `MANAGES`, `REGULATES`, `BANKS`, `FUNDS`, `OPERATES`,
`SERVICES`, `GUARANTEES`, `REPORTS_TO`, `MEMBER_OF` — enforced twice:

- `RelationshipGraphEngine.AllowedEdgeTypes` → `ValidateEdge` (also rejects
  self-loops and missing endpoints).
- `CK_relationship_edges_type` CHECK constraint on
  `registry.relationship_edges` (see `sql/027_relationship_graph.sql`).

Hierarchy semantics: authority edges (`OWNS`, `CONTROLS`, `MANAGES`,
`REGULATES`, `OPERATES`, `GUARANTEES`, `FUNDS`) flow parent → child;
`REPORTS_TO` / `MEMBER_OF` flow child → parent; `BANKS` / `SERVICES` are peer
relationships and never create hierarchy links.

## Files

| File | Role |
|---|---|
| `UniversalOnboarding.Module/Entities/GraphEntities.cs` | `RelationshipEdgeEntity` (`registry.relationship_edges`) + `IEntityTypeConfiguration<T>` (indexes on from/to/type, composite triple index, CHECK constraint, datetime2, rowversion). Picked up by `ApplyConfigurationsFromAssembly`; accessed via `_db.Set<T>()` — no DbContext edit. |
| `UniversalOnboarding.Module/Engines/RelationshipGraphEngine.cs` | Pure engine: edge-type sets, `ValidateEdge`, `BuildSubgraph` (bidirectional BFS → `{nodes:[{id,name,kind,onboardingId}],edges:[{from,to,type}]}`). Implements `IScopedService` for fleet self-registration (stateless). |
| `UniversalOnboarding.Module/Services/RelationshipGraphService.cs` | `IScopedService`. `AddEdgeAsync` (fail-closed endpoint resolution via `OnboardingService.GetAsync`, engine validation, active-triple dedupe, `RelationshipEdgeAdded` audit), `RemoveEdgeAsync` (soft-delete via `valid_to`, `RelationshipEdgeRemoved` audit — never hard delete), `EdgesForAsync` (in+out), `GraphViewAsync`, `HierarchyViewAsync` (parent links + authority edges, cycle-guarded). |
| `UniversalOnboarding.Module/Controllers/RelationshipGraphController.cs` | `api/graph` — POST `edges`, DELETE `edges/{id:guid}` (soft), GET `edges/{onboardingId}`, GET `view/{rootId}?depth=`, GET `hierarchy`. Actor via `X-Kore-Actor`. |
| `UniversalOnboarding.Module/sql/027_relationship_graph.sql` | MSSQL DDL: PK, CHECK, filtered unique index `UX_relationship_edges_active_triple` (one active edge per triple), rowversion. |
| `UniversalOnboarding.Module.Tests/RelationshipGraphTests.cs` | xUnit + FluentAssertions + EF InMemory (test-only; production store is MSSQL): validation, fail-closed endpoints, dedupe, soft delete, subgraph depth, hierarchy ordering, cycle tolerance. |

## Invariants

- Both edge endpoints must resolve to real onboarding applications — fail
  closed with `KeyNotFoundException`.
- Re-adding an active `(from, to, type)` triple returns the existing edge;
  the same triple can be re-created only after the prior edge is closed.
- Removal sets `valid_to` and audits; the row is never deleted, so any point
  in the graph's history stays reconstructable.
