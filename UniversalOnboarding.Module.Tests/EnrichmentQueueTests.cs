using System.Text.Json;
using FluentAssertions;
using Microsoft.EntityFrameworkCore;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Engines;
using UniversalOnboarding.Module.Entities;
using UniversalOnboarding.Module.Seeding;
using UniversalOnboarding.Module.Services;
using Xunit;

namespace UniversalOnboarding.Module.Tests;

/// <summary>
/// Module Enrichment Queue (§13): completeness scoring, catalogue scans,
/// resolution-triggered queue items, state machine, and orphan detection.
/// InMemory EF store verifies persistence logic only — production store is MSSQL.
/// </summary>
public class EnrichmentQueueTests : IDisposable
{
    private readonly OnboardingDbContext _db;
    private readonly EnrichmentQueueService _svc;

    public EnrichmentQueueTests()
    {
        var options = new DbContextOptionsBuilder<OnboardingDbContext>()
            .UseInMemoryDatabase($"enrichment-test-{Guid.NewGuid()}")
            .Options;
        _db = new OnboardingDbContext(options);
        _svc = new EnrichmentQueueService(_db, new AuditFabric(_db, new DsmHasher()));
    }

    public void Dispose() => _db.Dispose();

    /// <summary>A module with every §13 required field populated.</summary>
    private static ModuleCatalogEntity CompleteModule(string key) => new()
    {
        ModuleKey = key,
        Name = key,
        Owner = "korenet-platform",
        Version = "1.0.0",
        Description = "fully populated module",
        RequiresMssql = true,
        InfrastructureJson = """["azure-sql","elastic-pool"]""",
        DependenciesJson = """["core-audit"]""",
        ApisJson = """["/api/x"]""",
        RolesJson = """["x.admin"]""",
        JurisdictionsJson = """["ZA"]""",
        EntityKindsJson = """["BANK"]""",
        SecurityLevel = "high",
        ComplianceJson = """["pci-dss"]""",
        TrainingJson = """["x-fundamentals"]""",
        Maturity = "stable",
        ProductionStatus = "production"
    };

    // ---------- ModuleCompletenessEngine (pure) ----------

    [Fact]
    public void CompleteModule_HasNoMissingFields_AndScores100()
    {
        var module = CompleteModule("complete-mod");
        ModuleCompletenessEngine.MissingFields(module).Should().BeEmpty();
        ModuleCompletenessEngine.CompletenessScore(module).Should().Be(100);
        ModuleCompletenessEngine.IsComplete(module).Should().BeTrue();
    }

    [Fact]
    public void SparseModule_ListsEveryGap_AndScoresBelow100()
    {
        var module = new ModuleCatalogEntity { ModuleKey = "sparse" };
        var missing = ModuleCompletenessEngine.MissingFields(module);
        missing.Should().Contain(new[]
        {
            "description", "owner", "apis", "roles", "jurisdiction",
            "entityTypes", "complianceRequirements", "training", "productionStatus"
        });
        // Declared-but-empty is fine for dependencies; no MSSQL needed.
        missing.Should().NotContain(new[] { "dependencies", "mssqlRequirements",
            "version", "securityLevel" });
        ModuleCompletenessEngine.CompletenessScore(module).Should().BeLessThan(100);
        ModuleCompletenessEngine.IsComplete(module).Should().BeFalse();
    }

    [Fact]
    public void Dependencies_MustBeDeclaredAsJsonArray()
    {
        var module = CompleteModule("dep-mod");
        module.DependenciesJson = "not-json";
        ModuleCompletenessEngine.MissingFields(module).Should().Contain("dependencies");

        module.DependenciesJson = "{}"; // object, not array — malformed for the spec
        ModuleCompletenessEngine.MissingFields(module).Should().Contain("dependencies");

        module.DependenciesJson = "[]"; // declared empty — module has no deps
        ModuleCompletenessEngine.MissingFields(module).Should().NotContain("dependencies");
    }

    [Fact]
    public void MssqlRequirements_OnlyMissingWhenModuleRequiresMssql()
    {
        var module = CompleteModule("infra-mod");
        module.InfrastructureJson = "[]";

        module.RequiresMssql = true;
        ModuleCompletenessEngine.MissingFields(module).Should().Contain("mssqlRequirements");

        module.RequiresMssql = false; // no MSSQL needed → nothing to declare
        ModuleCompletenessEngine.MissingFields(module).Should().NotContain("mssqlRequirements");
    }

    [Fact]
    public void ProductionStatus_EnrichmentQueue_CountsAsMissing()
    {
        var module = CompleteModule("status-mod");
        module.ProductionStatus = "enrichment_queue";
        ModuleCompletenessEngine.MissingFields(module).Should().Contain("productionStatus");
        ModuleCompletenessEngine.CompletenessScore(module).Should().BeLessThan(100);
    }

    // ---------- ScanAsync ----------

    [Fact]
    public async Task Scan_QueuesIncompleteModules_AndAudits()
    {
        _db.ModuleCatalog.AddRange(CatalogueSeed.Modules());
        await _db.SaveChangesAsync();

        var result = await _svc.ScanAsync("tester");

        result.Scanned.Should().Be(CatalogueSeed.Modules().Count());
        result.Queued.Should().BeGreaterThan(0);

        var items = await _svc.QueueAsync(EnrichmentItemState.Queued);
        // The seeded enrichment-queue example must be queued.
        var lab = items.Should().Contain(i => i.ModuleKey == "quantum-routing-lab").Subject;
        lab.DetectedBy.Should().Be("scan");
        lab.RequestedBy.Should().Be("tester");
        JsonSerializer.Deserialize<List<string>>(lab.MissingFieldsJson)!
            .Should().Contain("productionStatus");

        (await _db.AuditEvents.AnyAsync(e => e.Action == "EnrichmentScanComplete"))
            .Should().BeTrue();
    }

    [Fact]
    public async Task Scan_ResolvesPreviouslyQueued_WhenModuleFixed()
    {
        var module = new ModuleCatalogEntity { ModuleKey = "fixme", Name = "Fix Me" };
        _db.ModuleCatalog.Add(module);
        await _db.SaveChangesAsync();

        await _svc.ScanAsync("tester");
        var item = (await _svc.QueueAsync()).Should().ContainSingle().Subject;
        item.State.Should().Be(EnrichmentItemState.Queued);

        // Enrich the module — fill every §13 gap and promote the status.
        var fixedModule = await _db.ModuleCatalog.FirstAsync(m => m.ModuleKey == "fixme");
        var complete = CompleteModule("fixme");
        fixedModule.Owner = complete.Owner;
        fixedModule.Description = complete.Description;
        fixedModule.InfrastructureJson = complete.InfrastructureJson;
        fixedModule.ApisJson = complete.ApisJson;
        fixedModule.RolesJson = complete.RolesJson;
        fixedModule.JurisdictionsJson = complete.JurisdictionsJson;
        fixedModule.EntityKindsJson = complete.EntityKindsJson;
        fixedModule.ComplianceJson = complete.ComplianceJson;
        fixedModule.TrainingJson = complete.TrainingJson;
        fixedModule.ProductionStatus = "validated";
        fixedModule.RequiresMssql = true;
        await _db.SaveChangesAsync();

        var second = await _svc.ScanAsync("tester");
        second.Resolved.Should().Be(1);
        second.Queued.Should().Be(0);

        item = (await _svc.QueueAsync()).Should().ContainSingle().Subject;
        item.State.Should().Be(EnrichmentItemState.Resolved);
        item.ResolvedAt.Should().NotBeNull();
    }

    [Fact]
    public async Task Scan_RefreshesMissingFields_OnOpenItem()
    {
        var module = new ModuleCatalogEntity { ModuleKey = "partial", Name = "Partial" };
        _db.ModuleCatalog.Add(module);
        await _db.SaveChangesAsync();
        await _svc.ScanAsync("tester");

        // Fill one gap, leave the rest.
        var tracked = await _db.ModuleCatalog.FirstAsync(m => m.ModuleKey == "partial");
        tracked.Description = "now documented";
        await _db.SaveChangesAsync();
        await _svc.ScanAsync("tester");

        var item = (await _svc.QueueAsync()).Should().ContainSingle().Subject;
        item.State.Should().Be(EnrichmentItemState.Queued); // still open — upsert, not duplicated
        JsonSerializer.Deserialize<List<string>>(item.MissingFieldsJson)!
            .Should().NotContain("description");
    }

    // ---------- RecordFromResolutionAsync ----------

    [Fact]
    public async Task RecordFromResolution_CreatesItemsDetectedByOnboarding_AndDedups()
    {
        _db.ModuleCatalog.AddRange(CatalogueSeed.Modules());
        _db.Capabilities.AddRange(CatalogueSeed.Capabilities());
        await _db.SaveChangesAsync();

        var created = await _svc.RecordFromResolutionAsync(
            "OB-1", new[] { "quantum-routing-lab" });

        created.Should().ContainSingle();
        var item = created[0];
        item.DetectedBy.Should().Be("OB-1");
        item.State.Should().Be(EnrichmentItemState.Queued);
        item.CapabilityKey.Should().BeNull(); // no seeded capability references it

        // Second call for the same module — open item exists → no duplicate.
        var again = await _svc.RecordFromResolutionAsync("OB-1", new[] { "quantum-routing-lab" });
        again.Should().BeEmpty();
        (await _db.Set<ModuleEnrichmentItemEntity>().CountAsync()).Should().Be(1);

        // Audit lands on the onboarding's hash chain.
        (await _db.AuditEvents.AnyAsync(e =>
            e.Action == "EnrichmentQueueRecorded" && e.OnboardingId == "OB-1")).Should().BeTrue();
    }

    [Fact]
    public async Task RecordFromResolution_ResolvesCapabilityKey_WhenKnown()
    {
        var module = new ModuleCatalogEntity { ModuleKey = "cap-mod", Name = "Cap Mod" };
        var capability = new CapabilityEntity
        {
            CapabilityKey = "cap-x", Name = "Cap X", ModuleKeysJson = """["cap-mod"]"""
        };
        _db.ModuleCatalog.Add(module);
        _db.Capabilities.Add(capability);
        await _db.SaveChangesAsync();

        var created = await _svc.RecordFromResolutionAsync("OB-9", new[] { "cap-mod" });
        created.Should().ContainSingle().Which.CapabilityKey.Should().Be("cap-x");
    }

    // ---------- State transitions ----------

    [Fact]
    public async Task ItemLifecycle_EnforcesStateMachine()
    {
        _db.ModuleCatalog.Add(new ModuleCatalogEntity { ModuleKey = "lc-mod", Name = "LC" });
        await _db.SaveChangesAsync();
        await _svc.ScanAsync("tester");
        var item = (await _svc.QueueAsync()).Should().ContainSingle().Subject;

        // QUEUED → ENRICHING
        var enriching = await _svc.EnrichingAsync(item.ItemId, "worker-1");
        enriching.State.Should().Be(EnrichmentItemState.Enriching);

        // ENRICHING → RESOLVED with notes
        var resolved = await _svc.ResolveAsync(item.ItemId, "fields populated", "worker-1");
        resolved.State.Should().Be(EnrichmentItemState.Resolved);
        resolved.ResolutionNotes.Should().Be("fields populated");
        resolved.ResolvedAt.Should().NotBeNull();

        // Terminal states cannot change — fail closed.
        var act = () => _svc.EnrichingAsync(item.ItemId, "worker-1");
        await act.Should().ThrowAsync<InvalidOperationException>();
        var act2 = () => _svc.WaiveAsync(item.ItemId, "too late", "worker-1");
        await act2.Should().ThrowAsync<InvalidOperationException>();
    }

    [Fact]
    public async Task Waive_IsTerminal_AndRecordsNotes()
    {
        _db.ModuleCatalog.Add(new ModuleCatalogEntity { ModuleKey = "waive-mod", Name = "W" });
        await _db.SaveChangesAsync();
        await _svc.ScanAsync("tester");
        var item = (await _svc.QueueAsync()).Should().ContainSingle().Subject;

        var waived = await _svc.WaiveAsync(item.ItemId, "module being retired", "lead");
        waived.State.Should().Be(EnrichmentItemState.Waived);
        waived.ResolutionNotes.Should().Be("module being retired");

        var act = () => _svc.ResolveAsync(item.ItemId, "n/a", "lead");
        await act.Should().ThrowAsync<InvalidOperationException>();
    }

    [Fact]
    public async Task UnknownItem_ThrowsFailClosed()
    {
        var act = () => _svc.ResolveAsync(Guid.NewGuid(), "notes", "tester");
        await act.Should().ThrowAsync<InvalidOperationException>().WithMessage("*not found*");
    }

    // ---------- OrphansAsync ----------

    [Fact]
    public async Task Orphans_SeededCatalogue_HasNoOrphans()
    {
        _db.ModuleCatalog.AddRange(CatalogueSeed.Modules());
        _db.Capabilities.AddRange(CatalogueSeed.Capabilities());
        await _db.SaveChangesAsync();

        var report = await _svc.OrphansAsync("tester");
        report.Ok.Should().BeTrue();
        report.Orphans.Should().BeEmpty();
    }

    [Fact]
    public async Task Orphans_CapabilityWithNoActiveModules_IsReported()
    {
        _db.ModuleCatalog.AddRange(CatalogueSeed.Modules());
        _db.Capabilities.AddRange(CatalogueSeed.Capabilities());
        // Capability whose only module does not exist → missing.
        _db.Capabilities.Add(new CapabilityEntity
        {
            CapabilityKey = "ghost-cap", Name = "Ghost", ModuleKeysJson = """["ghost-module"]"""
        });
        // Capability whose only module is still in the enrichment queue → inactive.
        _db.Capabilities.Add(new CapabilityEntity
        {
            CapabilityKey = "lab-cap", Name = "Lab",
            ModuleKeysJson = """["quantum-routing-lab"]"""
        });
        await _db.SaveChangesAsync();

        var report = await _svc.OrphansAsync("tester");

        report.Ok.Should().BeFalse();
        var ghost = report.Orphans.Should().Contain(o => o.CapabilityKey == "ghost-cap").Subject;
        ghost.MissingModules.Should().Contain("ghost-module");
        var lab = report.Orphans.Should().Contain(o => o.CapabilityKey == "lab-cap").Subject;
        lab.InactiveModules.Should().Contain("quantum-routing-lab");

        // Fail-closed signal is audited, not silent.
        (await _db.AuditEvents.AnyAsync(e => e.Action == "EnrichmentOrphansDetected"))
            .Should().BeTrue();
    }

    [Fact]
    public async Task Orphans_DeprecatedOnlyModules_AreInactive()
    {
        _db.ModuleCatalog.Add(new ModuleCatalogEntity
        {
            ModuleKey = "old-mod", Name = "Old", ProductionStatus = "deprecated"
        });
        _db.Capabilities.Add(new CapabilityEntity
        {
            CapabilityKey = "old-cap", Name = "Old Cap", ModuleKeysJson = """["old-mod"]"""
        });
        await _db.SaveChangesAsync();

        var report = await _svc.OrphansAsync("tester");
        report.Ok.Should().BeFalse();
        report.Orphans.Should().ContainSingle()
            .Which.InactiveModules.Should().Contain("old-mod");
    }

    [Fact]
    public async Task Scan_WaivesOpenItems_WhenModuleDeprecated()
    {
        _db.ModuleCatalog.Add(new ModuleCatalogEntity { ModuleKey = "dep-mod", Name = "Dep" });
        await _db.SaveChangesAsync();
        await _svc.ScanAsync("tester");

        var tracked = await _db.ModuleCatalog.FirstAsync(m => m.ModuleKey == "dep-mod");
        tracked.ProductionStatus = "deprecated";
        await _db.SaveChangesAsync();

        var result = await _svc.ScanAsync("tester");
        result.Waived.Should().Be(1);
        var item = (await _svc.QueueAsync()).Should().ContainSingle().Subject;
        item.State.Should().Be(EnrichmentItemState.Waived);
    }
}
