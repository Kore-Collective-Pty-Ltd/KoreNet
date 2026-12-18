using System.Text.Json;
using Microsoft.EntityFrameworkCore;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Engines;
using UniversalOnboarding.Module.Entities;
using UniversalOnboarding.Module.Services;
using Xunit;

namespace UniversalOnboarding.Module.Tests;

public sealed class UniversalBankerMonitoringTests
{
    private static readonly DateTime Now = new(2026, 10, 11, 12, 0, 0, DateTimeKind.Utc);
    private static readonly string[] Targets = ["omegaprime", "apex-elite", "omegafinal", "koreaudit"];

    private static OnboardingDbContext Database() => new(new DbContextOptionsBuilder<OnboardingDbContext>()
        .UseInMemoryDatabase($"banker-monitor-{Guid.NewGuid()}").Options);

    [Fact]
    public async Task MonitorFindsExpiredAuthorityAndDoesNotRevokeOrGrantAccess()
    {
        using var db = Database();
        var licence = new UniversalBankerLicence { TenantId = "tenant", KoreId = "operator", Status = "Active",
            ValidFrom = Now.AddYears(-1), ExpiresAt = Now, RevalidationEvidenceRef = "evidence:licence" };
        var mission = new UniversalBankerMission { TenantId = "tenant", State = "Closed",
            StartsAt = Now.AddHours(-2), ExpiresAt = Now.AddHours(1), ApprovalEvidenceRef = "evidence:mission" };
        var mandate = new UniversalBankerMandate { TenantId = "tenant", KoreId = "operator", InstitutionRef = "bank",
            Status = "Active", StartsAt = Now.AddHours(-1), ExpiresAt = Now, MissionId = mission.Id,
            ApprovalEvidenceRef = "evidence:mandate" };
        db.AddRange(licence, mission, mandate);
        await db.SaveChangesAsync();
        var snapshot = await new UniversalBankerMonitoringService(db, new AuditFabric(db, new DsmHasher()))
            .RecordAsync("tenant", "monitor", "correlation", Now, Targets);
        Assert.Contains(snapshot.Findings, finding => finding.Code == "LICENCE_NOT_CURRENT");
        Assert.Contains(snapshot.Findings, finding => finding.Code == "ACTIVE_MANDATE_NOT_CURRENT");
        Assert.Contains(snapshot.Findings, finding => finding.Code == "ACTIVE_MANDATE_WITHOUT_ACTIVE_MISSION");
        Assert.Equal("Active", licence.Status);
        Assert.Equal("Active", mandate.Status);
        Assert.Equal("Closed", mission.State);
        Assert.Equal("PENDING", snapshot.DeliveryState);
    }

    [Fact]
    public async Task SnapshotIsTenantScopedAndBindsEntirePayloadIntoAuditHash()
    {
        using var db = Database();
        db.Add(new UniversalBankerLicence { TenantId = "other", Status = "Active", ExpiresAt = Now });
        await db.SaveChangesAsync();
        var snapshot = await new UniversalBankerMonitoringService(db, new AuditFabric(db, new DsmHasher()))
            .RecordAsync("tenant", "monitor", "correlation", Now, Targets);
        Assert.Empty(snapshot.Findings);
        var audit = await db.AuditEvents.SingleAsync();
        var outbox = await db.LifecycleEvents.SingleAsync();
        Assert.Equal(snapshot.EvidenceHash, new DsmHasher().HashJson(outbox.PayloadJson));
        Assert.Equal(snapshot.EvidenceHash, audit.DsmHash);
        Assert.Equal(outbox.PayloadJson, audit.DetailJson);
        Assert.Equal("pending", outbox.PublishStatus);
        using var payload = JsonDocument.Parse(outbox.PayloadJson);
        Assert.Equal("correlation", payload.RootElement.GetProperty("correlationId").GetString());
        Assert.Equal("global-audit", payload.RootElement.GetProperty("trunk").GetString());
        Assert.False(payload.RootElement.GetProperty("authorityGranted").GetBoolean());
    }

    [Theory]
    [InlineData("egaprime")]
    [InlineData("unknown")]
    public async Task UndeclaredTargetsFailBeforeWriting(string target)
    {
        using var db = Database();
        var service = new UniversalBankerMonitoringService(db, new AuditFabric(db, new DsmHasher()));
        await Assert.ThrowsAsync<ArgumentException>(() => service.RecordAsync("tenant", "monitor", "correlation", Now, [target]));
        Assert.Empty(await db.LifecycleEvents.ToListAsync());
    }

    [Fact]
    public async Task MaximumTenantLengthFitsExistingAuditChainColumn()
    {
        using var db = Database();
        var service = new UniversalBankerMonitoringService(db, new AuditFabric(db, new DsmHasher()));
        await service.RecordAsync(new string('t', 64), "monitor", "correlation", Now, Targets);
        Assert.True((await db.AuditEvents.SingleAsync()).OnboardingId.Length <= 64);
        Assert.Equal((await db.AuditEvents.SingleAsync()).OnboardingId, (await db.LifecycleEvents.SingleAsync()).OnboardingId);
    }

    [Fact]
    public async Task IndependentMandateRequiresMissionAndInstitutionAcceptance()
    {
        using var db = Database();
        db.Add(new UniversalBankerCredential { TenantId = "tenant", KoreId = "operator", Designation = "IKUB",
            Status = "Certified", ValidFrom = Now.AddDays(-1), ExpiresAt = Now.AddDays(1), AssessmentEvidenceRef = "evidence:exam" });
        db.Add(new UniversalBankerLicence { TenantId = "tenant", KoreId = "operator", Status = "Active",
            ValidFrom = Now.AddDays(-1), ExpiresAt = Now.AddDays(1), RevalidationEvidenceRef = "evidence:licence" });
        db.Add(new UniversalBankerMandate { TenantId = "tenant", KoreId = "operator", InstitutionRef = "bank", Status = "Active",
            StartsAt = Now.AddHours(-1), ExpiresAt = Now.AddHours(1), ApprovalEvidenceRef = "evidence:mandate" });
        await db.SaveChangesAsync();
        var snapshot = await new UniversalBankerMonitoringService(db, new AuditFabric(db, new DsmHasher()))
            .RecordAsync("tenant", "monitor", "correlation", Now, Targets);
        Assert.Contains(snapshot.Findings, finding => finding.Code == "CROSS_BANK_MANDATE_WITHOUT_MISSION");
        Assert.Contains(snapshot.Findings, finding => finding.Code == "CROSS_BANK_MANDATE_WITHOUT_ACCEPTANCE");
    }
}