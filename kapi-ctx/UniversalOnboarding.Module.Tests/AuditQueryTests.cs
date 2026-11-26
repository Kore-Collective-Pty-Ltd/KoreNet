using FluentAssertions;
using Microsoft.EntityFrameworkCore;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Engines;
using UniversalOnboarding.Module.Entities;
using UniversalOnboarding.Module.Services;
using Xunit;

namespace UniversalOnboarding.Module.Tests;

/// <summary>
/// §57 audit query store: chain verification (valid, tampered, deleted),
/// composable filters, correlation trace, coverage and merged trail.
/// Events are seeded through the real AuditFabric so stored hashes are
/// genuine; the fabric does not save — each seed is committed before the
/// next so the previous-hash lookup links the chain.
/// </summary>
public class AuditQueryTests : IDisposable
{
    private readonly OnboardingDbContext _db;
    private readonly AuditFabric _fabric;
    private readonly AuditQueryService _svc;

    public AuditQueryTests()
    {
        var options = new DbContextOptionsBuilder<OnboardingDbContext>()
            .UseInMemoryDatabase($"audit-query-test-{Guid.NewGuid()}")
            .Options;
        _db = new OnboardingDbContext(options);
        var hasher = new DsmHasher();
        _fabric = new AuditFabric(_db, hasher);
        _svc = new AuditQueryService(_db, hasher);
    }

    public void Dispose() => _db.Dispose();

    private async Task<AuditEventEntity> LogAsync(
        string action, string actor = "tester", string correlationId = "COR-1",
        string onboardingId = "OB-1", string tenantId = "TEN-1")
    {
        var evt = await _fabric.LogAsync(action, actor, correlationId,
            onboardingId: onboardingId, tenantId: tenantId);
        await _db.SaveChangesAsync();
        return evt;
    }

    private async Task SeedChainAsync(int count, string onboardingId = "OB-1",
        string correlationId = "COR-1", string actor = "tester")
    {
        for (var i = 0; i < count; i++)
            await LogAsync($"Action{i}", actor, correlationId, onboardingId);
    }

    // ---------------- chain verification ----------------

    [Fact]
    public async Task VerifyChain_Valid_ForUntouchedChain()
    {
        await SeedChainAsync(4);

        var result = await _svc.VerifyChainAsync("OB-1");

        result.Valid.Should().BeTrue();
        result.Checked.Should().Be(4);
        result.FirstBrokenId.Should().BeNull();
        result.FirstBrokenAt.Should().BeNull();
    }

    [Fact]
    public async Task VerifyChain_Valid_EmptyOnboarding()
    {
        var result = await _svc.VerifyChainAsync("OB-NONE");
        result.Valid.Should().BeTrue();
        result.Checked.Should().Be(0);
    }

    [Fact]
    public async Task VerifyChain_ReportsFirstBroken_WhenRowMutated()
    {
        await LogAsync("E1");
        var victim = await LogAsync("E2");
        await LogAsync("E3");
        await LogAsync("E4");

        // Tamper: mutate a persisted payload field in place and save.
        var row = await _db.AuditEvents.FindAsync(victim.Id);
        row!.Action = "ForgedAction";
        await _db.SaveChangesAsync();

        var result = await _svc.VerifyChainAsync("OB-1");

        result.Valid.Should().BeFalse();
        result.FirstBrokenId.Should().Be(victim.Id);
        result.FirstBrokenAt.Should().Be(victim.OccurredAt);
    }

    [Fact]
    public async Task VerifyChain_ReportsFirstBroken_WhenRowDeleted()
    {
        await LogAsync("E1");
        var victim = await LogAsync("E2");
        var next = await LogAsync("E3");

        // Deleting a middle link leaves E3 pointing at a hash no longer present.
        _db.AuditEvents.Remove(await _db.AuditEvents.FindAsync(victim.Id));
        await _db.SaveChangesAsync();

        var result = await _svc.VerifyChainAsync("OB-1");

        result.Valid.Should().BeFalse();
        result.FirstBrokenId.Should().Be(next.Id);
    }

    [Fact]
    public async Task VerifyChain_ReportsFirstBroken_WhenEventHashForged()
    {
        await LogAsync("E1");
        var victim = await LogAsync("E2");
        await LogAsync("E3");

        var row = await _db.AuditEvents.FindAsync(victim.Id);
        row!.EventHash = new string('0', 64); // forged hash, untouched linkage
        await _db.SaveChangesAsync();

        var result = await _svc.VerifyChainAsync("OB-1");

        result.Valid.Should().BeFalse();
        result.FirstBrokenId.Should().Be(victim.Id);
    }

    // ---------------- filtered query ----------------

    [Fact]
    public async Task Query_Filters_AreComposable()
    {
        await LogAsync("A1", actor: "alice", correlationId: "COR-A", onboardingId: "OB-1");
        await LogAsync("A2", actor: "bob", correlationId: "COR-B", onboardingId: "OB-1", tenantId: "TEN-2");
        await LogAsync("A1", actor: "alice", correlationId: "COR-A", onboardingId: "OB-2");

        (await _svc.QueryAsync(onboardingId: "OB-1"))
            .Should().HaveCount(2).And.BeInAscendingOrder(e => e.Id);
        (await _svc.QueryAsync(actor: "alice"))
            .Should().HaveCount(2).And.OnlyContain(e => e.Actor == "alice");
        (await _svc.QueryAsync(tenantId: "TEN-2"))
            .Should().ContainSingle(e => e.Action == "A2");
        (await _svc.QueryAsync(correlationId: "COR-B"))
            .Should().ContainSingle();
        (await _svc.QueryAsync(onboardingId: "OB-1", action: "A1"))
            .Should().ContainSingle();
        (await _svc.QueryAsync(action: "A1", tenantId: "TEN-2"))
            .Should().BeEmpty();
        (await _svc.QueryAsync(from: DateTime.UtcNow.AddMinutes(1)))
            .Should().BeEmpty();
        (await _svc.QueryAsync(to: DateTime.UtcNow.AddMinutes(-1)))
            .Should().BeEmpty();
    }

    [Fact]
    public async Task Query_Take_IsBounded()
    {
        await SeedChainAsync(3);

        (await _svc.QueryAsync(take: 1)).Should().HaveCount(1);
        (await _svc.QueryAsync(take: 5000)).Should().HaveCount(3); // clamped, not paged past end
        (await _svc.QueryAsync(take: 0)).Should().HaveCount(3);    // non-positive → default page
    }

    // ---------------- correlation trace ----------------

    [Fact]
    public async Task ForCorrelation_ReturnsFullTrace()
    {
        await LogAsync("S1", correlationId: "COR-X", onboardingId: "OB-1");
        await LogAsync("S2", correlationId: "COR-X", onboardingId: "OB-2");
        await LogAsync("Other", correlationId: "COR-Y", onboardingId: "OB-1");

        var trace = await _svc.ForCorrelationAsync("COR-X");

        trace.Should().HaveCount(2);
        trace.Select(e => e.Action).Should().ContainInOrder("S1", "S2");
        trace.Should().OnlyContain(e => e.CorrelationId == "COR-X");
    }

    // ---------------- coverage ----------------

    [Fact]
    public async Task Coverage_CountsAndFlagsUnauditedTransitions()
    {
        await LogAsync("OnboardingStarted", correlationId: "COR-1");
        await LogAsync("OnboardingStarted", correlationId: "COR-2");
        await LogAsync("Submitted", correlationId: "COR-2");

        // One audited transition (COR-1 has audit events) and one rogue
        // transition whose correlation id never reached the fabric.
        _db.StateEvents.Add(new OnboardingStateEventEntity
        {
            OnboardingId = "OB-1", FromState = "DRAFT", ToState = "SUBMITTED",
            Actor = "ok", CorrelationId = "COR-1"
        });
        _db.StateEvents.Add(new OnboardingStateEventEntity
        {
            OnboardingId = "OB-9", FromState = "APPROVED", ToState = "ACTIVE",
            Actor = "rogue", CorrelationId = "COR-MISSING"
        });
        await _db.SaveChangesAsync();

        var cov = await _svc.CoverageAsync();

        cov.Total.Should().Be(3);
        cov.ByAction.Should().Contain(a => a.Action == "OnboardingStarted" && a.Count == 2);
        cov.ByAction.Should().Contain(a => a.Action == "Submitted" && a.Count == 1);
        cov.UnauditedPrivilegedActions.Should()
            .ContainSingle(u => u.CorrelationId == "COR-MISSING" && u.Actor == "rogue");
        cov.UnauditedPrivilegedActions.Should()
            .NotContain(u => u.CorrelationId == "COR-1");
    }

    // ---------------- merged trail ----------------

    [Fact]
    public async Task Trail_MergesAllSourcesInTimeOrder()
    {
        var manifest = new DesiredStateManifestEntity
        {
            OnboardingId = "OB-T", ManifestId = "DSM-T1", CorrelationId = "COR-T",
            RequestedBy = "tester", State = "GENERATED"
        };
        _db.DesiredStateManifests.Add(manifest);
        _db.DsmApprovals.Add(new DsmApprovalEntity
        {
            DsmId = manifest.DsmId, Stage = "risk", Approver = "a2",
            Decision = "APPROVED", DecidedAt = DateTime.UtcNow.AddMinutes(2)
        });
        _db.StateEvents.Add(new OnboardingStateEventEntity
        {
            OnboardingId = "OB-T", FromState = "DRAFT", ToState = "SUBMITTED",
            Actor = "tester", CorrelationId = "COR-T",
            TransitionedAt = DateTime.UtcNow.AddMinutes(1)
        });
        _db.Approvals.Add(new OnboardingApprovalEntity
        {
            OnboardingId = "OB-T", Subject = "application", Stage = "compliance",
            Approver = "a1", Decision = "APPROVED",
            DecidedAt = DateTime.UtcNow.AddMinutes(3)
        });
        await _db.SaveChangesAsync();
        await LogAsync("OnboardingStarted", correlationId: "COR-T", onboardingId: "OB-T");

        var trail = await _svc.TrailAsync("OB-T");

        trail.Select(t => t.Kind).Should().Contain(
            new[] { "state", "audit", "approval", "dsm", "dsmApproval" });
        trail.Should().BeInAscendingOrder(t => t.At);
    }
}
