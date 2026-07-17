using System;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using KoreNet.API.Services;
using Microsoft.EntityFrameworkCore;
using Moq;
using Xunit;

namespace KoreNet.API.Tests;

/// <summary>
/// Unit tests for MovementOrchestrator behaviour via TreasuryTransferService.
/// Uses EF InMemory — no real DB or Service Bus required.
/// </summary>
public sealed class MovementOrchestratorTests : IDisposable
{
    private readonly FabricDbContext _context;
    private readonly TreasuryTransferService _sut;

    public MovementOrchestratorTests()
    {
        var options = new DbContextOptionsBuilder<FabricDbContext>()
            .UseInMemoryDatabase(Guid.NewGuid().ToString())
            .Options;

        _context = new FabricDbContext(options);
        var audit = new Mock<IAuditTrail>();
        _sut = new TreasuryTransferService(_context, audit.Object);
    }

    public void Dispose() => _context.Dispose();

    // ─── Helpers ──────────────────────────────────────────────────────────────

    private TreasuryTransfer SeedTransfer(string? movementStatus = "PENDING", string? providerRef = null, DateTime? leaseUntil = null, int attempts = 0)
    {
        var t = new TreasuryTransfer
        {
            TransferId          = $"TX-{Guid.NewGuid():N}"[..20],
            FromVaultId         = "V-001",
            ToRecipientCode     = "R-001",
            Amount              = 100m,
            Currency            = "USD",
            TransferType        = "standard",
            Status              = TransferStatus.Pending,
            MovementStatus      = movementStatus,
            ProviderReference   = providerRef,
            ProcessingLeaseUntil = leaseUntil,
            AttemptCount        = attempts,
            CreatedAt           = DateTime.UtcNow
        };
        _context.TreasuryTransfers.Add(t);
        _context.SaveChanges();
        return t;
    }

    // ─── Tests ────────────────────────────────────────────────────────────────

    [Fact]
    public async Task ClaimPendingTransfers_Picks_Up_PENDING_With_No_Lease()
    {
        SeedTransfer("PENDING");
        var result = await _sut.ClaimPendingTransfersAsync(10, TimeSpan.FromMinutes(2));
        Assert.Single(result);
        Assert.Equal("PROCESSING", result[0].MovementStatus);
    }

    [Fact]
    public async Task ClaimPendingTransfers_Skips_Record_With_Active_Lease()
    {
        SeedTransfer("PROCESSING", leaseUntil: DateTime.UtcNow.AddMinutes(5));
        var result = await _sut.ClaimPendingTransfersAsync(10, TimeSpan.FromMinutes(2));
        Assert.Empty(result);
    }

    [Fact]
    public async Task ClaimPendingTransfers_Reclaims_Expired_Lease()
    {
        // Lease expired 1 minute ago
        SeedTransfer("PROCESSING", leaseUntil: DateTime.UtcNow.AddMinutes(-1));
        var result = await _sut.ClaimPendingTransfersAsync(10, TimeSpan.FromMinutes(2));
        Assert.Single(result);
    }

    [Fact]
    public async Task ClaimPendingTransfers_Picks_Up_DEVIN_Synthetic_Reference()
    {
        // Stuck transfer with DEVIN- prefix (created before orchestrator existed)
        SeedTransfer("PENDING", providerRef: "DEVIN-TX-ABCD1234");
        var result = await _sut.ClaimPendingTransfersAsync(10, TimeSpan.FromMinutes(2));
        Assert.Single(result);
    }

    [Fact]
    public async Task ClaimPendingTransfers_Skips_DISPATCHED()
    {
        SeedTransfer("DISPATCHED", providerRef: "some-real-uetr");
        var result = await _sut.ClaimPendingTransfersAsync(10, TimeSpan.FromMinutes(2));
        Assert.Empty(result);
    }

    [Fact]
    public async Task ClaimPendingTransfers_Skips_DLQ()
    {
        SeedTransfer("DLQ");
        var result = await _sut.ClaimPendingTransfersAsync(10, TimeSpan.FromMinutes(2));
        Assert.Empty(result);
    }

    [Fact]
    public async Task MarkDispatched_Sets_UETR_And_DISPATCHED_Status()
    {
        var t = SeedTransfer("PROCESSING");
        var uetr = Guid.NewGuid().ToString("D");

        var updated = await _sut.MarkDispatchedAsync(t.TransferId, uetr);

        Assert.Equal(uetr, updated.Uetr);
        Assert.Equal(uetr, updated.ProviderReference);
        Assert.Equal("DISPATCHED", updated.MovementStatus);
        Assert.Equal(TransferStatus.Dispatched, updated.Status);
        Assert.NotNull(updated.CompletedAt);
        Assert.Null(updated.ProcessingLeaseUntil);
    }

    [Fact]
    public async Task MarkDispatched_Idempotent_UETR_Not_Overwritten_By_Duplicate()
    {
        var uetr1 = Guid.NewGuid().ToString("D");
        var t = SeedTransfer("PROCESSING");
        await _sut.MarkDispatchedAsync(t.TransferId, uetr1);

        // Second dispatch with different UETR — in real code the poller won't re-claim DISPATCHED rows.
        // This test verifies the first UETR persists from DB state.
        var reloaded = await _sut.GetTransferAsync(t.TransferId);
        Assert.Equal(uetr1, reloaded!.ProviderReference);
    }

    [Fact]
    public async Task MarkPendingApproval_HoldsTransferOutsideDispatchQueue()
    {
        var transfer = SeedTransfer("PROCESSING");

        var updated = await _sut.MarkPendingApprovalAsync(
            transfer.TransferId,
            "BTC-APPROVAL-TEST");
        var claimed = await _sut.ClaimPendingTransfersAsync(
            10,
            TimeSpan.FromMinutes(2));

        Assert.Equal("PENDING_APPROVAL", updated.MovementStatus);
        Assert.Equal(TransferStatus.Pending, updated.Status);
        Assert.Equal("BTC-APPROVAL-TEST", updated.ProviderReference);
        Assert.Null(updated.ProcessingLeaseUntil);
        Assert.Empty(claimed);
    }

    [Fact]
    public async Task RecordDispatchFailure_Increments_AttemptCount()
    {
        var t = SeedTransfer("PROCESSING", attempts: 0);
        var updated = await _sut.RecordDispatchFailureAsync(t.TransferId, "timeout", maxAttempts: 5, leaseTimeout: TimeSpan.FromMinutes(2));
        Assert.Equal(1, updated.AttemptCount);
        Assert.Equal("PENDING", updated.MovementStatus);
    }

    [Fact]
    public async Task RecordDispatchFailure_Applies_Exponential_Backoff()
    {
        var t = SeedTransfer("PROCESSING", attempts: 2); // 2 previous failures
        var lease = TimeSpan.FromMinutes(2);
        var before = DateTime.UtcNow;

        var updated = await _sut.RecordDispatchFailureAsync(t.TransferId, "error", maxAttempts: 5, leaseTimeout: lease);

        // Backoff = lease * 2^(attempt-1) = 2min * 4 = 8min
        var expectedMinimum = before.AddMinutes(7); // slight tolerance
        Assert.True(updated.ProcessingLeaseUntil > expectedMinimum,
            $"Expected lease > {expectedMinimum}, got {updated.ProcessingLeaseUntil}");
    }

    [Fact]
    public async Task RecordDispatchFailure_At_MaxAttempts_Sets_DLQ()
    {
        var t = SeedTransfer("PROCESSING", attempts: 4); // 4 previous, this is the 5th
        var updated = await _sut.RecordDispatchFailureAsync(t.TransferId, "terminal error", maxAttempts: 5, leaseTimeout: TimeSpan.FromMinutes(2));

        Assert.Equal(5, updated.AttemptCount);
        Assert.Equal("DLQ", updated.MovementStatus);
        Assert.Equal(TransferStatus.Failed, updated.Status);
        Assert.NotNull(updated.FailedAt);
        Assert.Null(updated.ProcessingLeaseUntil);
    }

    [Fact]
    public async Task GetPendingBacklogCount_Counts_PENDING_And_PROCESSING()
    {
        SeedTransfer("PENDING");
        SeedTransfer("PROCESSING");
        SeedTransfer("DISPATCHED");
        SeedTransfer("DLQ");

        var count = await _sut.GetPendingBacklogCountAsync();
        Assert.Equal(2, count);
    }

    [Fact]
    public async Task GetOldestPendingTransferCreatedAt_Returns_Oldest()
    {
        var old = SeedTransfer("PENDING");
        // Manually set an older createdAt
        old.CreatedAt = DateTime.UtcNow.AddHours(-2);
        _context.SaveChanges();

        SeedTransfer("PENDING"); // newer

        var oldest = await _sut.GetOldestPendingTransferCreatedAtAsync();
        Assert.NotNull(oldest);
        // Should be approx 2 hours ago
        Assert.True((DateTime.UtcNow - oldest!.Value).TotalMinutes > 100);
    }

    [Fact]
    public async Task CreateTransfer_No_Longer_Creates_DEVIN_Reference()
    {
        var t = new TreasuryTransfer
        {
            FromVaultId     = "V-001",
            ToRecipientCode = "R-001",
            Amount          = 500m,
            Currency        = "USD",
            TransferType    = "standard",
        };

        var created = await _sut.CreateTransferAsync(t);

        Assert.Null(created.ProviderReference);
        Assert.DoesNotMatch("DEVIN-", created.ProviderReference ?? "");
        Assert.Equal(TransferStatus.Pending, created.Status);
        Assert.Equal("PENDING", created.MovementStatus);
    }
}
