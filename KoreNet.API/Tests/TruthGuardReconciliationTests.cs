using System;
using System.IO;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.SettlementTruth;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using KoreNet.API.Services;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Moq;
using Xunit;

namespace KoreNet.API.Tests;

/// <summary>
/// ReconciliationPermitted consumer — classifies a payment's release-scope
/// decision history and drives the DLQ truth-guard sweep.
/// </summary>
public sealed class TruthGuardReconciliationTests : IDisposable
{
    private const string ReleaseScope = "SettlementRelease";
    private const string ReleaseAction = "RELEASE_SETTLEMENT";

    private static PaymentTruthDecisionRecord Record(
        string paymentId, PaymentTruthDecision decision, string code,
        string evidenceRef = "ev", string action = ReleaseAction,
        bool reconciliationPermitted = true, int minuteOffset = 0) => new()
    {
        PaymentIdentity = paymentId,
        Scope = ReleaseScope,
        Decision = decision,
        Code = code,
        EvidenceRef = evidenceRef,
        NextAuthorisedAction = action,
        RuleId = "SETTLEMENT-TRUTH-CORE",
        RuleVersion = "1.0.0",
        ReconciliationPermitted = reconciliationPermitted,
        DecidedAt = new DateTime(2026, 12, 19, 0, 0, 0, DateTimeKind.Utc).AddMinutes(minuteOffset)
    };

    [Fact]
    public void NoRecordsIsNoDecision()
    {
        var verdict = ReleaseDecisionReconciliation.Classify(Array.Empty<PaymentTruthDecisionRecord>(), ReleaseScope);
        Assert.Equal(ReleaseReconciliationState.NoDecision, verdict.State);
    }

    [Fact]
    public void AcceptedOnlyIsClean()
    {
        var verdict = ReleaseDecisionReconciliation.Classify(new[]
        {
            Record("P", PaymentTruthDecision.AcceptForPurpose, "ACCEPTED_FOR_PURPOSE")
        }, ReleaseScope);
        Assert.Equal(ReleaseReconciliationState.Clean, verdict.State);
        Assert.Equal(1, verdict.AcceptedCount);
    }

    [Fact]
    public void AcceptedThenConflictingClosureIsReconcilableConflict()
    {
        var verdict = ReleaseDecisionReconciliation.Classify(new[]
        {
            Record("P", PaymentTruthDecision.AcceptForPurpose, "ACCEPTED_FOR_PURPOSE", evidenceRef: "hash1"),
            Record("P", PaymentTruthDecision.FailClosed, "AUTHORITY_CONFLICTING", evidenceRef: "hash2", minuteOffset: 1),
            Record("P", PaymentTruthDecision.FailClosed, "AUTHORITY_CONFLICTING", evidenceRef: "hash3", minuteOffset: 2)
        }, ReleaseScope);
        Assert.Equal(ReleaseReconciliationState.ReconcilableConflict, verdict.State);
        Assert.Equal(1, verdict.AcceptedCount);
        Assert.Equal(2, verdict.ConflictedCount);
        Assert.NotNull(verdict.LatestAcceptedDecisionId);
    }

    [Fact]
    public void ClosureWithoutAcceptedBaseIsGenuineConflict()
    {
        var verdict = ReleaseDecisionReconciliation.Classify(new[]
        {
            Record("P", PaymentTruthDecision.FailClosed, "AUTHORITY_CONFLICTING")
        }, ReleaseScope);
        Assert.Equal(ReleaseReconciliationState.GenuineConflict, verdict.State);
        Assert.Equal(0, verdict.AcceptedCount);
    }

    [Fact]
    public void NonConflictClosureIsGenuineConflict()
    {
        var verdict = ReleaseDecisionReconciliation.Classify(new[]
        {
            Record("P", PaymentTruthDecision.AcceptForPurpose, "ACCEPTED_FOR_PURPOSE"),
            Record("P", PaymentTruthDecision.FailClosed, "DECISION_FAIL_CLOSED", minuteOffset: 1)
        }, ReleaseScope);
        Assert.Equal(ReleaseReconciliationState.GenuineConflict, verdict.State);
    }

    [Fact]
    public void DifferentScopeRecordsAreIgnored()
    {
        var verdict = ReleaseDecisionReconciliation.Classify(new[]
        {
            new PaymentTruthDecisionRecord
            {
                PaymentIdentity = "P", Scope = "BeneficiaryCredit",
                Decision = PaymentTruthDecision.FailClosed, Code = "AUTHORITY_CONFLICTING"
            }
        }, ReleaseScope);
        Assert.Equal(ReleaseReconciliationState.NoDecision, verdict.State);
    }

    // ── DLQ sweep ───────────────────────────────────────────────────────────

    private readonly FabricDbContext _context;
    private readonly Mock<IAuditTrail> _audit = new();
    private readonly string _storeDir;

    public TruthGuardReconciliationTests()
    {
        _context = new FabricDbContext(new DbContextOptionsBuilder<FabricDbContext>()
            .UseInMemoryDatabase(Guid.NewGuid().ToString()).Options);
        _storeDir = Path.Combine(Path.GetTempPath(), $"ptruth-{Guid.NewGuid():N}");
        Directory.CreateDirectory(_storeDir);
    }

    public void Dispose()
    {
        _context.Dispose();
        try { Directory.Delete(_storeDir, true); } catch { /* best-effort cleanup */ }
    }

    private IConfiguration StoreConfig() => new ConfigurationBuilder()
        .AddInMemoryCollection(new System.Collections.Generic.Dictionary<string, string?>
        {
            ["PaymentTruth:StoreDirectory"] = _storeDir
        }).Build();

    private TreasuryTransfer SeedDlqTransfer(string transferId)
    {
        var t = new TreasuryTransfer
        {
            TransferId = transferId,
            FromVaultId = "V-001",
            ToRecipientCode = "R-001",
            Amount = 100m,
            Currency = "USD",
            TransferType = "standard",
            Status = TransferStatus.Failed,
            MovementStatus = "DLQ",
            ErrorMessage = "gate denied",
            CreatedAt = DateTime.UtcNow.AddHours(-1),
            FailedAt = DateTime.UtcNow.AddMinutes(-30)
        };
        _context.TreasuryTransfers.Add(t);
        _context.SaveChanges();
        return t;
    }

    /// <summary>Seed the durable truth store the way the pre-fix gate did:
    /// an accepted decision, then conflicting FailClosed appends.</summary>
    private async Task SeedFalseBrickHistoryAsync(string paymentId, int conflictingClosures = 2)
    {
        var ledger = PaymentTruthStores.ResolveDecisionLedger(configuration: StoreConfig());
        await ledger.DecideAsync(Request(paymentId, "hash-attempt-1"));
        for (var i = 0; i < conflictingClosures; i++)
            await ledger.DecideAsync(Request(paymentId, $"hash-attempt-{i + 2}"));
    }

    private static InternalOutcomeDecisionRequest Request(string paymentId, string evidenceRef) => new(
        PaymentId: paymentId,
        Scope: ReleaseScope,
        ProposedOutcome: ProposedInternalOutcome.InternallySettled,
        CandidateAuthorities: new[] { "TRANSACTION-GATE" },
        RuleId: "SETTLEMENT-TRUTH-CORE",
        RuleVersion: "1.0.0",
        EvidenceRef: evidenceRef,
        Decider: "test",
        NextAuthorisedAction: ReleaseAction);

    [Fact]
    public async Task SweepFlagsAcceptedThenConflictedDlqTransferForReleaseReview()
    {
        var transfer = SeedDlqTransfer("TX-BRICKED-1");
        await SeedFalseBrickHistoryAsync(transfer.TransferId);
        var sut = new TreasuryTransferService(_context, _audit.Object);

        var sweep = await sut.SweepTruthGuardConflictsAsync(StoreConfig());

        Assert.Equal(1, sweep.Scanned);
        Assert.Equal(1, sweep.ReviewCandidates);
        Assert.Equal(new[] { transfer.TransferId }, sweep.ReviewCandidateIds);
        Assert.Equal(0, sweep.GenuineConflicts);
        var reloaded = await _context.TreasuryTransfers.FindAsync(transfer.TransferId);
        Assert.Equal("DLQ", reloaded!.MovementStatus); // flagged, never requeued
        Assert.StartsWith("RELEASE_REVIEW_REQUIRED", reloaded.ErrorMessage);
        Assert.Contains("gate denied", reloaded.ErrorMessage);
        Assert.Equal(TransferStatus.Failed, reloaded.Status);
        _audit.Verify(a => a.LogAsync("TruthGuardReleaseReviewRequired",
            It.Is<object>(o => o.ToString()!.Contains(transfer.TransferId))), Times.Once);
    }

    [Fact]
    public async Task SweepLeavesDlqWithoutDecisionHistoryAlone()
    {
        SeedDlqTransfer("TX-NO-HISTORY");
        var sut = new TreasuryTransferService(_context, _audit.Object);

        var sweep = await sut.SweepTruthGuardConflictsAsync(StoreConfig());

        Assert.Equal(1, sweep.Scanned);
        Assert.Equal(0, sweep.ReviewCandidates);
        Assert.Equal(1, sweep.NoDecision);
        var reloaded = await _context.TreasuryTransfers.FindAsync("TX-NO-HISTORY");
        Assert.Equal("gate denied", reloaded!.ErrorMessage);
    }

    [Fact]
    public async Task SweepSkipsNonDlqTransfers()
    {
        var t = SeedDlqTransfer("TX-PENDING-1");
        t.MovementStatus = "PENDING";
        await _context.SaveChangesAsync();
        await SeedFalseBrickHistoryAsync(t.TransferId);
        var sut = new TreasuryTransferService(_context, _audit.Object);

        var sweep = await sut.SweepTruthGuardConflictsAsync(StoreConfig());

        Assert.Equal(0, sweep.Scanned);
        Assert.Equal(0, sweep.ReviewCandidates);
    }

    [Fact]
    public async Task SweepLeavesGenuineConflictClosedAndUnchanged()
    {
        var transfer = SeedDlqTransfer("TX-GENUINE-CONFLICT");
        var failedAt = transfer.FailedAt;
        var ledger = PaymentTruthStores.ResolveDecisionLedger(configuration: StoreConfig());
        await ledger.DecideAsync(Request(transfer.TransferId, "hash-conflict") with
        {
            CandidateAuthorities = Array.Empty<string>()
        });
        var sut = new TreasuryTransferService(_context, _audit.Object);

        var result = await sut.SweepTruthGuardConflictsAsync(StoreConfig());

        Assert.Equal(1, result.GenuineConflicts);
        Assert.Empty(result.ReviewCandidateIds);
        Assert.Equal("DLQ", transfer.MovementStatus);
        Assert.Equal(TransferStatus.Failed, transfer.Status);
        Assert.Equal("gate denied", transfer.ErrorMessage);
        Assert.Equal(failedAt, transfer.FailedAt);
        _audit.Verify(a => a.LogAsync("TruthGuardReleaseReviewRequired", It.IsAny<object>()), Times.Never);
    }

    [Theory]
    [InlineData(0)]
    [InlineData(1001)]
    public async Task SweepRejectsInvalidBatchSize(int batchSize)
    {
        var sut = new TreasuryTransferService(_context, _audit.Object);

        await Assert.ThrowsAsync<ArgumentOutOfRangeException>(() =>
            sut.SweepTruthGuardConflictsAsync(StoreConfig(), batchSize));

        _audit.Verify(a => a.LogAsync(It.IsAny<string>(), It.IsAny<object>()), Times.Never);
    }

    [Fact]
    public async Task SweepIsIdempotentOnRepeatRuns()
    {
        var transfer = SeedDlqTransfer("TX-BRICKED-2");
        await SeedFalseBrickHistoryAsync(transfer.TransferId);
        var sut = new TreasuryTransferService(_context, _audit.Object);

        await sut.SweepTruthGuardConflictsAsync(StoreConfig());
        var second = await sut.SweepTruthGuardConflictsAsync(StoreConfig());

        Assert.Equal(1, second.ReviewCandidates);
        var reloaded = await _context.TreasuryTransfers.FindAsync(transfer.TransferId);
        Assert.Equal(1, reloaded!.ErrorMessage!
            .Split("RELEASE_REVIEW_REQUIRED", StringSplitOptions.None).Length - 1);
        _audit.Verify(a => a.LogAsync("TruthGuardDlqSweep", It.IsAny<object>()), Times.Exactly(2));
    }
}
