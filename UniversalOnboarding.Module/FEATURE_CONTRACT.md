# Universal Onboarding — Feature Agent Contract

Binding rules for all agents contributing features to `UniversalOnboarding.Module`.
Violating these causes merge collisions across ~26 parallel workstreams.

## Absolute rules

1. **MSSQL ONLY.** No Npgsql, no PostgreSQL references. The module configures
   `UseSqlServer` in `Program.cs` — never add another provider.
2. **DO NOT EDIT shared files.** Forbidden:
   - `Program.cs`
   - `Data/OnboardingDbContext.cs`
   - `Services/OnboardingService.cs`, `DsmService.cs`, `ObservedStateService.cs`,
     `AuditFabric.cs`, `RegistryQueryService.cs`
   - `Entities/OnboardingEntities.cs`, `RegistryEntities.cs`,
     `DesiredStateEntities.cs`, `LifecycleEntities.cs`, `ManifestModels.cs` (Models)
   - `Engines/` existing files (StateMachines, DsmEngine, DsmDiffEngine,
     DsmHasher, TemplateResolver, CapabilityResolver, PolicyEngine,
     ProvisioningPlanner, PreflightEngine, DriftEngine, ResourceGraphBuilder)
   - existing controllers, `Seeding/CatalogueSeed.cs`, `CatalogueSeedService.cs`
   - existing test files, `sql/001_universal_onboarding_mssql.sql`
   You MAY read all of them — patterns must be followed.
3. **New code = new files only**, using your assigned names/routes.

## How to integrate

- **Persistence:** create entity classes in your own `Entities/<Feature>Entities.cs`
  (same attribute style as existing entities: `[Table(..., Schema = "...")]`,
  `uniqueidentifier` keys, `datetime2`, `nvarchar`, `[Timestamp] byte[] RowVersion`).
  Register each via an `IEntityTypeConfiguration<T>` class — picked up by
  `ApplyConfigurationsFromAssembly`. Access via `_db.Set<T>()` — **no DbSet edits**.
  Keep FK references light (no navigation required into existing entities).
- **DI:** implement `IScopedService` (`UniversalOnboarding.Module.Services`) on your
  service class — auto-registered scoped. `IHostedService` classes are also
  auto-registered. Do not touch Program.cs.
- **Injectables:** you may inject `OnboardingDbContext`, `AuditFabric`,
  `OnboardingService`, `DsmService`, `ObservedStateService`,
  `RegistryQueryService`, and the singleton engines (see Program.cs registrations).
- **Audit:** call `AuditFabric.LogAsync(action, actor, correlationId, ...)` for every
  material state change — correlation IDs are mandatory.
- **Controllers:** one new file `Controllers/<Feature>Controller.cs`, route prefix
  `api/<your-assigned-route>`, actor from `X-Kore-Actor` header (see OnboardingController).
- **Tests:** new file(s) in `UniversalOnboarding.Module.Tests/` named
  `<Feature>Tests.cs`. xUnit + FluentAssertions + EF InMemory, same fixture style
  as `EndToEndTests.cs` (read it first). Do not modify existing test files.
- **SQL:** add `sql/<NNN>_<feature>.sql` fragment (N assigned to you) following
  `sql/001_universal_onboarding_mssql.sql` conventions: schemas, PKs, FKs, unique
  constraints, `rowversion`, `datetime2`, temporal-history where justified.
- **Docs:** add `Documentation/onboarding/features/<feature>.md` — short spec-to-code map.

## Build verification

Build the MODULE ONLY with an isolated obj path (parallel agents share bin/obj):

```
dotnet build UniversalOnboarding.Module/UniversalOnboarding.Module.csproj -c Debug \
  -p:BuildProjectReferences=false -p:BaseIntermediateOutputPath=<your-unique-path>\obj\ \
  -p:OutputPath=<your-unique-path>\bin\
```

Do NOT `dotnet test` (the test project would rebuild the module into shared paths).
Compile-clean is the bar; the orchestrator runs the full suite at integration.

## Quality bar

Real implementations only — no TODOs, stubs, or mocks. Fail closed on missing
data. Compact, idiomatic C# matching surrounding style. No new NuGet packages
unless already referenced by the module csproj.
