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
/// §51 lifecycle event outbox: canonical-name validation, pending persistence,
/// FIFO claim/drain seam, composable queries, and the transactional
/// AuditFabric → outbox emission path.
/// </summary>
public class LifecycleEventTests : IDisposable
{
    private readonly OnboardingDbContext _db;
    private readonly AuditFabric _fabric;
    private readonly LifecycleEventService _svc;

    public LifecycleEventTests()
    {
        var options = new DbContextOptionsBuilder<OnboardingDbContext>()
            .UseInMemoryDatabase($"lifecycle-events-test-{Guid.NewGuid()}")
            .Options;
        _db = new OnboardingDbContext(options);
        _fabric = new AuditFabric(_db, new DsmHasher());
        _svc = new LifecycleEventService(_db, _fabric);
    }

    public void Dispose() => _db.Dispose();

    private Task<LifecycleEventEntity> PublishAsync(
        string eventType = "DSMGenerated", string onboardingId = "OB-1",
        string tenantId = "TEN-1", string correlationId = "COR-1")
        => _svc.PublishAsync(eventType, onboardingId, tenantId, correlationId,
            new JsonObject { ["detail"] = "test" });

    // ---------------- publish ----------------

    [Fact]
    public async Task Publish_CanonicalType_PersistsPendingRow()
    {
        var evt = await PublishAsync("TenantActivated");

        evt.PublishStatus.Should().Be("pending");
        evt.EventType.Should().Be("TenantActivated");
        evt.PayloadJson.Should().Contain("detail");
        evt.Id.Should().BeGreaterThan(0);

        var stored = await _db.LifecycleEvents.SingleAsync();
        stored.PublishStatus.Should().Be("pending");
        stored.PublishedAt.Should().BeNull();
        stored.Attempts.Should().Be(0);
    }

    [Fact]
    public async Task Publish_UnknownType_FailsClosed()
    {
        var act = () => PublishAsync("NotACanonicalEvent");
        await act.Should().ThrowAsync<ArgumentException>().WithMessage("*unknown*");

        var emptyAct = () => PublishAsync("");
        await emptyAct.Should().ThrowAsync<ArgumentException>();

        (await _db.LifecycleEvents.CountAsync()).Should().Be(0);
    }

    [Fact]
    public async Task Publish_MissingCorrelationId_FailsClosed()
    {
        var act = () => PublishAsync(correlationId: "");
        await act.Should().ThrowAsync<ArgumentException>();
    }

    // ---------------- claim / drain ----------------

    [Fact]
    public async Task Claim_MarksOldestPendingPublished_AndCountsAttempts()
    {
        var first = await PublishAsync("OnboardingStarted");
        var second = await PublishAsync("DSMGenerated");
        var third = await PublishAsync("TenantActivated");

        var claimed = await _svc.ClaimBatchAsync(2, "publisher");

        claimed.Should().HaveCount(2);
        claimed.Select(e => e.Id).Should().ContainInOrder(first.Id, second.Id);
        claimed.Should().OnlyContain(e =>
            e.PublishStatus == "published" && e.PublishedAt.HasValue && e.Attempts == 1);

        // Third row is untouched and still claimable.
        var remaining = await _db.LifecycleEvents.FindAsync(third.Id);
        remaining!.PublishStatus.Should().Be("pending");
        remaining.Attempts.Should().Be(0);

        var drained = await _svc.ClaimBatchAsync(10, "publisher");
        drained.Should().ContainSingle(e => e.Id == third.Id && e.Attempts == 1);
        (await _svc.PendingCountAsync()).Should().Be(0);
    }

    [Fact]
    public async Task Claim_EmptyOutbox_ReturnsEmpty()
    {
        var claimed = await _svc.ClaimBatchAsync(50, "publisher");
        claimed.Should().BeEmpty();
    }

    // ---------------- query ----------------

    [Fact]
    public async Task Query_Filters_AreComposable()
    {
        await PublishAsync("OnboardingStarted", onboardingId: "OB-1");
        await PublishAsync("DSMGenerated", onboardingId: "OB-1");
        await PublishAsync("OnboardingStarted", onboardingId: "OB-2");
        await _svc.ClaimBatchAsync(1, "publisher"); // oldest OB-1 OnboardingStarted → published

        (await _svc.QueryAsync(onboardingId: "OB-1")).Should().HaveCount(2);
        (await _svc.QueryAsync(eventType: "OnboardingStarted")).Should().HaveCount(2);
        (await _svc.QueryAsync(status: "pending")).Should().HaveCount(2);
        (await _svc.QueryAsync(status: "PUBLISHED")).Should().ContainSingle();
        (await _svc.QueryAsync(onboardingId: "OB-1", eventType: "OnboardingStarted", status: "published"))
            .Should().ContainSingle();
        (await _svc.QueryAsync(onboardingId: "OB-1", status: "published")).Should().ContainSingle();
        (await _svc.QueryAsync(onboardingId: "OB-2", status: "published")).Should().BeEmpty();
        (await _svc.QueryAsync(take: 1)).Should().HaveCount(1);
    }

    [Fact]
    public async Task Get_ReturnsRow_AndNullForMissing()
    {
        var evt = await PublishAsync();
        (await _svc.GetAsync(evt.Id))!.EventType.Should().Be("DSMGenerated");
        (await _svc.GetAsync(999999)).Should().BeNull();
    }

    [Fact]
    public async Task PendingCount_And_Types_ReflectOutbox()
    {
        (await _svc.PendingCountAsync()).Should().Be(0);
        await PublishAsync();
        await PublishAsync(correlationId: "COR-2");
        (await _svc.PendingCountAsync()).Should().Be(2);

        var types = await _svc.TypesAsync();
        types.Should().Contain("DSMGenerated").And.Contain("TenantActivated");
        types.Should().BeEquivalentTo(LifecycleEvents.All);
        types.Should().BeInAscendingOrder();
    }

    // ---------------- audit-emitted rows ----------------

    [Fact]
    public async Task AuditFabric_CanonicalAction_EmitsPendingOutboxRow()
    {
        // The transactional path: a canonical action logged through the audit
        // fabric must also land in the outbox, pending.
        await _fabric.LogAsync("DSMGenerated", "tester", "COR-A1",
            onboardingId: "OB-9", tenantId: "TEN-9",
            detailJson: "{\"manifest\":\"v1\"}");
        await _db.SaveChangesAsync();

        var row = await _db.LifecycleEvents.SingleAsync();
        row.EventType.Should().Be("DSMGenerated");
        row.OnboardingId.Should().Be("OB-9");
        row.CorrelationId.Should().Be("COR-A1");
        row.PublishStatus.Should().Be("pending");
        row.PayloadJson.Should().Contain("manifest");
        (await _svc.PendingCountAsync()).Should().Be(1);
    }

    [Fact]
    public async Task AuditFabric_NonCanonicalAction_DoesNotEmitOutboxRow()
    {
        await _fabric.LogAsync("SomeInternalAction", "tester", "COR-A2",
            onboardingId: "OB-9");
        await _db.SaveChangesAsync();

        (await _db.LifecycleEvents.CountAsync()).Should().Be(0);
    }
}
