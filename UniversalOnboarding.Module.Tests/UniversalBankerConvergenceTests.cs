using Microsoft.EntityFrameworkCore;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Engines;
using UniversalOnboarding.Module.Entities;
using UniversalOnboarding.Module.Services;
using Xunit;

namespace UniversalOnboarding.Module.Tests;

public sealed class UniversalBankerConvergenceTests
{
    private static readonly DateTime Now = new(2026, 10, 11, 12, 0, 0, DateTimeKind.Utc);
    private static OnboardingDbContext Database() => new(new DbContextOptionsBuilder<OnboardingDbContext>()
        .UseInMemoryDatabase($"banker-convergence-{Guid.NewGuid()}").Options);

    private static async Task<(long EventId, string Hash)> Snapshot(OnboardingDbContext db)
    {
        var snapshot = await new UniversalBankerMonitoringService(db, new AuditFabric(db, new DsmHasher()))
            .RecordAsync("tenant", "monitor", "correlation", Now, ["omegaprime", "apex-elite", "omegafinal", "koreaudit"]);
        return ((await db.LifecycleEvents.SingleAsync()).Id, snapshot.EvidenceHash);
    }

    [Fact]
    public async Task JournalAndPublishedFlagDoNotProveFanout()
    {
        using var db = Database();
        var snapshot = await Snapshot(db);
        (await db.LifecycleEvents.SingleAsync()).PublishStatus = "published";
        db.Add(new EventDeliveryEntity { EventId = snapshot.EventId, Transport = "journal", Outcome = "JOURNALED",
            Destination = "audit.event_deliveries", MessageId = "journal-reference" });
        await db.SaveChangesAsync();
        var report = await new UniversalBankerConvergenceService(db).InspectAsync("tenant", snapshot.EventId, [], Now);
        Assert.Equal("MATCHED", report.AuditIntegrity);
        Assert.Equal("JOURNALED", report.BrokerDelivery);
        Assert.All(report.Targets, target => Assert.Equal("UNVERIFIED", target.State));
        Assert.Contains("BROKER_DELIVERY_NOT_PROVEN", report.Blockers);
    }

    [Fact]
    public async Task BrokerSendRequiresIndependentlyBoundTargetReceipts()
    {
        using var db = Database();
        var snapshot = await Snapshot(db);
        db.Add(new EventDeliveryEntity { EventId = snapshot.EventId, Transport = "servicebus", Outcome = "SENT",
            Destination = "onboarding.lifecycle.v1", MessageId = "broker-reference" });
        await db.SaveChangesAsync();
        var service = new UniversalBankerConvergenceService(db);
        var report = await service.InspectAsync("tenant", snapshot.EventId, [], Now);
        Assert.Equal("SENT", report.BrokerDelivery);
        Assert.All(report.Targets, target => Assert.Equal("UNVERIFIED", target.State));
        var receipts = report.Targets.Select(target => new BankerTargetReceipt("tenant", snapshot.EventId, target.Target,
            snapshot.Hash, Now, Now.AddMinutes(5), $"evidence:{target.Target}", true)).ToArray();
        var acknowledged = await service.InspectAsync("tenant", snapshot.EventId, receipts, Now);
        Assert.All(acknowledged.Targets, target => Assert.Equal("ACKNOWLEDGED", target.State));
        Assert.Empty(acknowledged.Blockers);
        var replayed = await service.InspectAsync("tenant", snapshot.EventId,
            receipts.Select(receipt => receipt with { TenantId = "other" }).ToArray(), Now);
        Assert.All(replayed.Targets, target => Assert.Equal("UNVERIFIED", target.State));
    }

    [Fact]
    public async Task PayloadTamperingFailsEvenWhenDeliveryAndReceiptsExist()
    {
        using var db = Database();
        var snapshot = await Snapshot(db);
        var evt = await db.LifecycleEvents.SingleAsync();
        evt.PayloadJson = evt.PayloadJson.Replace("\"actor\":\"monitor\"", "\"actor\":\"changed\"", StringComparison.Ordinal);
        await db.SaveChangesAsync();
        var report = await new UniversalBankerConvergenceService(db).InspectAsync("tenant", snapshot.EventId, [], Now);
        Assert.Equal("FAILED", report.AuditIntegrity);
        Assert.Contains("AUDIT_PAYLOAD_INTEGRITY_FAILED", report.Blockers);
    }

    [Fact]
    public async Task AnotherTenantCannotInspectSnapshot()
    {
        using var db = Database();
        var snapshot = await Snapshot(db);
        await Assert.ThrowsAsync<KeyNotFoundException>(() =>
            new UniversalBankerConvergenceService(db).InspectAsync("other", snapshot.EventId, [], Now));
    }

    [Fact]
    public async Task SqlDatetimeKindLossDoesNotInvalidateUnchangedAuditEvidence()
    {
        using var db = Database();
        var snapshot = await Snapshot(db);
        var audit = await db.AuditEvents.SingleAsync();
        audit.OccurredAt = DateTime.SpecifyKind(audit.OccurredAt, DateTimeKind.Unspecified);
        await db.SaveChangesAsync();
        var report = await new UniversalBankerConvergenceService(db).InspectAsync("tenant", snapshot.EventId, [], Now);
        Assert.Equal("MATCHED", report.AuditIntegrity);
    }

    [LocalDbFact]
    public async Task SqlServerRoundTripPreservesSnapshotAndAuditIntegrity()
    {
        var databaseName = $"KoreNetBankerMonitoringTest_{Guid.NewGuid():N}";
        using var db = new OnboardingDbContext(new DbContextOptionsBuilder<OnboardingDbContext>()
            .UseSqlServer($"Server=(localdb)\\MSSQLLocalDB;Database={databaseName};Integrated Security=true;TrustServerCertificate=true").Options);
        try
        {
            await db.Database.EnsureCreatedAsync();
            var snapshot = await Snapshot(db);
            db.ChangeTracker.Clear();
            var report = await new UniversalBankerConvergenceService(db).InspectAsync("tenant", snapshot.EventId, [], Now);
            Assert.Equal("MATCHED", report.AuditIntegrity);
            Assert.Equal("UNOBSERVED", report.BrokerDelivery);
            Assert.All(report.Targets, target => Assert.Equal("UNVERIFIED", target.State));
            Assert.Equal(snapshot.Hash, (await db.AuditEvents.SingleAsync()).DsmHash);
        }
        finally
        {
            await db.Database.EnsureDeletedAsync();
        }
    }
}