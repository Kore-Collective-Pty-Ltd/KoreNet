using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.SettlementTruth;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using KoreNet.API.Workers;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging.Abstractions;
using Microsoft.Extensions.Options;
using Moq;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class SettlementReconciliationWorkerTests
{
    [Fact]
    public async Task RunCycleAsync_VerifiedEligibleRow_MarksReconciled()
    {
        var completedAt = DateTime.UtcNow;
        var kip = CreateKipMock(success: true, completedAt);
        using var provider = CreateProvider(out var worker, kip, out var dbName);
        var row = CreateEligibleRow("KORE-ELIGIBLE-1");
        await SeedAsync(provider, row);

        var result = await worker.RunCycleAsync(CancellationToken.None);

        Assert.Equal(1, result.Examined);
        Assert.Equal(1, result.Reconciled);
        Assert.Equal(0, result.ReviewRequired);
        var persisted = await ReloadAsync(provider, row.Id);
        Assert.Equal(completedAt, persisted.ReconciledAt);
        kip.Verify(x => x.ReconcileGlMessagesAcksAsync(row.PaymentId, It.IsAny<CancellationToken>()), Times.Once);
    }

    [Fact]
    public async Task RunCycleAsync_VerificationFails_LeavesRowUnreconciledForReview()
    {
        var kip = CreateKipMock(success: false, DateTime.UtcNow);
        using var provider = CreateProvider(out var worker, kip, out _);
        var row = CreateEligibleRow("KORE-REVIEW-1");
        await SeedAsync(provider, row);

        var result = await worker.RunCycleAsync(CancellationToken.None);

        Assert.Equal(1, result.Examined);
        Assert.Equal(0, result.Reconciled);
        Assert.Equal(1, result.ReviewRequired);
        var persisted = await ReloadAsync(provider, row.Id);
        Assert.Null(persisted.ReconciledAt);
    }

    [Theory]
    [InlineData("KORE-PROBE-1")]
    [InlineData("SETTLE-TEST-1")]
    [InlineData("TEST-1")]
    [InlineData("KIPR-TEST-1")]
    public async Task RunCycleAsync_TestAndProbeRows_AreNeverVerifiedOrMarked(string paymentId)
    {
        var kip = CreateKipMock(success: true, DateTime.UtcNow);
        using var provider = CreateProvider(out var worker, kip, out _);
        var row = CreateEligibleRow(paymentId);
        await SeedAsync(provider, row);

        var result = await worker.RunCycleAsync(CancellationToken.None);

        Assert.Equal(0, result.Examined);
        var persisted = await ReloadAsync(provider, row.Id);
        Assert.Null(persisted.ReconciledAt);
        kip.Verify(x => x.ReconcileGlMessagesAcksAsync(It.IsAny<string>(), It.IsAny<CancellationToken>()), Times.Never);
    }

    [Fact]
    public async Task RunCycleAsync_SentinelGraceGlAndEvidenceExclusions_AreNotCandidates()
    {
        var kip = CreateKipMock(success: true, DateTime.UtcNow);
        using var provider = CreateProvider(out var worker, kip, out _);
        var rows = new[]
        {
            CreateEligibleRow("KORE-SENTINEL", status: "SETTLEMENT_LOCK"),
            CreateEligibleRow("KORE-IN-GRACE", settledAt: DateTime.UtcNow.AddMinutes(-5)),
            CreateEligibleRow("KORE-NOT-GL", glPosted: false),
            CreateEligibleRow("KORE-NO-REF", settlementReference: null),
            CreateEligibleRow("KORE-ALREADY", reconciledAt: DateTime.UtcNow)
        };
        await SeedAsync(provider, rows);

        var result = await worker.RunCycleAsync(CancellationToken.None);

        Assert.Equal(0, result.Examined);
        kip.Verify(x => x.ReconcileGlMessagesAcksAsync(It.IsAny<string>(), It.IsAny<CancellationToken>()), Times.Never);
    }

    [Fact]
    public async Task RunCycleAsync_RespectsBatchLimitInSettlementAgeOrder()
    {
        var kip = CreateKipMock(success: true, DateTime.UtcNow);
        using var provider = CreateProvider(out var worker, kip, out _, batchSize: 2);
        var oldest = CreateEligibleRow("KORE-BATCH-OLD", settledAt: DateTime.UtcNow.AddHours(-5));
        var middle = CreateEligibleRow("KORE-BATCH-MID", settledAt: DateTime.UtcNow.AddHours(-4));
        var newest = CreateEligibleRow("KORE-BATCH-NEW", settledAt: DateTime.UtcNow.AddHours(-3));
        await SeedAsync(provider, newest, middle, oldest);

        var result = await worker.RunCycleAsync(CancellationToken.None);

        Assert.Equal(2, result.Examined);
        Assert.Equal(2, result.Reconciled);
        Assert.NotNull((await ReloadAsync(provider, oldest.Id)).ReconciledAt);
        Assert.NotNull((await ReloadAsync(provider, middle.Id)).ReconciledAt);
        Assert.Null((await ReloadAsync(provider, newest.Id)).ReconciledAt);
    }

    private static Mock<IKipResyncOrchestrator> CreateKipMock(bool success, DateTime completedAt)
    {
        var mock = new Mock<IKipResyncOrchestrator>();
        mock.Setup(x => x.ReconcileGlMessagesAcksAsync(It.IsAny<string>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync((string koreId, CancellationToken _) => new ReconciliationResult
            {
                KoreId = koreId,
                StartedAt = completedAt.AddSeconds(-1),
                CompletedAt = completedAt,
                Success = success,
                Checks = new Dictionary<string, ReconciliationCheck>
                {
                    ["GL_MESSAGE_MATCH"] = new() { CheckName = "GL_MESSAGE_MATCH", Passed = success, CompletedAt = completedAt }
                }
            });
        return mock;
    }

    private static ServiceProvider CreateProvider(
        out SettlementReconciliationWorker worker,
        Mock<IKipResyncOrchestrator> kip,
        out string dbName,
        int batchSize = 100)
    {
        var databaseName = Guid.NewGuid().ToString("N");
        dbName = databaseName;
        var services = new ServiceCollection();
        services.AddDbContext<FabricDbContext>(options => options.UseInMemoryDatabase(databaseName));
        services.AddSingleton(kip.Object);
        services.AddSingleton<IAuditTrail, NullAuditTrail>();

        var provider = services.BuildServiceProvider();
        worker = new SettlementReconciliationWorker(
            provider.GetRequiredService<IServiceScopeFactory>(),
            Options.Create(new SettlementReconciliationOptions
            {
                Enabled = true,
                BatchSize = batchSize,
                GraceMinutes = 60,
                IntervalMinutes = 15
            }),
            NullLogger<SettlementReconciliationWorker>.Instance);
        return provider;
    }

    private static SettlementTransactionEntity CreateEligibleRow(
        string paymentId,
        string status = "SETTLED_CONFIRMED",
        bool glPosted = true,
        DateTime? settledAt = null,
        string? settlementReference = "settlement-ref-1",
        DateTime? reconciledAt = null)
    {
        return new SettlementTransactionEntity
        {
            Id = Guid.NewGuid(),
            PaymentId = paymentId,
            Status = status,
            GlPosted = glPosted,
            Amount = 100m,
            Currency = "USD",
            CreatedAt = DateTime.UtcNow.AddHours(-6),
            SettledAt = settledAt ?? DateTime.UtcNow.AddHours(-2),
            SettlementReference = settlementReference,
            ReconciledAt = reconciledAt,
            Uetr = Guid.NewGuid().ToString("N")
        };
    }

    private static async Task SeedAsync(ServiceProvider provider, params SettlementTransactionEntity[] rows)
    {
        await using var scope = provider.CreateAsyncScope();
        var db = scope.ServiceProvider.GetRequiredService<FabricDbContext>();
        db.SettlementTransactions.AddRange(rows);
        await db.SaveChangesAsync();
    }

    private static async Task<SettlementTransactionEntity> ReloadAsync(ServiceProvider provider, Guid id)
    {
        await using var scope = provider.CreateAsyncScope();
        var db = scope.ServiceProvider.GetRequiredService<FabricDbContext>();
        return await db.SettlementTransactions.AsNoTracking().SingleAsync(row => row.Id == id);
    }

    private sealed class NullAuditTrail : IAuditTrail
    {
        public Task LogAsync(string action, object data) => Task.CompletedTask;
        public Task LogAsync(AuditEntry entry) => Task.CompletedTask;
        public Task LogSecurityEventAsync(string eventType, string userId, object details) => Task.CompletedTask;
        public Task LogVaultOperationAsync(string vaultId, string operation, object details) => Task.CompletedTask;
        public Task LogComplianceEventAsync(string complianceType, object data) => Task.CompletedTask;
    }
}
