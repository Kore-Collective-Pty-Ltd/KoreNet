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
/// §42–§43 execution plans: deterministic step generation per mode, ordered
/// advance, approval gate, evidence gate and rollback arming.
/// </summary>
public class ExecutionPlanTests : IDisposable
{
    private readonly OnboardingDbContext _db;
    private readonly ExecutionPlanService _svc;

    private const string Manifest = """
        {"modules":[{"moduleKey":"crm"},{"moduleKey":"payments"}],
         "databases":{"engine":"MSSQL","topology":"dedicated"},
         "eventing":{}}
        """;

    public ExecutionPlanTests()
    {
        var options = new DbContextOptionsBuilder<OnboardingDbContext>()
            .UseInMemoryDatabase($"exec-plan-test-{Guid.NewGuid()}")
            .Options;
        _db = new OnboardingDbContext(options);
        _db.Capabilities.AddRange(CatalogueSeed.Capabilities());
        _db.ModuleCatalog.AddRange(CatalogueSeed.Modules());
        _db.Templates.AddRange(CatalogueSeed.Templates());
        _db.JurisdictionPacks.AddRange(CatalogueSeed.Jurisdictions());
        _db.Policies.AddRange(CatalogueSeed.Policies());
        _db.SaveChanges();

        var audit = new AuditFabric(_db, new DsmHasher());
        var hasher = new DsmHasher();
        var registry = new RegistryQueryService(_db);
        var onboarding = new OnboardingService(_db, new OnboardingStateMachine(),
            new TemplateResolver(), new CapabilityResolver(), new PolicyEngine(),
            audit, registry);
        var engine = new DsmEngine(hasher);
        var dsm = new DsmService(_db, onboarding, registry, new TemplateResolver(),
            new CapabilityResolver(), engine, hasher, new DsmStateMachine(),
            new DsmDiffEngine(), new PolicyEngine(), new ProvisioningPlanner(),
            new PreflightEngine(), audit);
        _svc = new ExecutionPlanService(_db, dsm, engine, audit);
    }

    public void Dispose() => _db.Dispose();

    private async Task<Guid> SeedDsmAsync()
    {
        var dsm = new DesiredStateManifestEntity
        {
            OnboardingId = "OB-1", TenantId = "TEN-1", State = "APPLIED",
            ManifestJson = Manifest, CorrelationId = "COR-1", Hash = "h1"
        };
        _db.Set<DesiredStateManifestEntity>().Add(dsm);
        await _db.SaveChangesAsync();
        return dsm.DsmId;
    }

    // ---------------- generation ----------------

    [Fact]
    public async Task Generate_BlueGreen_DeterministicOrderedSteps()
    {
        var dsmId = await SeedDsmAsync();

        var plan = await _svc.GenerateAsync(dsmId, "blue-green", "tester");
        var steps = await _svc.StepsAsync(plan.PlanId);

        plan.Mode.Should().Be("blue-green");
        plan.State.Should().Be("DRAFT");
        steps.Select(s => s.Seq).Should().BeInAscendingOrder();
        steps.Select(s => s.Target).Should().ContainInOrder(
            "mssql:dedicated", "module:crm", "module:payments", "eventing:topics");
        steps[^4].Kind.Should().Be("rollback-point");
        steps[^3].Kind.Should().Be("switch");
        steps[^2].Kind.Should().Be("verify");
        steps[^1].Kind.Should().Be("rollback");

        // Deterministic: a second generate produces identical step order.
        var plan2 = await _svc.GenerateAsync(dsmId, "blue-green", "tester");
        (await _svc.StepsAsync(plan2.PlanId)).Select(s => (s.Kind, s.Target))
            .Should().Equal(steps.Select(s => (s.Kind, s.Target)));
    }

    [Fact]
    public async Task Generate_Dr_IncludesCutoverSwitch_RehearsalOmits()
    {
        var dsmId = await SeedDsmAsync();

        var dr = await _svc.GenerateAsync(dsmId, "disaster-recovery", "tester");
        var drSteps = await _svc.StepsAsync(dr.PlanId);
        drSteps.Select(s => s.Target).Should().Contain("identity:workload-identity");
        drSteps.Should().Contain(s => s.Kind == "switch");

        var re = await _svc.GenerateAsync(dsmId, "rehearsal", "tester");
        var reSteps = await _svc.StepsAsync(re.PlanId);
        reSteps.Should().NotContain(s => s.Kind == "switch");
        reSteps.Should().Contain(s => s.Kind == "verify");
    }

    [Fact]
    public async Task Generate_UnknownMode_FailsClosed()
    {
        var act = () => _svc.GenerateAsync(Guid.NewGuid(), "canary", "tester");
        await act.Should().ThrowAsync<ArgumentException>();
    }

    // ---------------- advance ----------------

    [Fact]
    public async Task Advance_RequiresApproval()
    {
        var plan = await _svc.GenerateAsync(await SeedDsmAsync(), "blue-green", "tester");

        var act = () => _svc.AdvanceAsync(plan.PlanId, 1, "completed", null, "tester");
        await act.Should().ThrowAsync<InvalidOperationException>().WithMessage("*approve*");
    }

    [Fact]
    public async Task Advance_EnforcesOrder_AndEvidence()
    {
        var plan = await _svc.GenerateAsync(await SeedDsmAsync(), "blue-green", "tester");
        await _svc.ApproveAsync(plan.PlanId, "approver");

        // Out-of-order fails.
        var act = () => _svc.AdvanceAsync(plan.PlanId, 2, "completed", null, "tester");
        await act.Should().ThrowAsync<InvalidOperationException>().WithMessage("*out of order*");

        // Run steps until the evidence-gated rollback-point.
        var steps = await _svc.StepsAsync(plan.PlanId);
        var gateStep = steps.First(s => s.EvidenceRequired);
        for (var i = 1; i < gateStep.Seq; i++)
            await _svc.AdvanceAsync(plan.PlanId, i, "completed", null, "tester");

        var noEvidence = () => _svc.AdvanceAsync(plan.PlanId, gateStep.Seq, "completed", null, "tester");
        await noEvidence.Should().ThrowAsync<InvalidOperationException>().WithMessage("*evidence*");

        await _svc.AdvanceAsync(plan.PlanId, gateStep.Seq, "completed", "snap://pre-cutover", "tester");
        (await _svc.RequireAsync(plan.PlanId)).State.Should().Be("RUNNING");
    }

    [Fact]
    public async Task Advance_Failure_ArmsRollbackPath()
    {
        var plan = await _svc.GenerateAsync(await SeedDsmAsync(), "blue-green", "tester");
        await _svc.ApproveAsync(plan.PlanId, "approver");
        await _svc.AdvanceAsync(plan.PlanId, 1, "completed", null, "tester");

        var failed = await _svc.AdvanceAsync(plan.PlanId, 2, "failed", "image-pull error", "tester");
        failed.State.Should().Be("FAILED");
        (await _svc.RequireAsync(plan.PlanId)).State.Should().Be("ROLLING_BACK");

        var steps = await _svc.StepsAsync(plan.PlanId);
        var rollbackStep = steps.First(s => s.Kind == "rollback");
        rollbackStep.State.Should().Be("PENDING");
        steps.Where(s => s.Seq > 2 && s.Kind is not ("rollback" or "rollback-point"))
            .Should().OnlyContain(s => s.State == "SKIPPED");

        // The rollback path still advances in order: snapshot then roll back.
        var point = steps.First(s => s.Kind == "rollback-point");
        await _svc.AdvanceAsync(plan.PlanId, point.Seq, "completed", "snap://rb", "tester");
        await _svc.AdvanceAsync(plan.PlanId, rollbackStep.Seq, "completed", "rb://done", "tester");
        (await _svc.RequireAsync(plan.PlanId)).State.Should().Be("ROLLED_BACK");
    }

    [Fact]
    public async Task Advance_AllComplete_ReachesCompleted()
    {
        var plan = await _svc.GenerateAsync(await SeedDsmAsync(), "rehearsal", "tester");
        await _svc.ApproveAsync(plan.PlanId, "approver");

        foreach (var s in await _svc.StepsAsync(plan.PlanId))
            await _svc.AdvanceAsync(plan.PlanId, s.Seq, "completed",
                s.EvidenceRequired ? "ev://ok" : null, "tester");

        (await _svc.RequireAsync(plan.PlanId)).State.Should().Be("COMPLETED");
    }
}
