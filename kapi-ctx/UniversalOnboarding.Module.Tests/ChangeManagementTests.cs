using System.Text.Json;
using System.Text.Json.Nodes;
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
/// Change management (§40) + rollback (§41): governed REQUEST CHANGE → POLICY
/// → DSM vNEXT → DIFF, and the rollback plan/execute path through the DSM FSM.
/// InMemory EF store verifies persistence logic only — production store is MSSQL.
/// </summary>
public class ChangeManagementTests : IDisposable
{
    private readonly OnboardingDbContext _db;
    private readonly OnboardingService _onboarding;
    private readonly DsmService _dsm;
    private readonly ChangeManagementService _svc;
    private readonly DsmEngine _engine = new(new DsmHasher());

    private static readonly string[] BankChain = { "compliance", "risk", "security", "operations", "final" };

    public ChangeManagementTests()
    {
        var options = new DbContextOptionsBuilder<OnboardingDbContext>()
            .UseInMemoryDatabase($"change-test-{Guid.NewGuid()}")
            .Options;
        _db = new OnboardingDbContext(options);

        _db.Capabilities.AddRange(CatalogueSeed.Capabilities());
        _db.ModuleCatalog.AddRange(CatalogueSeed.Modules());
        _db.Templates.AddRange(CatalogueSeed.Templates());
        _db.JurisdictionPacks.AddRange(CatalogueSeed.Jurisdictions());
        _db.Policies.AddRange(CatalogueSeed.Policies());
        _db.SaveChanges();

        var templates = new TemplateResolver();
        var capabilities = new CapabilityResolver();
        var policy = new PolicyEngine();
        var hasher = new DsmHasher();
        var audit = new AuditFabric(_db, hasher);
        var registry = new RegistryQueryService(_db);

        _onboarding = new OnboardingService(_db, new OnboardingStateMachine(),
            templates, capabilities, policy, audit, registry);
        _dsm = new DsmService(_db, _onboarding, registry, templates, capabilities, _engine,
            hasher, new DsmStateMachine(), new DsmDiffEngine(), policy,
            new ProvisioningPlanner(), new PreflightEngine(), audit);
        _svc = new ChangeManagementService(_db, _onboarding, _dsm, _engine,
            new DsmStateMachine(), audit);
    }

    public void Dispose() => _db.Dispose();

    /// <summary>Initiate → submit → template → approve → DSM GENERATED.</summary>
    private async Task<DesiredStateManifestEntity> GenerateBankDsmAsync()
    {
        var app = await _onboarding.InitiateAsync(new OnboardingService.InitiateRequest(
            Kind: "BANK", Subtype: "commercial-bank", EntityName: "Test Commercial Bank",
            Jurisdiction: "ZA", EntryChannel: "public_portal", TemplateKey: null,
            Payload: null, ParentOnboardingId: null, IdempotencyKey: null, Actor: "tester"));
        await _onboarding.PatchAsync(app.OnboardingId,
            new JsonObject { ["templateKey"] = "commercial-bank" }, "tester");
        await _onboarding.SubmitAsync(app.OnboardingId, "tester");
        await _onboarding.SelectTemplateAsync(app.OnboardingId, "commercial-bank", "tester");
        foreach (var stage in BankChain)
            await _onboarding.ApproveAsync(app.OnboardingId, stage, "a", "APPROVED", null);
        return await _dsm.GenerateAsync(app.OnboardingId, "tester");
    }

    /// <summary>Change → validate → approve → plan → apply → APPLIED plan + DSM.</summary>
    private async Task<(DesiredStateManifestEntity Base, DesiredStateManifestEntity Next, ProvisioningPlanEntity Plan)>
        ApplyChangedDsmAsync()
    {
        var dsm1 = await GenerateBankDsmAsync();
        var change = await _svc.RequestChangeAsync(dsm1.OnboardingId, dsm1.DsmId,
            new JsonObject { ["capabilities"] = new JsonArray("payments", "custody") },
            "CHG-100", "add custody capability", major: false, "tester");

        var dsm2 = await _dsm.RequireDsmAsync(change.NewDsmId!.Value);
        var (_, errors) = await _dsm.ValidateAsync(dsm2.DsmId, "tester");
        errors.Should().BeEmpty();
        foreach (var stage in BankChain)
            await _dsm.ApproveAsync(dsm2.DsmId, stage, "a", "APPROVED", null, null);

        var plan = await _dsm.PlanAsync(dsm2.DsmId, "tester");
        await _dsm.ApplyAsync(plan.PlanId, "tester");
        await _dsm.CompleteApplyAsync(plan.PlanId, "tester");
        return (dsm1, await _dsm.RequireDsmAsync(dsm2.DsmId), plan);
    }

    [Fact]
    public async Task RequestChange_CreatesNewDsmVersion_AndRecordsDiff()
    {
        var dsm1 = await GenerateBankDsmAsync();

        var change = await _svc.RequestChangeAsync(dsm1.OnboardingId, dsm1.DsmId,
            new JsonObject { ["capabilities"] = new JsonArray("custody") },
            "CHG-1", "switch to custody", major: false, "tester");

        change.State.Should().Be("DSM_GENERATED");
        change.NewDsmId.Should().NotBeNull();
        change.PolicyJson.Should().Contain("production-change-approved-dsm");

        var dsm2 = await _dsm.RequireDsmAsync(change.NewDsmId!.Value);
        dsm2.Sequence.Should().Be(dsm1.Sequence + 1);
        dsm2.SupersedesDsmId.Should().Be(dsm1.DsmId);
        dsm2.PreviousHash.Should().Be(dsm1.Hash);
        dsm2.Version.Should().Be(DsmEngine.NextVersion(dsm1.Version, false));
        dsm2.ChangeTicket.Should().Be("CHG-1");

        var diff = JsonDocument.Parse(change.DiffJson).RootElement;
        diff.EnumerateArray().Should().Contain(e =>
            e.GetProperty("op").GetString() == "ADD"
            && e.GetProperty("name").GetString() == "custody");

        var actions = await _db.AuditEvents
            .Where(e => e.OnboardingId == dsm1.OnboardingId)
            .Select(e => e.Action).ToListAsync();
        actions.Should().Contain("ChangeRequested");
    }

    [Fact]
    public async Task RequestChange_Blocked_WhenPolicyDenies()
    {
        _db.Policies.Add(new PolicyEntity
        {
            PolicyKey = "test-change-deny", Name = "Test deny", Phase = "change",
            RuleJson = JsonSerializer.Serialize(new
            {
                all = new object[] { new { path = "kind", op = "eq", value = "BANK" } }
            }),
            Decision = "DENY", Reason = "test deny", Severity = "high", Enabled = true
        });
        await _db.SaveChangesAsync();

        var dsm1 = await GenerateBankDsmAsync();
        var act = () => _svc.RequestChangeAsync(dsm1.OnboardingId, dsm1.DsmId,
            new JsonObject(), "CHG-2", "denied change", major: false, "tester");

        await act.Should().ThrowAsync<InvalidOperationException>().WithMessage("*blocked*");

        var blocked = await _db.ChangeRequests
            .SingleAsync(c => c.OnboardingId == dsm1.OnboardingId);
        blocked.State.Should().Be("BLOCKED");
        blocked.NewDsmId.Should().BeNull();
        blocked.PolicyJson.Should().Contain("test-change-deny");
    }

    [Fact]
    public async Task RollbackPlan_GeneratesReverseItems_AndMssqlBackupRefs()
    {
        var (dsm1, dsm2, plan) = await ApplyChangedDsmAsync();

        var rb = await _svc.GenerateRollbackPlanAsync(plan.PlanId, "ops");

        rb.State.Should().Be("PLANNED");
        rb.DsmId.Should().Be(dsm2.DsmId);
        rb.TargetDsmId.Should().Be(dsm1.DsmId);

        var doc = JsonDocument.Parse(rb.PlanJson).RootElement;
        doc.GetProperty("requiresApproval").GetBoolean().Should().BeTrue();
        doc.GetProperty("targetDsmId").GetString().Should().Be(dsm1.DsmId.ToString());
        doc.GetProperty("targetHash").GetString().Should().Be(dsm1.Hash);
        doc.GetProperty("mssqlBackupRefs").GetArrayLength().Should().BeGreaterThan(0);

        var reverse = doc.GetProperty("reverseItems");
        reverse.GetArrayLength().Should().BeGreaterThan(0);
        // Forward plan is all "create" — reversal must be all "remove".
        reverse.EnumerateArray().Should().OnlyContain(i =>
            i.GetProperty("action").GetString() == "remove");

        var actions = await _db.AuditEvents
            .Where(e => e.OnboardingId == dsm2.OnboardingId)
            .Select(e => e.Action).ToListAsync();
        actions.Should().Contain("RollbackPlanGenerated");
    }

    [Fact]
    public async Task ExecuteRollback_FlipsStates_WithoutResurrectingSupersededDsm()
    {
        var (dsm1, dsm2, plan) = await ApplyChangedDsmAsync();
        var rb = await _svc.GenerateRollbackPlanAsync(plan.PlanId, "ops");

        var done = await _svc.ExecuteRollbackAsync(rb.RollbackPlanId, "ops");

        done.State.Should().Be("ROLLED_BACK");
        done.CompletedAt.Should().NotBeNull();

        var planAfter = await _db.ProvisioningPlans.FirstAsync(p => p.PlanId == plan.PlanId);
        planAfter.State.Should().Be("ROLLED_BACK");

        var dsmAfter = await _dsm.RequireDsmAsync(dsm2.DsmId);
        dsmAfter.State.Should().Be("ROLLED_BACK");

        // The superseded base DSM is never resurrected (SUPERSEDED→ARCHIVED only).
        var baseAfter = await _dsm.RequireDsmAsync(dsm1.DsmId);
        baseAfter.State.Should().Be("GENERATED");

        var actions = await _db.AuditEvents
            .Where(e => e.OnboardingId == dsm2.OnboardingId)
            .Select(e => e.Action).ToListAsync();
        actions.Should().Contain(new[] { "RollbackExecuting", "RollbackExecuted" });
    }

    [Fact]
    public async Task ExecuteRollback_RequiresAppliedPlan()
    {
        var dsm1 = await GenerateBankDsmAsync();
        var (_, errors) = await _dsm.ValidateAsync(dsm1.DsmId, "tester");
        errors.Should().BeEmpty();
        foreach (var stage in BankChain)
            await _dsm.ApproveAsync(dsm1.DsmId, stage, "a", "APPROVED", null, null);
        var plan = await _dsm.PlanAsync(dsm1.DsmId, "tester"); // PLANNED, not APPLIED

        var rb = await _svc.GenerateRollbackPlanAsync(plan.PlanId, "ops");

        var act = () => _svc.ExecuteRollbackAsync(rb.RollbackPlanId, "ops");
        await act.Should().ThrowAsync<InvalidOperationException>().WithMessage("*APPLIED*");
    }
}
