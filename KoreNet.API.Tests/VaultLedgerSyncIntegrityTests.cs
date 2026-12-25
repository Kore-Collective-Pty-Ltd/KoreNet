using Common.Fabric.Services;
using Common.Fabric.Audit;
using Common.Fabric.Compliance;
using Common.Fabric.ULL;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;
using BackendSyncReceipt = Common.Fabric.ULL.ULLSyncResult;

namespace KoreNet.API.Tests;

public sealed class VaultLedgerSyncIntegrityTests
{
    [Fact]
    public void EmptySyncCannotSucceed()
    {
        Assert.False(VaultLedgerSyncIntegrity.IsComplete(new LedgerSyncResult(), false, false));
    }

    [Fact]
    public void FailedVaultSyncCannotSucceed()
    {
        var result = CompletedLedger();
        result.VaultSyncResult = new VaultSyncResult { Success = false };
        Assert.False(VaultLedgerSyncIntegrity.IsComplete(result, true, false));
    }

    [Fact]
    public void MissingBroadcastCannotSucceed()
    {
        Assert.False(VaultLedgerSyncIntegrity.IsComplete(CompletedLedger(), false, true));
    }

    [Fact]
    public void LedgerOnlySyncCanCompleteWithEvidence()
    {
        Assert.True(VaultLedgerSyncIntegrity.IsComplete(CompletedLedger(), false, false));
    }

    [Fact]
    public void MissingCommitHashCannotSucceed()
    {
        var result = CompletedLedger();
        result.SyncSteps[0].SyncHash = "";
        Assert.False(VaultLedgerSyncIntegrity.IsComplete(result, false, false));
    }

    [Fact]
    public void ExactProjectionMatches()
    {
        var entry = Entry(1);
        Assert.True(VaultLedgerSyncIntegrity.Compare(new[] { entry }, new[] { entry }).Matched);
    }

    [Fact]
    public void ChangedAmountOrDigestDoesNotMatch()
    {
        var entry = Entry(1);
        Assert.False(VaultLedgerSyncIntegrity.Compare(new[] { entry },
            new[] { entry with { AmountMinor = 101 } }).Matched);
        Assert.False(VaultLedgerSyncIntegrity.Compare(new[] { entry },
            new[] { entry with { CommitDigest = "other" } }).Matched);
    }

    [Fact]
    public void DuplicateAndMissingEntriesAreRejected()
    {
        var entry = Entry(1);
        Assert.False(VaultLedgerSyncIntegrity.Compare(new[] { entry },
            new[] { entry, entry }).Matched);
        Assert.False(VaultLedgerSyncIntegrity.Compare(new[] { entry, Entry(2) },
            new[] { entry }).Matched);
    }

    [Fact]
    public void MatchingButGappedStreamsAreRejected()
    {
        var entries = new[] { Entry(1), Entry(3) };
        Assert.False(VaultLedgerSyncIntegrity.Compare(entries, entries).Matched);
    }

    private static LedgerSyncOrchestrator Orchestrator(Mock<IUniversalLiquidityLedgerService> backend, Mock<IAuditTrail> audit)
        => new(NullLogger<LedgerSyncOrchestrator>.Instance, audit.Object, backend.Object,
            Mock.Of<IULLComplianceBroadcastService>(), Mock.Of<IVaultBroadcastService>(),
            Mock.Of<IKoreIdService>(), Mock.Of<IRegulatoryComplianceEngine>());

    private static LedgerSyncRequest Request(string ledger) => new()
    {
        IncludeKoreLedger = ledger == "KoreLedger", IncludeCoreLedger = ledger == "CoreLedger",
        IncludeULL = ledger == "ULL", IncludeUAL = ledger == "UAL", IncludeUBL = ledger == "UBL",
        IncludeKoreChain = ledger == "KoreChain", SyncVaults = false, BroadcastAfterSync = false,
        RequestedBy = "synthetic-ledger-sync-test"
    };

    [Theory]
    [InlineData("KoreLedger")]
    [InlineData("CoreLedger")]
    [InlineData("ULL")]
    [InlineData("UAL")]
    [InlineData("UBL")]
    [InlineData("KoreChain")]
    public async Task LedgerCountsComeFromExecutedBackendReceipt(string ledger)
    {
        var backend = new Mock<IUniversalLiquidityLedgerService>(MockBehavior.Strict);
        var audit = new Mock<IAuditTrail>();
        var timestamp = DateTime.UtcNow;
        backend.Setup(s => s.SyncLedgerAsync(ledger, It.IsAny<CancellationToken>()))
            .ReturnsAsync(new BackendSyncReceipt { Success = true, LedgerId = ledger, EntriesSynced = 3, SyncedAt = timestamp });

        var result = await Orchestrator(backend, audit).ExecuteComprehensiveSyncAsync(Request(ledger));

        Assert.True(result.Success);
        Assert.Equal(3, result.TotalEntriesSynced);
        var step = Assert.Single(result.SyncSteps);
        Assert.Equal(timestamp, step.SyncedAt);
        Assert.NotEmpty(step.SyncHash);
        Assert.Equal("NORMALIZED_BACKEND_SYNC_RECEIPT", step.AdditionalData["evidenceType"]);
        Assert.Equal(false, step.AdditionalData["ledgerContentVerified"]);
        audit.Verify(a => a.LogAsync("LEDGER_SYNCHRONISED", It.IsAny<object>()), Times.Once);
        backend.Verify(s => s.SyncLedgerAsync(ledger, It.IsAny<CancellationToken>()), Times.Once);
        backend.VerifyNoOtherCalls();
    }

    [Theory]
    [InlineData("failed")]
    [InlineData("wrongLedger")]
    [InlineData("negativeCount")]
    [InlineData("missingTimestamp")]
    [InlineData("nullReceipt")]
    public async Task IncompleteBackendReceipt_CannotProduceSuccessfulSync(string defect)
    {
        var backend = new Mock<IUniversalLiquidityLedgerService>(MockBehavior.Strict);
        var audit = new Mock<IAuditTrail>();
        var receipt = new BackendSyncReceipt { Success = true, LedgerId = "KoreLedger", EntriesSynced = 3, SyncedAt = DateTime.UtcNow };
        if (defect == "failed") receipt.Success = false;
        if (defect == "wrongLedger") receipt.LedgerId = "OTHER";
        if (defect == "negativeCount") receipt.EntriesSynced = -1;
        if (defect == "missingTimestamp") receipt.SyncedAt = default;
        backend.Setup(s => s.SyncLedgerAsync("KoreLedger", It.IsAny<CancellationToken>()))
            .ReturnsAsync(defect == "nullReceipt" ? null! : receipt);

        var result = await Orchestrator(backend, audit).ExecuteComprehensiveSyncAsync(Request("KoreLedger"));

        Assert.False(result.Success);
        Assert.Equal(0, result.TotalEntriesSynced);
        Assert.Empty(Assert.Single(result.SyncSteps).SyncHash);
        Assert.NotEmpty(result.Errors);
        audit.Verify(a => a.LogAsync("LEDGER_SYNCHRONISED", It.IsAny<object>()), Times.Never);
        audit.Verify(a => a.LogAsync("LEDGER_SYNCHRONISATION_FAILED", It.IsAny<object>()), Times.Once);
    }

    [Fact]
    public async Task MissingVaultBackend_DoesNotManufactureVaultCounts()
    {
        var backend = new Mock<IUniversalLiquidityLedgerService>(MockBehavior.Strict);
        var request = Request("NONE");
        request.SyncVaults = true;
        var result = await Orchestrator(backend, new Mock<IAuditTrail>()).ExecuteComprehensiveSyncAsync(request);

        Assert.False(result.Success);
        Assert.NotNull(result.VaultSyncResult);
        Assert.Equal(0, result.VaultSyncResult.TotalVaultsSynced);
        Assert.All(result.VaultSyncResult.VaultTypeResults, r =>
        {
            Assert.False(r.Success);
            Assert.Equal(0, r.VaultCount);
            Assert.Empty(r.SyncHash);
            Assert.NotNull(r.ErrorMessage);
        });
        backend.VerifyNoOtherCalls();
    }

    [Fact]
    public async Task MissingMergeAdapters_DoNotManufactureMergeReconciliationOrAnchorEvidence()
    {
        var backend = new Mock<IUniversalLiquidityLedgerService>(MockBehavior.Strict);
        var result = await Orchestrator(backend, new Mock<IAuditTrail>()).MergeAllLedgersAsync(new LedgerMergeRequest
        {
            SourceLedgers = new List<string> { "KoreLedger" },
            TargetLedger = "MasterLedger",
            RequestedBy = "synthetic-ledger-merge-test"
        });

        Assert.False(result.Success);
        Assert.Equal(0, result.SuccessfulMerges);
        Assert.Equal(0, result.TotalEntriesMerged);
        var step = Assert.Single(result.MergeSteps);
        Assert.False(step.Success);
        Assert.Empty(step.MergeHash);
        Assert.NotNull(step.ErrorMessage);
        Assert.NotNull(result.ReconciliationResult);
        Assert.False(result.ReconciliationResult.Success);
        Assert.Equal(0, result.ReconciliationResult.MatchedEntries);
        Assert.Empty(result.ReconciliationResult.ReconciliationHash);
        Assert.NotNull(result.BlockchainAnchor);
        Assert.False(result.BlockchainAnchor.Success);
        Assert.Empty(result.BlockchainAnchor.TransactionHash);
        Assert.Equal(0, result.BlockchainAnchor.BlockNumber);
        Assert.NotEmpty(result.Errors);
        backend.VerifyNoOtherCalls();
    }

    [Fact]
    public async Task MergeWithoutSourcesOrAnchorRequest_CannotSucceedAndDoesNotAnchor()
    {
        var backend = new Mock<IUniversalLiquidityLedgerService>(MockBehavior.Strict);
        var result = await Orchestrator(backend, new Mock<IAuditTrail>()).MergeAllLedgersAsync(new LedgerMergeRequest
        {
            SourceLedgers = new List<string>(),
            AnchorToBlockchain = false,
            RequestedBy = "synthetic-ledger-merge-test"
        });

        Assert.False(result.Success);
        Assert.Empty(result.MergeSteps);
        Assert.Null(result.BlockchainAnchor);
        Assert.Contains(result.Errors, error => error.Contains("No source ledgers"));
        backend.VerifyNoOtherCalls();
    }

    [Fact]
    public async Task MissingBroadcastAcknowledgementChannel_DoesNotManufacturePositiveAck()
    {
        var backend = new Mock<IUniversalLiquidityLedgerService>(MockBehavior.Strict);
        var result = await Orchestrator(backend, new Mock<IAuditTrail>()).BroadcastToAllChannelsAsync(new BroadcastRequest
        {
            BroadcastType = "LEDGER_SYNC_COMPLETE",
            Payload = "{\"synthetic\":true}",
            Targets = new List<string> { "KoreNetwork" }
        });

        Assert.False(result.Success);
        Assert.Equal(0, result.SuccessfulBroadcasts);
        Assert.Equal(1, result.FailedBroadcasts);
        var target = Assert.Single(result.TargetResults);
        Assert.False(target.Success);
        Assert.Empty(target.ResponseCode);
        Assert.Equal(default, target.AcknowledgedAt);
        Assert.NotNull(target.ErrorMessage);
        Assert.NotEmpty(result.Errors);
        backend.VerifyNoOtherCalls();
    }

    private static VaultLedgerSyncIntegrity.Entry Entry(long sequence) =>
        new($"journal-{sequence}", "vault-A", "ZAR", sequence, 100, $"digest-{sequence}");

    private static LedgerSyncResult CompletedLedger() => new()
    {
        SyncSteps = new() { new LedgerSyncStepResult
        {
            LedgerType = "KoreLedger", Success = true, EntriesSynced = 1, SyncHash = "commit-digest"
        } }
    };
}
