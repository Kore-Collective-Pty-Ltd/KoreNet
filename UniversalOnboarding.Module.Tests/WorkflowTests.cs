using System.Text.Json.Nodes;
using FluentAssertions;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Engines;
using UniversalOnboarding.Module.Entities;
using UniversalOnboarding.Module.Seeding;
using UniversalOnboarding.Module.Services;
using UniversalOnboarding.Module.Services.Workflow;
using Xunit;

namespace UniversalOnboarding.Module.Tests;

/// <summary>
/// Workflow host seam: in-process durable runs (checkpoint-before-step,
/// guarded signals, replay) plus provider dispatch and fail-closed Azure
/// adapter.
/// </summary>
public class WorkflowTests : IDisposable
{
    private readonly OnboardingDbContext _db;
    private readonly OnboardingService _onboarding;
    private readonly WorkflowService _svc;

    public WorkflowTests()
    {
        var options = new DbContextOptionsBuilder<OnboardingDbContext>()
            .UseInMemoryDatabase($"workflow-test-{Guid.NewGuid()}")
            .Options;
        _db = new OnboardingDbContext(options);
        _db.Capabilities.AddRange(CatalogueSeed.Capabilities());
        _db.ModuleCatalog.AddRange(CatalogueSeed.Modules());
        _db.Templates.AddRange(CatalogueSeed.Templates());
        _db.JurisdictionPacks.AddRange(CatalogueSeed.Jurisdictions());
        _db.Policies.AddRange(CatalogueSeed.Policies());
        _db.SaveChanges();

        var audit = new AuditFabric(_db, new DsmHasher());
        var registry = new RegistryQueryService(_db);
        _onboarding = new OnboardingService(_db, new OnboardingStateMachine(),
            new TemplateResolver(), new CapabilityResolver(), new PolicyEngine(),
            audit, registry);
        _svc = new WorkflowService(_db, _onboarding, audit,
            new ConfigurationBuilder().AddInMemoryCollection(
                new Dictionary<string, string?>()).Build());
    }

    public void Dispose() => _db.Dispose();

    private async Task<OnboardingApplicationEntity> InitiateAsync()
        => await _onboarding.InitiateAsync(new OnboardingService.InitiateRequest(
            Kind: "ENTITY", Subtype: "standard", EntityName: "WF Corp",
            Jurisdiction: "ZA", EntryChannel: "admin", TemplateKey: null,
            Payload: new JsonObject(), ParentOnboardingId: null,
            IdempotencyKey: null, Actor: "tester"));

    // ---------------- runs + signals ----------------

    [Fact]
    public async Task Start_CreatesRun_AtCurrentStep()
    {
        var app = await InitiateAsync();

        var run = await _svc.StartAsync(app.OnboardingId, "tester");

        run.Host.Should().Be("inprocess");
        run.State.Should().Be("RUNNING");
        run.CurrentStep.Should().Be(app.State);
        run.CorrelationId.Should().StartWith("WF-");
    }

    [Fact]
    public async Task Signal_DrivesFsmTransition_AndCheckpoints()
    {
        var app = await InitiateAsync();
        var run = await _svc.StartAsync(app.OnboardingId, "tester");

        run = await _svc.SignalAsync(run.RunId, "transition:DRAFT", "tester");

        run.CurrentStep.Should().Be("DRAFT");
        run.State.Should().Be("WAITING_SIGNAL");
        (await _onboarding.RequireAsync(app.OnboardingId)).State.Should().Be("DRAFT");

        var checkpoints = await _svc.CheckpointsAsync(run.RunId);
        checkpoints.Should().HaveCount(1);
        checkpoints[0].Signal.Should().Be("transition:DRAFT");
        checkpoints[0].Outcome.Should().Be("OK");
        checkpoints[0].ResultState.Should().Be("DRAFT");
    }

    [Fact]
    public async Task Signal_IllegalTransition_FaultsRun_AndCheckpoints()
    {
        var app = await InitiateAsync();
        var run = await _svc.StartAsync(app.OnboardingId, "tester");

        // STARTED → ACTIVE is not a legal transition.
        var act = () => _svc.SignalAsync(run.RunId, "transition:ACTIVE", "tester");
        await act.Should().ThrowAsync<InvalidOperationException>();

        var stored = await _svc.StatusAsync(run.RunId);
        stored.State.Should().Be("FAULTED");
        stored.FaultReason.Should().Contain("Illegal onboarding transition");

        var checkpoints = await _svc.CheckpointsAsync(run.RunId);
        checkpoints.Should().HaveCount(1);
        checkpoints[0].Outcome.Should().Be("FAILED");
    }

    [Fact]
    public async Task Signal_UnknownForm_FailsClosed()
    {
        var app = await InitiateAsync();
        var run = await _svc.StartAsync(app.OnboardingId, "tester");

        var act = () => _svc.SignalAsync(run.RunId, "explode", "tester");
        await act.Should().ThrowAsync<ArgumentException>();
    }

    [Fact]
    public async Task Signal_TerminalRun_Rejected()
    {
        var app = await InitiateAsync();
        var run = await _svc.StartAsync(app.OnboardingId, "tester");
        await _svc.SignalAsync(run.RunId, "transition:DRAFT", "tester");

        var act = () => _svc.SignalAsync(run.RunId, "transition:ACTIVE", "tester");
        await act.Should().ThrowAsync<InvalidOperationException>(); // faults run

        var again = () => _svc.SignalAsync(run.RunId, "transition:DRAFT", "tester");
        await again.Should().ThrowAsync<InvalidOperationException>()
            .WithMessage("*FAULTED*");
    }

    [Fact]
    public async Task Replay_RebuildsFromCheckpoints()
    {
        var app = await InitiateAsync();
        var run = await _svc.StartAsync(app.OnboardingId, "tester");
        await _svc.SignalAsync(run.RunId, "transition:DRAFT", "tester");

        // Corrupt the in-memory state, then replay from the checkpoint log.
        var tracked = await _db.Set<WorkflowRunEntity>()
            .FirstAsync(r => r.RunId == run.RunId);
        tracked.CurrentStep = "CORRUPTED";
        tracked.State = "RUNNING";
        await _db.SaveChangesAsync();

        var rebuilt = await _svc.ReplayAsync(run.RunId);
        rebuilt.CurrentStep.Should().Be("DRAFT");
    }

    // ---------------- provider dispatch ----------------

    [Fact]
    public void Resolve_UnknownProvider_FailsClosed()
    {
        var cfg = new ConfigurationBuilder().AddInMemoryCollection(
            new Dictionary<string, string?> { ["WorkflowHost:Provider"] = "temporal" }).Build();
        var svc = new WorkflowService(_db, _onboarding,
            new AuditFabric(_db, new DsmHasher()), cfg);

        var act = () => svc.Resolve();
        act.Should().Throw<InvalidOperationException>().WithMessage("*Unknown*");
    }

    [Fact]
    public void DurableHost_Unconfigured_FailsClosed()
    {
        var cfg = new ConfigurationBuilder().AddInMemoryCollection(
            new Dictionary<string, string?> { ["WorkflowHost:Provider"] = "durable-functions" }).Build();
        var svc = new WorkflowService(_db, _onboarding,
            new AuditFabric(_db, new DsmHasher()), cfg);

        var act = () => svc.Resolve();
        act.Should().Throw<InvalidOperationException>()
            .WithMessage("*AzureFunctionsBaseUrl*");
    }
}
