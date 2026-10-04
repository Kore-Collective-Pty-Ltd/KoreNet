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
/// Safe Decommissioning (§44): REQUEST OFFBOARD → IMPACT ANALYSIS → RETENTION
/// CHECK → REGULATORY CHECK → MSSQL BACKUP → APPROVAL → REVOKE ACCESS →
/// DEACTIVATE → ARCHIVE → DECOMMISSION. InMemory EF store verifies persistence
/// logic only — production store is MSSQL.
/// </summary>
public class DecommissionTests : IDisposable
{
    private readonly OnboardingDbContext _db;
    private readonly OnboardingService _onboarding;
    private readonly DsmService _dsm;
    private readonly ObservedStateService _osm;
    private readonly DecommissioningService _offboard;
    private readonly DsmEngine _engine = new(new DsmHasher());

    private static readonly string[] BankChain = { "compliance", "risk", "security", "operations", "final" };

    public DecommissionTests()
    {
        var options = new DbContextOptionsBuilder<OnboardingDbContext>()
            .UseInMemoryDatabase($"decommission-test-{Guid.NewGuid()}")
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
        _offboard = new DecommissioningService(_db, _onboarding, _dsm, registry, _engine,
            new ResourceGraphBuilder(), new DecommissioningStateMachine(),
            new DsmStateMachine(), fsm, audit);
    }

    public void Dispose() => _db.Dispose();

    /// <summary>Run the real onboarding pipeline to an ACTIVE DSM, then mark the app ACTIVE.</summary>
    private async Task<(OnboardingApplicationEntity App, DesiredStateManifestEntity Dsm)> ActivateBankAsync()
    {
        var app = await _onboarding.InitiateAsync(new OnboardingService.InitiateRequest(
            Kind: "BANK", Subtype: "commercial-bank", EntityName: "Decommission Test Bank",
            Jurisdiction: "ZA", EntryChannel: "public_portal", TemplateKey: null,
            Payload: null, ParentOnboardingId: null, IdempotencyKey: null, Actor: "tester"));
        await _onboarding.PatchAsync(app.OnboardingId,
            new JsonObject { ["templateKey"] = "commercial-bank" }, "tester");
        await _onboarding.SubmitAsync(app.OnboardingId, "tester");
        await _onboarding.SelectTemplateAsync(app.OnboardingId, "commercial-bank", "tester");
        foreach (var stage in BankChain)
            await _onboarding.ApproveAsync(app.OnboardingId, stage, "approver", "APPROVED", null);

        var dsm = await _dsm.GenerateAsync(app.OnboardingId, "tester");
        await _dsm.ValidateAsync(dsm.DsmId, "tester");
        foreach (var stage in BankChain)
            await _dsm.ApproveAsync(dsm.DsmId, stage, "approver", "APPROVED", null, "sig");

        var plan = await _dsm.PlanAsync(dsm.DsmId, "tester");
        await _dsm.ApplyAsync(plan.PlanId, "tester");
        await _dsm.CompleteApplyAsync(plan.PlanId, "tester");

        var desired = _engine.Deserialize(dsm.ManifestJson);
        await _osm.IngestAsync(app.OnboardingId, new ObservedStateManifest
        {
            Modules = desired.Modules, Databases = desired.Databases, Services = desired.Services,
            Agents = desired.Agents, Nodes = desired.Nodes, Apis = desired.Apis,
            Connectors = desired.Connectors, Eventing = desired.Eventing,
            Policies = desired.Policies, Credentials = desired.Credentials
        }, "control_plane", "tester");
        await _osm.ReconcileAsync(dsm.DsmId, "tester");

        // The certification→activation leg is driven by external gates; seed the
        // app as ACTIVE directly — the DSM is genuinely ACTIVE at this point.
        app = await _onboarding.RequireAsync(app.OnboardingId);
        app.State = "ACTIVE";
        app.ActivatedAt = DateTime.UtcNow.AddYears(-8); // older than ZA 7-year retention
        app.CreatedAt = DateTime.UtcNow.AddYears(-8);
        await _db.SaveChangesAsync();
        return (app, await _dsm.RequireDsmAsync(dsm.DsmId));
    }

    private async Task<DecommissioningCaseEntity> AdvanceToApprovalAsync(Guid caseId, string? backupRef)
    {
        var c = await _offboard.AdvanceAsync(caseId, "ops");           // → RETENTION_CHECK
        c.State.Should().Be("RETENTION_CHECK");
        c = await _offboard.AdvanceAsync(caseId, "ops");             // → REGULATORY_CHECK
        c.State.Should().Be("REGULATORY_CHECK");
        c = await _offboard.AdvanceAsync(caseId, "ops", backupRef);  // → BACKUP_COMPLETE
        c.State.Should().Be("BACKUP_COMPLETE");
        c = await _offboard.AdvanceAsync(caseId, "ops");             // → AWAITING_APPROVAL
        c.State.Should().Be("AWAITING_APPROVAL");
        return c;
    }

    [Fact]
    public async Task Request_CreatesCase_WithResourceGraphImpact()
    {
        var (app, dsm) = await ActivateBankAsync();

        var @case = await _offboard.RequestAsync(app.OnboardingId, "tenant exit", "ops");

        @case.State.Should().Be("IMPACT_ANALYSIS");
        @case.OnboardingId.Should().Be(app.OnboardingId);
        @case.TenantId.Should().Be(app.CandidateTenantId);
        @case.RequestedBy.Should().Be("ops");

        var impact = JsonDocument.Parse(@case.ImpactJson).RootElement;
        impact.GetProperty("hasDsm").GetBoolean().Should().BeTrue();
        impact.GetProperty("dsmId").GetString().Should().Be(dsm.DsmId.ToString());
        var counts = impact.GetProperty("counts");
        counts.GetProperty("modules").GetInt32().Should().BeGreaterThan(0);
        counts.GetProperty("mssqlDatabases").GetInt32().Should().BeGreaterThan(0);
        counts.GetProperty("graphNodes").GetInt32().Should().BeGreaterThan(0);
        counts.GetProperty("graphEdges").GetInt32().Should().BeGreaterThan(0);
        impact.GetProperty("modules").EnumerateArray()
            .Select(e => e.GetString()).Should().Contain("ledger-module");

        (await _db.AuditEvents.CountAsync(e =>
            e.OnboardingId == app.OnboardingId && e.Action.StartsWith("Decommission")))
            .Should().BeGreaterThan(0);
    }

    [Fact]
    public async Task Advance_BlocksBackupStage_WithoutBackupRef()
    {
        var (app, _) = await ActivateBankAsync();
        var @case = await _offboard.RequestAsync(app.OnboardingId, "tenant exit", "ops");
        await _offboard.AdvanceAsync(@case.CaseId, "ops");   // → RETENTION_CHECK
        await _offboard.AdvanceAsync(@case.CaseId, "ops");   // → REGULATORY_CHECK

        var act = () => _offboard.AdvanceAsync(@case.CaseId, "ops"); // no backupRef
        await act.Should().ThrowAsync<InvalidOperationException>().WithMessage("*backup*");

        @case = await _offboard.RequireAsync(@case.CaseId);
        @case.State.Should().Be("REGULATORY_CHECK");
    }

    [Fact]
    public async Task FullApprovePath_ReachesDecommissioned_AppArchived()
    {
        var (app, dsm) = await ActivateBankAsync();

        var @case = await _offboard.RequestAsync(app.OnboardingId, "tenant exit", "ops");
        @case = await AdvanceToApprovalAsync(@case.CaseId, "sql://backups/ten-xyz/full-2026-07-30.bak");

        // retention + regulatory evidence persisted along the way
        var retention = JsonDocument.Parse(@case.RetentionJson).RootElement;
        retention.GetProperty("jurisdictionKey").GetString().Should().Be("ZA");
        retention.GetProperty("verdict").GetString().Should().Be("RETENTION_MET");
        var regulatory = JsonDocument.Parse(@case.RegulatoryJson).RootElement;
        regulatory.GetProperty("verdict").GetString().Should().Be("PASS");
        @case.BackupRef.Should().Be("sql://backups/ten-xyz/full-2026-07-30.bak");

        @case = await _offboard.ApproveAsync(@case.CaseId, "compliance-officer", "APPROVED", "exit confirmed");

        @case.State.Should().Be("DECOMMISSIONED");
        @case.DecidedBy.Should().Be("compliance-officer");
        @case.DecidedAt.Should().NotBeNull();
        @case.CompletedAt.Should().NotBeNull();

        app = await _onboarding.RequireAsync(app.OnboardingId);
        app.State.Should().Be("ARCHIVED");

        dsm = await _dsm.RequireDsmAsync(dsm.DsmId);
        dsm.State.Should().Be("ARCHIVED");

        // the teardown produced an offboard approval record + revoke evidence
        (await _db.Approvals.CountAsync(a =>
            a.OnboardingId == app.OnboardingId && a.Subject == "offboard" && a.Decision == "APPROVED"))
            .Should().Be(1);
        (await _db.AuditEvents.CountAsync(e =>
            e.OnboardingId == app.OnboardingId && e.Action == "DecommissionAccessRevoked"))
            .Should().Be(1);
        // state events capture the app's own TERMINATED + ARCHIVED transitions
        var events = await _db.StateEvents.Where(e => e.OnboardingId == app.OnboardingId)
            .Select(e => e.ToState).ToListAsync();
        events.Should().Contain(new[] { "TERMINATED", "ARCHIVED" });
    }

    [Fact]
    public async Task Reject_ClosesCase_LeavesApplicationUntouched()
    {
        var (app, dsm) = await ActivateBankAsync();

        var @case = await _offboard.RequestAsync(app.OnboardingId, "tenant exit", "ops");
        @case = await AdvanceToApprovalAsync(@case.CaseId, "sql://backups/ten-xyz/full.bak");

        @case = await _offboard.ApproveAsync(@case.CaseId, "compliance-officer", "REJECTED", "retention dispute");

        @case.State.Should().Be("REJECTED");
        @case.DecidedBy.Should().Be("compliance-officer");
        @case.CompletedAt.Should().BeNull();

        app = await _onboarding.RequireAsync(app.OnboardingId);
        app.State.Should().Be("ACTIVE");
        dsm = await _dsm.RequireDsmAsync(dsm.DsmId);
        dsm.State.Should().Be("ACTIVE");
    }

    [Fact]
    public async Task Request_ReturnsOpenCase_WhenOneExists()
    {
        var (app, _) = await ActivateBankAsync();
        var first = await _offboard.RequestAsync(app.OnboardingId, "tenant exit", "ops");
        var second = await _offboard.RequestAsync(app.OnboardingId, "duplicate", "ops");
        second.CaseId.Should().Be(first.CaseId);
        (await _db.DecommissioningCases.CountAsync(c => c.OnboardingId == app.OnboardingId))
            .Should().Be(1);
    }

    [Fact]
    public async Task Request_Works_WithoutDsm_MinimalImpact()
    {
        var app = await _onboarding.InitiateAsync(new OnboardingService.InitiateRequest(
            "VENDOR", null, "Small Vendor", "ZA", "public_portal", null, null, null, null, "tester"));

        var @case = await _offboard.RequestAsync(app.OnboardingId, "vendor exit", "ops");

        @case.State.Should().Be("IMPACT_ANALYSIS");
        var impact = JsonDocument.Parse(@case.ImpactJson).RootElement;
        impact.GetProperty("hasDsm").GetBoolean().Should().BeFalse();
    }

    [Fact]
    public async Task Get_And_List_Work()
    {
        var (app, _) = await ActivateBankAsync();
        var @case = await _offboard.RequestAsync(app.OnboardingId, "tenant exit", "ops");

        (await _offboard.GetAsync(@case.CaseId))!.State.Should().Be("IMPACT_ANALYSIS");
        var list = await _offboard.ListAsync(onboardingId: app.OnboardingId);
        list.Should().ContainSingle(c => c.CaseId == @case.CaseId);
        var byState = await _offboard.ListAsync(state: "IMPACT_ANALYSIS");
        byState.Should().Contain(c => c.CaseId == @case.CaseId);
    }
}
