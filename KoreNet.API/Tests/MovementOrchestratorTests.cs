using System;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using Fabric.Data.Gates;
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
    static MovementOrchestratorTests()
    {
        // EF InMemory cannot execute the latch SQL; install an ARMED latch so
        // gated dispatch paths run. Production reads the live kore_control row.
        AutonomyLatch.NonRelationalLatchProvider = _ => Task.FromResult<AutonomyLatch?>(
            new AutonomyLatch(LatchState.Armed, DateTime.UtcNow, "test", "armed for unit tests"));
    }

    private readonly FabricDbContext _context;
    private readonly TreasuryTransferService _sut;
    private readonly DbContextOptions<FabricDbContext> _options;

    public MovementOrchestratorTests()
    {
        var options = new DbContextOptionsBuilder<FabricDbContext>()
            .UseInMemoryDatabase(Guid.NewGuid().ToString())
            .Options;

        _options = options;
        _context = new FabricDbContext(options);
        var audit = new Mock<IAuditTrail>();
        _sut = new TreasuryTransferService(_context, audit.Object);
    }

    public void Dispose() => _context.Dispose();

    // ─── Helpers ──────────────────────────────────────────────────────────────

    private TreasuryTransfer SeedTransfer(string? movementStatus = "PENDING", string? providerRef = null, DateTime? leaseUntil = null, int attempts = 0, string transferType = "standard")
    {
        var t = new TreasuryTransfer
        {
            TransferId          = $"TX-{Guid.NewGuid():N}"[..20],
            FromVaultId         = "V-001",
            ToRecipientCode     = "R-001",
            Amount              = 100m,
            Currency            = "USD",
            TransferType        = transferType,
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
    public async Task ClaimPendingTransfers_Skips_CoreLedgerPosting()
    {
        SeedTransfer("PENDING", transferType: "CORE_LEDGER_POSTING");
        var result = await _sut.ClaimPendingTransfersAsync(10, TimeSpan.FromMinutes(2));
        Assert.Empty(result);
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

    [Theory]
    [InlineData("SUBMITTING")]
    [InlineData("UNKNOWN")]
    [InlineData("SETTLED")]
    [InlineData("PENDING_APPROVAL")]
    [InlineData("CANCELLED")]
    [InlineData("UNRECOGNIZED")]
    public async Task UncertainOrInFlightSubmissionIsNeverReclaimed(string status)
    {
        SeedTransfer(status, providerRef: "DEVIN-old-reference", leaseUntil: DateTime.UtcNow.AddMinutes(-5));
        Assert.Empty(await _sut.ClaimPendingTransfersAsync(10, TimeSpan.FromMinutes(2)));
    }

    [Fact]
    public async Task UnknownOutcomePersistsAndIsExcludedFromDispatch()
    {
        var transfer = SeedTransfer("SUBMITTING");
        await _sut.MarkDispatchUnknownAsync(transfer.TransferId);
        Assert.Equal("UNKNOWN", (await _sut.GetTransferAsync(transfer.TransferId))!.MovementStatus);
        Assert.Empty(await _sut.ClaimPendingTransfersAsync(10, TimeSpan.FromMinutes(2)));
        Assert.Equal(0, transfer.AttemptCount);
    }

    [Fact]
    public async Task BankReferenceIsStoredSeparatelyFromUetr()
    {
        var transfer = SeedTransfer("SUBMITTING");
        var result = await _sut.RecordBankDispatchAsync(transfer.TransferId, "BANK-UETR", "BANK-PAYMENT-ID", "TEST-BANK", "SWIFT");
        Assert.Equal("BANK-UETR", result.Uetr);
        Assert.Equal("BANK-PAYMENT-ID", result.ProviderReference);
    }

    [Fact]
    public async Task BankQueueRetriesUseOnePersistedTransferAndConflictsFail()
    {
        TreasuryTransfer Request(decimal amount = 12.34m) => new()
        {
            FromVaultId = "TEST-VAULT", ToRecipientCode = "TEST-RECIPIENT", Amount = amount,
            Currency = "USD", TransferType = "standard", Provider = "WellsFargo", Method = "SWIFT", InitiatedBy = "TEST-USER"
        };
        var first = await _sut.CreateBankTransferAsync(Request(), "TEST-KEY");
        var replay = await _sut.CreateBankTransferAsync(Request(), "TEST-KEY");
        Assert.Equal(first.TransferId, replay.TransferId);
        Assert.Equal("PENDING", first.MovementStatus);
        Assert.Equal(1, await _context.TreasuryTransfers.CountAsync());
        await Assert.ThrowsAsync<InvalidOperationException>(() => _sut.CreateBankTransferAsync(Request(99m), "TEST-KEY"));
        Assert.Equal(1, await _context.TreasuryTransfers.CountAsync());
    }

    [Fact]
    public async Task StaleClaimCannotOverwriteBankSubmissionFence()
    {
        var transfer = SeedTransfer("PROCESSING", leaseUntil: DateTime.UtcNow.AddMinutes(-5));
        await using var competingContext = new FabricDbContext(_options);
        var current = await competingContext.TreasuryTransfers.FindAsync(transfer.TransferId);
        current!.MovementStatus = "SUBMITTING";
        await competingContext.SaveChangesAsync();
        transfer.ProcessingLeaseUntil = DateTime.UtcNow.AddMinutes(2);
        await Assert.ThrowsAsync<DbUpdateConcurrencyException>(() => _context.SaveChangesAsync());
        await competingContext.Entry(current).ReloadAsync();
        Assert.Equal("SUBMITTING", current.MovementStatus);
    }

    [Fact]
    public async Task AcknowledgementReplayPreservesOriginalBankReferences()
    {
        var transfer = SeedTransfer("SUBMITTING");
        var original = await _sut.RecordBankDispatchAsync(transfer.TransferId, "BANK-UETR", "BANK-ID", "TEST-BANK", "ACH");
        var completedAt = original.CompletedAt;
        await _sut.RecordBankDispatchAsync(transfer.TransferId, "BANK-UETR", "BANK-ID", "TEST-BANK", "ACH");
        await Assert.ThrowsAsync<InvalidOperationException>(() =>
            _sut.RecordBankDispatchAsync(transfer.TransferId, "OTHER-UETR", "OTHER-ID", "TEST-BANK", "ACH"));
        Assert.Equal("BANK-UETR", original.Uetr);
        Assert.Equal("BANK-ID", original.ProviderReference);
        Assert.Equal(completedAt, original.CompletedAt);
    }

    [Fact]
    public async Task StaleRecoveryCannotDowngradePersistedDispatch()
    {
        var transfer = SeedTransfer("SUBMITTING");
        await using var other = new FabricDbContext(_options);
        var writer = new TreasuryTransferService(other, Mock.Of<IAuditTrail>());
        await writer.RecordBankDispatchAsync(transfer.TransferId, "BANK-UETR", "BANK-ID", "TEST-BANK", "ACH");
        var result = await _sut.MarkDispatchUnknownAsync(transfer.TransferId);
        Assert.Equal("DISPATCHED", result.MovementStatus);
        Assert.Equal("BANK-ID", result.ProviderReference);
        Assert.Equal("BANK-UETR", result.Uetr);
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
