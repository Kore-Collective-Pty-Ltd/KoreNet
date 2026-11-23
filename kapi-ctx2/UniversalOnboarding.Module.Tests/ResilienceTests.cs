using System.Text.Json.Nodes;
using FluentAssertions;
using Microsoft.EntityFrameworkCore;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Engines;
using UniversalOnboarding.Module.Entities;
using UniversalOnboarding.Module.Services;
using Xunit;

namespace UniversalOnboarding.Module.Tests;

/// <summary>
/// Resilience vertical slice — §45 cost/capacity, §43 deployment strategy,
/// §42 reconstruction bundle + DR test evidence. InMemory EF store verifies
/// persistence logic only — production store is MSSQL.
/// </summary>
public class ResilienceTests : IDisposable
{
    private readonly OnboardingDbContext _db;
    private readonly OnboardingService _onboarding;
    private readonly DsmService _dsm;
    private readonly ResilienceService _resilience;
    private readonly DsmEngine _engine = new(new DsmHasher());
    private readonly CostCapacityEngine _cc = new();

    public ResilienceTests()
    {
        var options = new DbContextOptionsBuilder<OnboardingDbContext>()
            .UseInMemoryDatabase($"resilience-test-{Guid.NewGuid()}")
            .Options;
        _db = new OnboardingDbContext(options);

        var fsm = new OnboardingStateMachine();
        var templates = new TemplateResolver();
        var capabilities = new CapabilityResolver();
        var policy = new PolicyEngine();
        var hasher = new DsmHasher();
        var audit = new AuditFabric(_db, hasher);
        var registry = new RegistryQueryService(_db);

        _onboarding = new OnboardingService(_db, fsm, templates, capabilities, policy, audit, registry);
        _dsm = new DsmService(_db, _onboarding, registry, templates, capabilities, _engine,
            hasher, new DsmStateMachine(), new DsmDiffEngine(), policy,
            new ProvisioningPlanner(), new PreflightEngine(), audit);
        _resilience = new ResilienceService(_db, _onboarding, _dsm, _engine, audit);
    }

    public void Dispose() => _db.Dispose();

    private OnboardingApplicationEntity SeedApp(string kind)
    {
        var app = new OnboardingApplicationEntity
        {
            OnboardingId = $"OB-{Guid.NewGuid():N}",
            CandidateTenantId = $"TEN-{Guid.NewGuid():N}",
            KoreId = $"KID-{Guid.NewGuid():N}",
            WorkflowId = $"WF-{Guid.NewGuid():N}",
            CorrelationId = $"COR-{Guid.NewGuid():N}",
            Kind = kind,
            EntityName = "Test Entity",
            Jurisdiction = "ZA",
            State = "ACTIVE"
        };
        _db.Applications.Add(app);
        _db.SaveChanges();
        return app;
    }

    private DesiredStateManifestEntity SeedDsm(
        OnboardingApplicationEntity app, string topology,
        string state = "APPROVED", int moduleCount = 1,
        List<string>? capabilities = null, string jurisdiction = "ZA")
    {
        var modules = new List<ModuleCatalogEntity>
        {
            new() { ModuleKey = "ledger-module", Version = "1.0.0", RequiresMssql = true }
        };
        for (var i = 1; i < moduleCount; i++)
            modules.Add(new ModuleCatalogEntity { ModuleKey = $"module-{i}", Version = "1.0.0" });

        var manifest = _engine.Compose(new DsmComposeRequest
        {
            OnboardingId = app.OnboardingId,
            TenantId = app.CandidateTenantId,
            KoreId = app.KoreId,
            CorrelationId = app.CorrelationId,
            TemplateKey = "test-template",
            Jurisdiction = jurisdiction,
            DatabaseTopology = topology,
            Identity = new JsonObject { ["kind"] = app.Kind },
            Capabilities = capabilities ?? new List<string> { "payments" },
            OrderedModules = modules,
            ApprovalChain = new List<string> { "final" }
        });

        var entity = new DesiredStateManifestEntity
        {
            ManifestId = manifest.Metadata.ManifestId,
            OnboardingId = app.OnboardingId,
            TenantId = app.CandidateTenantId,
            KoreId = app.KoreId,
            CorrelationId = app.CorrelationId,
            TemplateKey = "test-template",
            Jurisdiction = jurisdiction,
            Version = manifest.Metadata.Version,
            Sequence = 1,
            State = state,
            ManifestJson = _engine.Serialize(manifest),
            Hash = manifest.Metadata.Hash
        };
        _db.DesiredStateManifests.Add(entity);
        _db.SaveChanges();
        return entity;
    }

    [Fact]
    public async Task DedicatedTopology_SovereignCost_AndBlueGreen()
    {
        var app = SeedApp("COUNTRY");
        var dsm = SeedDsm(app, "dedicated", capabilities: new List<string> { "settlement", "treasury" });

        var report = await _resilience.CostCapacityAsync(dsm.DsmId);
        report.CostClass.Should().Be("SOVEREIGN");
        report.CapacityClass.Should().Be("SOVEREIGN");
        report.DrClass.Should().Be("geo");
        report.MssqlTier.Should().Be("BC_Gen5_8");
        report.ServiceBusTier.Should().Be("Premium");
        report.GrowthModel.ExpectedUsersFactor.Should().BeGreaterThan(1.0);

        var strategy = await _resilience.DeploymentStrategyAsync(dsm.DsmId);
        strategy.Strategy.Should().Be("blue_green");
        strategy.Reason.Should().Contain("dedicated");
        strategy.SwitchCriteria.Should().Contain(c => c.Contains("cutover"));
    }

    [Fact]
    public async Task SharedSmallTenant_Rolling_AndLowCost()
    {
        var app = SeedApp("TENANT");
        var dsm = SeedDsm(app, "shared",
            capabilities: new List<string> { "vendor-management" }, jurisdiction: string.Empty);

        var report = await _resilience.CostCapacityAsync(dsm.DsmId);
        report.CostClass.Should().Be("LOW");
        report.CapacityClass.Should().Be("SMALL");
        report.DrClass.Should().Be("none");
        report.MssqlTier.Should().Be("S0");

        var strategy = await _resilience.DeploymentStrategyAsync(dsm.DsmId);
        strategy.Strategy.Should().Be("rolling");
        strategy.SwitchCriteria.Should().NotBeEmpty();
    }

    [Fact]
    public async Task BankKind_BlueGreen_EvenWithoutDedicatedTopology()
    {
        var app = SeedApp("BANK");
        var dsm = SeedDsm(app, "tenant_schema", capabilities: new List<string> { "payments" });

        var strategy = await _resilience.DeploymentStrategyAsync(dsm.DsmId);
        strategy.Strategy.Should().Be("blue_green");
        strategy.Reason.Should().Contain("BANK");
    }

    [Fact]
    public async Task SettlementCapability_BlueGreen()
    {
        var manifest = _engine.Compose(new DsmComposeRequest
        {
            OnboardingId = "OB-x", TemplateKey = "t", DatabaseTopology = "shared",
            Capabilities = new List<string> { "settlement" },
            OrderedModules = new List<ModuleCatalogEntity>
            {
                new() { ModuleKey = "m1", Version = "1.0.0" }
            }
        });
        _cc.DeploymentStrategy(manifest, "TENANT").Strategy.Should().Be("blue_green");
    }

    [Fact]
    public async Task ReconstructionBundle_ApprovedDsm_AndNoSecretValues()
    {
        var app = SeedApp("COUNTRY");
        var dsm = SeedDsm(app, "dedicated");
        _db.ProvisioningPlans.Add(new ProvisioningPlanEntity
        {
            DsmId = dsm.DsmId,
            OnboardingId = app.OnboardingId,
            PlanJson = "{\"planId\":\"PLAN-test\",\"items\":[]}",
            State = "PLANNED"
        });
        await _db.SaveChangesAsync();

        var bundle = await _resilience.ReconstructionBundleAsync(app.OnboardingId, "tester");

        bundle["latestApprovedDsm"]!["id"]!.GetValue<Guid>().Should().Be(dsm.DsmId);
        bundle["latestApprovedDsm"]!["version"]!.GetValue<string>().Should().Be(dsm.Version);
        bundle["latestApprovedDsm"]!["hash"]!.GetValue<string>().Should().Be(dsm.Hash);
        bundle["latestApprovedDsm"]!["manifest"]!.AsObject().Should().NotBeEmpty();

        var backups = bundle["mssqlBackups"]!.AsArray();
        backups.Count.Should().Be(2); // core + dedicated module database
        backups.Should().OnlyContain(b => b!["geoRedundant"]!.GetValue<bool>());
        backups.Select(b => b!["database"]!.GetValue<string>())
            .Should().Contain(n => n.Contains("core"));

        // secretReferences — Key Vault references only, never secret material.
        var secrets = bundle["secretReferences"]!.AsArray();
        secrets.Count.Should().Be(3);
        secrets.Should().OnlyContain(s =>
            s!["keyVaultRef"]!.GetValue<string>().StartsWith("kv://"));
        var json = bundle.ToJsonString();
        json.Should().NotContain("password").And.NotContain("secretValue");

        bundle["iacReferences"]!.AsArray().Select(x => x!.GetValue<string>())
            .Should().Contain(new[] { "terraform/korenet", "bicep/korenet" });
        bundle["plan"]!.AsObject()["planId"]!.GetValue<string>().Should().Be("PLAN-test");
        bundle["configuration"]!["template"]!.GetValue<string>().Should().Be("test-template");
        bundle["generatedAt"]!.GetValue<string>().Should().NotBeNullOrEmpty();

        (await _db.AuditEvents.CountAsync(e => e.Action == "ReconstructionBundleGenerated"))
            .Should().Be(1);
    }

    [Fact]
    public async Task ReconstructionBundle_FailsClosed_WhenNoApprovedDsm()
    {
        var app = SeedApp("TENANT");
        SeedDsm(app, "shared", state: "GENERATED");
        var act = () => _resilience.ReconstructionBundleAsync(app.OnboardingId, "tester");
        await act.Should().ThrowAsync<KeyNotFoundException>();
    }

    [Fact]
    public async Task DrTestRecords_Persist_AndAudit()
    {
        var app = SeedApp("COUNTRY");
        var dsm = SeedDsm(app, "dedicated");

        var pass = await _resilience.DrTestRecordAsync(
            app.OnboardingId, "tester", "PASS", "evidence://dr-run-1");
        pass.Result.Should().Be("pass");
        pass.DsmId.Should().Be(dsm.DsmId);
        pass.TestedBy.Should().Be("tester");

        await _resilience.DrTestRecordAsync(app.OnboardingId, "tester", "fail", "evidence://dr-run-2");

        var list = await _resilience.ListDrTestsAsync(app.OnboardingId);
        list.Should().HaveCount(2);
        list.Select(r => r.Result).Should().Contain(new[] { "pass", "fail" });
        (await _db.Set<DrTestRecordEntity>().CountAsync(r => r.OnboardingId == app.OnboardingId))
            .Should().Be(2);
        (await _db.AuditEvents.CountAsync(e => e.Action == "DrTestRecorded")).Should().Be(2);
    }

    [Fact]
    public async Task DrTestRecord_RejectsInvalidResult_AndUnknownOnboarding()
    {
        var app = SeedApp("TENANT");
        var bad = () => _resilience.DrTestRecordAsync(app.OnboardingId, "tester", "maybe", null);
        await bad.Should().ThrowAsync<ArgumentException>();

        var missing = () => _resilience.DrTestRecordAsync("OB-nonexistent", "tester", "pass", null);
        await missing.Should().ThrowAsync<KeyNotFoundException>();
    }
}
