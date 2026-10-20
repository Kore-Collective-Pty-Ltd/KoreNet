using System.Text.Json;
using System.Text.Json.Nodes;
using FluentAssertions;
using Microsoft.EntityFrameworkCore;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Engines;
using UniversalOnboarding.Module.Entities;
using UniversalOnboarding.Module.Models;
using UniversalOnboarding.Module.Seeding;
using UniversalOnboarding.Module.Services;
using Xunit;

namespace UniversalOnboarding.Module.Tests;

/// <summary>
/// End-to-end vertical slice: initiate → submit → approve → template → blueprint
/// → DSM generate → validate → approve → plan → apply → OSM → reconcile → ACTIVE.
/// InMemory EF store verifies persistence logic only — production store is MSSQL.
/// </summary>
public class EndToEndTests : IDisposable
{
    private readonly OnboardingDbContext _db;
    private readonly OnboardingService _onboarding;
    private readonly DsmService _dsm;
    private readonly ObservedStateService _osm;
    private readonly DsmEngine _engine = new(new DsmHasher());

    public EndToEndTests()
    {
        var options = new DbContextOptionsBuilder<OnboardingDbContext>()
            .UseInMemoryDatabase($"onboarding-test-{Guid.NewGuid()}")
            .Options;
        _db = new OnboardingDbContext(options);

        // Seed the catalogue into the test store (same data the hosted seeder ships).
        _db.Capabilities.AddRange(CatalogueSeed.Capabilities());
        _db.ModuleCatalog.AddRange(CatalogueSeed.Modules());
        _db.Templates.AddRange(CatalogueSeed.Templates());
        _db.JurisdictionPacks.AddRange(CatalogueSeed.Jurisdictions());
        _db.Policies.AddRange(CatalogueSeed.Policies());
        _db.SaveChanges();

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
        _osm = new ObservedStateService(_db, _dsm, _engine, hasher, new DriftEngine(),
            new ResourceGraphBuilder(), _onboarding, audit);
    }

    public void Dispose() => _db.Dispose();

    private async Task<OnboardingApplicationEntity> InitiateBankAsync()
        => await _onboarding.InitiateAsync(new OnboardingService.InitiateRequest(
            Kind: "BANK", Subtype: "commercial-bank", EntityName: "Test Commercial Bank",
            Jurisdiction: "ZA", EntryChannel: "public_portal", TemplateKey: null,
            Payload: null, ParentOnboardingId: null, IdempotencyKey: null, Actor: "tester"));

    private static readonly string[] BankChain = { "compliance", "risk", "security", "operations", "final" };
    private static readonly string[] SovereignChain = { "compliance", "security", "architecture", "treasury", "final" };

    private async Task ApproveApplicationAsync(string onboardingId, string[] chain)
    {
        foreach (var stage in chain)
            await _onboarding.ApproveAsync(onboardingId, stage, "approver", "APPROVED", null);
    }

    [Fact]
    public async Task Initiate_GeneratesAllCorrelationIds()
    {
        var app = await InitiateBankAsync();
        app.OnboardingId.Should().StartWith("OB-");
        app.CandidateTenantId.Should().StartWith("TEN-");
        app.KoreId.Should().StartWith("KID-");
        app.WorkflowId.Should().StartWith("WF-");
        app.CorrelationId.Should().StartWith("COR-");
        app.State.Should().Be("STARTED");
        (await _db.AuditEvents.CountAsync(e => e.OnboardingId == app.OnboardingId))
            .Should().BeGreaterThan(0);
    }

    [Fact]
    public async Task IdempotencyKey_ReturnsExistingApplication()
    {
        var req = new OnboardingService.InitiateRequest(
            "VENDOR", null, "Dup Vendor", "GB", "public_portal", null, null, null, "key-1", "tester");
        var first = await _onboarding.InitiateAsync(req);
        var second = await _onboarding.InitiateAsync(req);
        second.ApplicationId.Should().Be(first.ApplicationId);
        (await _db.Applications.CountAsync(a => a.IdempotencyKey == "key-1")).Should().Be(1);
    }

    [Fact]
    public async Task FullLifecycle_Bank_ReachesActive()
    {
        var app = await InitiateBankAsync();
        await _onboarding.PatchAsync(app.OnboardingId,
            new JsonObject { ["templateKey"] = "commercial-bank" }, "tester");
        await _onboarding.SubmitAsync(app.OnboardingId, "tester");

        // template + capability + module resolution
        var (selected, resolution) = await _onboarding.SelectTemplateAsync(
            app.OnboardingId, "commercial-bank", "tester");
        resolution.Ok.Should().BeTrue();
        resolution.OrderedModules.Select(m => m.ModuleKey).Should().Contain("ledger-module");
        TemplateResolver.ParseStringList(selected.CapabilitiesJson).Should().Contain("payments");

        // review + approval chain (bank: compliance/risk/security/operations/final)
        await _onboarding.ApproveAsync(app.OnboardingId, "compliance", "c1", "APPROVED", null);
        await _onboarding.ApproveAsync(app.OnboardingId, "risk", "r1", "APPROVED", null);
        await _onboarding.ApproveAsync(app.OnboardingId, "security", "s1", "APPROVED", null);
        await _onboarding.ApproveAsync(app.OnboardingId, "operations", "o1", "APPROVED", null);
        app = await _onboarding.ApproveAsync(app.OnboardingId, "final", "f1", "APPROVED", null);
        app.State.Should().Be("APPROVED");

        // blueprint → DSM
        var blueprint = await _onboarding.GenerateBlueprintAsync(app.OnboardingId, "tester");
        blueprint.Template.Should().Be("commercial-bank");
        ((JsonValue)blueprint.MssqlArchitecture["engine"]!).GetValue<string>().Should().Be("MSSQL");

        var dsm = await _dsm.GenerateAsync(app.OnboardingId, "tester");
        dsm.State.Should().Be("GENERATED");
        dsm.Hash.Should().HaveLength(64);

        var (validated, errors) = await _dsm.ValidateAsync(dsm.DsmId, "tester");
        errors.Should().BeEmpty();
        validated.State.Should().Be("PENDING_APPROVAL");

        // DSM approval chain from manifest approvals
        foreach (var stage in new[] { "compliance", "risk", "security", "operations", "final" })
            await _dsm.ApproveAsync(dsm.DsmId, stage, "approver", "APPROVED", null, "sig");
        dsm = await _dsm.RequireDsmAsync(dsm.DsmId);
        dsm.State.Should().Be("APPROVED");

        // plan + preflight
        var plan = await _dsm.PlanAsync(dsm.DsmId, "tester");
        plan.State.Should().Be("PLANNED");
        var planDoc = JsonDocument.Parse(plan.PlanJson);
        planDoc.RootElement.GetProperty("items").GetArrayLength().Should().BeGreaterThan(0);

        // apply → complete → observed state → reconcile
        await _dsm.ApplyAsync(plan.PlanId, "tester");
        await _dsm.CompleteApplyAsync(plan.PlanId, "tester");

        var desired = _engine.Deserialize(dsm.ManifestJson);
        var osm = new ObservedStateManifest
        {
            Modules = desired.Modules,
            Databases = desired.Databases,
            Services = desired.Services,
            Agents = desired.Agents,
            Nodes = desired.Nodes,
            Apis = desired.Apis,
            Connectors = desired.Connectors,
            Eventing = desired.Eventing,
            Policies = desired.Policies,
            Credentials = desired.Credentials
        };
        await _osm.IngestAsync(app.OnboardingId, osm, "control_plane", "tester");
        var report = await _osm.ReconcileAsync(dsm.DsmId, "tester");

        report.State.Should().Be("IN_SYNC");
        dsm = await _dsm.RequireDsmAsync(dsm.DsmId);
        dsm.State.Should().Be("ACTIVE");

        // audit fabric coverage — every material step recorded
        var actions = await _db.AuditEvents
            .Where(e => e.OnboardingId == app.OnboardingId)
            .Select(e => e.Action).ToListAsync();
        actions.Should().Contain(new[]
        {
            "OnboardingStarted", "TemplateSelected", "BlueprintGenerated",
            "DSMGenerated", "ProvisioningPlanned", "ProvisioningStarted", "DriftResolved"
        });
    }

    [Fact]
    public async Task Drift_IsDetected_WhenObservedDiffers()
    {
        var app = await InitiateBankAsync();
        await _onboarding.PatchAsync(app.OnboardingId,
            new JsonObject { ["templateKey"] = "commercial-bank" }, "tester");
        await _onboarding.SubmitAsync(app.OnboardingId, "tester");
        await _onboarding.SelectTemplateAsync(app.OnboardingId, "commercial-bank", "tester");
        foreach (var stage in new[] { "compliance", "risk", "security", "operations", "final" })
            await _onboarding.ApproveAsync(app.OnboardingId, stage, "a", "APPROVED", null);
        var dsm = await _dsm.GenerateAsync(app.OnboardingId, "tester");

        var osm = new ObservedStateManifest
        {
            Modules = new List<DsmModule>(),           // everything missing
            Databases = new DsmDatabases(),             // no databases observed
            Credentials = new List<DsmResource>()
        };
        await _osm.IngestAsync(app.OnboardingId, osm, "discovery", "tester");
        var report = await _osm.ReconcileAsync(dsm.DsmId, "tester");

        report.State.Should().BeOneOf("DRIFT_DETECTED", "REQUIRES_APPROVAL");
        report.FindingCount.Should().BeGreaterThan(0);
    }

    [Fact]
    public async Task DsmVersioning_ChainsHashes_AndDiffWorks()
    {
        var app = await InitiateBankAsync();
        await _onboarding.PatchAsync(app.OnboardingId,
            new JsonObject { ["templateKey"] = "commercial-bank" }, "tester");
        await _onboarding.SubmitAsync(app.OnboardingId, "tester");
        await _onboarding.SelectTemplateAsync(app.OnboardingId, "commercial-bank", "tester");
        await ApproveApplicationAsync(app.OnboardingId, BankChain);
        var dsm1 = await _dsm.GenerateAsync(app.OnboardingId, "tester");

        var patch = new JsonObject
        {
            ["capabilities"] = new JsonArray("custody")
        };
        var dsm2 = await _dsm.NewVersionAsync(dsm1.DsmId, patch, "tester", "CHG-1", "switch to custody capability", major: false);

        dsm2.Sequence.Should().Be(dsm1.Sequence + 1);
        dsm2.PreviousHash.Should().Be(dsm1.Hash);
        dsm2.Version.Should().Be(DsmEngine.NextVersion(dsm1.Version, false));

        var diff = await _dsm.DiffAsync(dsm1.DsmId, dsm2.DsmId);
        diff.Should().Contain(e => e.Op == "ADD" && e.Section == "capabilities" && e.Name == "custody");
    }

    [Fact]
    public async Task Apply_Blocked_WhenPreflightFails()
    {
        var app = await InitiateBankAsync();
        await _onboarding.PatchAsync(app.OnboardingId,
            new JsonObject { ["templateKey"] = "commercial-bank" }, "tester");
        await _onboarding.SubmitAsync(app.OnboardingId, "tester");
        await _onboarding.SelectTemplateAsync(app.OnboardingId, "commercial-bank", "tester");
        await ApproveApplicationAsync(app.OnboardingId, BankChain);
        var dsm = await _dsm.GenerateAsync(app.OnboardingId, "tester");
        await _dsm.ValidateAsync(dsm.DsmId, "tester");
        foreach (var stage in new[] { "compliance", "risk", "security", "operations", "final" })
            await _dsm.ApproveAsync(dsm.DsmId, stage, "a", "APPROVED", null, null);

        var plan = await _dsm.PlanAsync(dsm.DsmId, "tester",
            new PreflightEngine.PreflightOptions { DedicatedCapacityAvailable = false });
        // commercial-bank resolves to database_per_tenant → dedicated resources exist → fail
        var act = () => _dsm.ApplyAsync(plan.PlanId, "tester");
        await act.Should().ThrowAsync<InvalidOperationException>().WithMessage("*blocked*");
    }

    [Fact]
    public async Task Policy_BlocksDsmGeneration_ForSharedSovereignTopology()
    {
        // Country with a custom shared-topology override would be blocked by policy
        // if the upgrade path didn't force dedicated — verify the upgrade fires instead.
        var app = await _onboarding.InitiateAsync(new OnboardingService.InitiateRequest(
            "COUNTRY", "country", "Testland", "KE", "sovereign_invitation", null,
            null, null, null, "tester"));
        await _onboarding.PatchAsync(app.OnboardingId,
            new JsonObject { ["templateKey"] = "country" }, "tester");
        await _onboarding.SubmitAsync(app.OnboardingId, "tester");
        await _onboarding.SelectTemplateAsync(app.OnboardingId, "country", "tester");
        await ApproveApplicationAsync(app.OnboardingId, SovereignChain);
        var dsm = await _dsm.GenerateAsync(app.OnboardingId, "tester");
        var manifest = _engine.Deserialize(dsm.ManifestJson);
        manifest.Databases.Topology.Should().Be("dedicated");
        manifest.Databases.Resources.Should().OnlyContain(r => r.Isolation == "dedicated");
    }

    [Fact]
    public async Task Reject_PutsApplicationIntoRejected()
    {
        var app = await InitiateBankAsync();
        await _onboarding.SubmitAsync(app.OnboardingId, "tester");
        app = await _onboarding.RejectAsync(app.OnboardingId, "compliance", "insufficient kyc");
        app.State.Should().Be("REJECTED");
    }
}
