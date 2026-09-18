using System.Text.Json;
using KoreNet.GenesisFinalization.Application.Executors;
using KoreNet.GenesisFinalization.Core.Entities;
using KoreNet.GenesisFinalization.Core.Enums;
using KoreNet.GenesisFinalization.Core.Interfaces;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace GenesisLedgerEvidence.Tests;

public sealed class LedgerPortTests
{
    private static readonly string Checksum = new('a', 64);
    private readonly GenesisExecutionContext _context = new()
    {
        TenantId = Guid.NewGuid(), RunId = Guid.NewGuid(), CorrelationId = Guid.NewGuid().ToString()
    };
    private readonly Mock<IGenesisAuditRepository> _audit = new();
    private readonly Mock<ILedgerMergeJobRepository> _merge = new();
    private readonly Mock<ILedgerSyncEventRepository> _sync = new();
    private readonly Mock<IGenesisLedgerEvidence> _evidence = new();

    public LedgerPortTests()
    {
        _evidence.Setup(port => port.GetEvidenceAsync(It.IsAny<CancellationToken>())).ReturnsAsync(Observation());
        _merge.Setup(repo => repo.GetByRunIdAsync(_context.RunId, It.IsAny<CancellationToken>()))
            .ReturnsAsync(Array.Empty<LedgerMergeJob>());
        _sync.Setup(repo => repo.GetByRunIdAsync(_context.RunId, It.IsAny<CancellationToken>()))
            .ReturnsAsync(Array.Empty<LedgerSyncEvent>());
    }

    private static LedgerEvidence Observation(int entries = 2, string? checksum = null, int orphans = 0, int duplicates = 0) => new()
    {
        EntryCount = entries, Checksum = checksum ?? Checksum, OrphanChainLinks = orphans,
        DuplicateEntryHashes = duplicates, Source = "isolated-shadow-ledger", ObservedAtUtc = DateTime.UtcNow
    };

    [Theory]
    [InlineData(0, 0, 0)]
    [InlineData(-1, 0, 0)]
    [InlineData(2, 1, 0)]
    [InlineData(2, 0, 1)]
    [InlineData(2, -1, 0)]
    public void InvalidCountsCannotProveIntegrity(int entries, int orphans, int duplicates) =>
        Assert.False(Observation(entries, orphans: orphans, duplicates: duplicates).ChainIntact);

    [Theory]
    [InlineData("")]
    [InlineData("not-a-hash")]
    [InlineData("zzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzzz")]
    public void InvalidChecksumCannotProveIntegrity(string checksum) => Assert.False(Observation(checksum: checksum).ChainIntact);

    [Theory]
    [InlineData(13)]
    [InlineData(14)]
    [InlineData(15)]
    public async Task SectionsRejectAbsentEvidence(int section)
    {
        _evidence.Setup(port => port.GetEvidenceAsync(It.IsAny<CancellationToken>())).ReturnsAsync((LedgerEvidence?)null);
        var result = await Executor(section).ExecuteAsync(_context);
        Assert.Equal(SectionStatus.Failed, result.Status);
        _audit.Verify(repo => repo.SaveChangesAsync(It.IsAny<CancellationToken>()), Times.Once);
    }

    [Theory]
    [InlineData(13)]
    [InlineData(14)]
    [InlineData(15)]
    public async Task SectionsRejectEmptyEvidence(int section)
    {
        _evidence.Setup(port => port.GetEvidenceAsync(It.IsAny<CancellationToken>())).ReturnsAsync(Observation(0));
        Assert.Equal(SectionStatus.Failed, (await Executor(section).ExecuteAsync(_context)).Status);
    }

    [Theory]
    [InlineData("failed")]
    [InlineData("tenant")]
    [InlineData("run")]
    [InlineData("duplicate")]
    public async Task ReconciliationRefusesConflictingRetry(string defect)
    {
        var jobs = MergeJobs();
        if (defect == "failed") jobs[0].Fail("failed");
        if (defect == "tenant") jobs[0].SetTenant(Guid.NewGuid());
        if (defect == "run") jobs[0] = LedgerMergeJob.Create(_context.TenantId, Guid.NewGuid(), LedgerType.Treasury);
        if (defect == "duplicate") jobs.Add(jobs[0]);
        _merge.Setup(repo => repo.GetByRunIdAsync(_context.RunId, It.IsAny<CancellationToken>())).ReturnsAsync(jobs);
        Assert.Equal(SectionStatus.Failed, (await Executor(13).ExecuteAsync(_context)).Status);
        _merge.Verify(repo => repo.AddRangeAsync(It.IsAny<IEnumerable<LedgerMergeJob>>(), It.IsAny<CancellationToken>()), Times.Never);
    }

    [Fact]
    public async Task ReconciliationCreatesMeasuredRecordsWithoutDebitCreditParityClaim()
    {
        List<LedgerMergeJob>? saved = null;
        _merge.Setup(repo => repo.AddRangeAsync(It.IsAny<IEnumerable<LedgerMergeJob>>(), It.IsAny<CancellationToken>()))
            .Callback<IEnumerable<LedgerMergeJob>, CancellationToken>((jobs, _) => saved = jobs.ToList()).Returns(Task.CompletedTask);
        Assert.Equal(SectionStatus.Completed, (await Executor(13).ExecuteAsync(_context)).Status);
        Assert.Equal(Enum.GetValues<LedgerType>().Length, saved!.Count);
        Assert.All(saved, job =>
        {
            using var result = JsonDocument.Parse(job.ResultJson!);
            Assert.Equal(Checksum, result.RootElement.GetProperty("checksum").GetString());
            Assert.Equal("not_applicable_one_directional_mirror", result.RootElement.GetProperty("debitCreditParity").GetString());
        });
    }

    [Theory]
    [InlineData("missing")]
    [InlineData("context")]
    [InlineData("failed")]
    [InlineData("tenant")]
    public async Task MergeRefusesIncompleteReconciliation(string defect)
    {
        var jobs = MergeJobs();
        foreach (var job in jobs) _context.LedgerMergeJobIds[job.LedgerType.ToString()] = job.Id;
        if (defect == "missing") jobs.RemoveAt(0);
        if (defect == "context") _context.LedgerMergeJobIds.Clear();
        if (defect == "failed") jobs[0].Fail("failed");
        if (defect == "tenant") jobs[0].SetTenant(Guid.NewGuid());
        _merge.Setup(repo => repo.GetByRunIdAsync(_context.RunId, It.IsAny<CancellationToken>())).ReturnsAsync(jobs);
        Assert.Equal(SectionStatus.Failed, (await Executor(14).ExecuteAsync(_context)).Status);
    }

    [Theory]
    [InlineData("partial")]
    [InlineData("failed")]
    [InlineData("checksum")]
    [InlineData("tenant")]
    [InlineData("duplicate")]
    public async Task SyncRefusesConflictingCachedSet(string defect)
    {
        var events = SyncEvents();
        if (defect == "partial") events.RemoveAt(0);
        if (defect == "failed") events[0].Fail("failed");
        if (defect == "checksum") events[0].Complete(new string('b', 64), false, null);
        if (defect == "tenant") events[0].SetTenant(Guid.NewGuid());
        if (defect == "duplicate") events[0] = events[1];
        _sync.Setup(repo => repo.GetByRunIdAsync(_context.RunId, It.IsAny<CancellationToken>())).ReturnsAsync(events);
        Assert.Equal(SectionStatus.Failed, (await Executor(15).ExecuteAsync(_context)).Status);
        _evidence.Verify(port => port.GetEvidenceAsync(It.IsAny<CancellationToken>()), Times.Once);
    }

    [Fact]
    public async Task MergeVerificationDoesNotClaimMutations()
    {
        var jobs = MergeJobs();
        foreach (var job in jobs) _context.LedgerMergeJobIds[job.LedgerType.ToString()] = job.Id;
        _merge.Setup(repo => repo.GetByRunIdAsync(_context.RunId, It.IsAny<CancellationToken>())).ReturnsAsync(jobs);
        var result = await Executor(14).ExecuteAsync(_context);
        Assert.Equal(SectionStatus.Completed, result.Status);
        Assert.Equal(0, result.EntitiesUpdated);
        using var detail = JsonDocument.Parse(result.DetailJson!);
        Assert.False(detail.RootElement.GetProperty("mergeExecuted").GetBoolean());
        _merge.Verify(repo => repo.SaveChangesAsync(It.IsAny<CancellationToken>()), Times.Never);
    }

    [Fact]
    public async Task SyncRecordsChecksumWithoutClaimingCrossNodeExecution()
    {
        var result = await Executor(15).ExecuteAsync(_context);
        Assert.Equal(SectionStatus.Completed, result.Status);
        using var detail = JsonDocument.Parse(result.DetailJson!);
        Assert.False(detail.RootElement.GetProperty("syncExecuted").GetBoolean());
        Assert.False(detail.RootElement.GetProperty("crossNodeParityConfirmed").GetBoolean());
    }

    [Theory]
    [InlineData(13)]
    [InlineData(14)]
    [InlineData(15)]
    public async Task CancellationIsNotConvertedToSuccessfulEvidence(int section)
    {
        using var cancellation = new CancellationTokenSource();
        cancellation.Cancel();
        _evidence.Setup(port => port.GetEvidenceAsync(cancellation.Token))
            .ThrowsAsync(new OperationCanceledException(cancellation.Token));
        await Assert.ThrowsAsync<OperationCanceledException>(() => Executor(section).ExecuteAsync(_context, cancellation.Token));
    }

    [Fact]
    public async Task SyncReusesCompleteMatchingSetWithoutWriting()
    {
        _sync.Setup(repo => repo.GetByRunIdAsync(_context.RunId, It.IsAny<CancellationToken>())).ReturnsAsync(SyncEvents());
        Assert.Equal(SectionStatus.Completed, (await Executor(15).ExecuteAsync(_context)).Status);
        Assert.Equal(Enum.GetValues<LedgerType>().Length, _context.LedgerSyncEventIds.Count);
        _sync.Verify(repo => repo.AddRangeAsync(It.IsAny<IEnumerable<LedgerSyncEvent>>(), It.IsAny<CancellationToken>()), Times.Never);
    }

    [Theory]
    [InlineData(false)]
    [InlineData(true)]
    public async Task ReadinessDoesNotInferParityFromCompletedRecords(bool empty)
    {
        _merge.Setup(repo => repo.GetByRunIdAsync(_context.RunId, It.IsAny<CancellationToken>()))
            .ReturnsAsync(empty ? new List<LedgerMergeJob>() : MergeJobs());
        _sync.Setup(repo => repo.GetByRunIdAsync(_context.RunId, It.IsAny<CancellationToken>()))
            .ReturnsAsync(empty ? new List<LedgerSyncEvent>() : SyncEvents());
        var accounts = new Mock<IAccountRepository>();
        accounts.Setup(repo => repo.GetByInstitutionIdAsync(It.IsAny<Guid>(), It.IsAny<CancellationToken>())).ReturnsAsync(Array.Empty<AccountRecord>());
        var vaults = new Mock<IVaultRepository>();
        vaults.Setup(repo => repo.GetByInstitutionIdAsync(It.IsAny<Guid>(), It.IsAny<CancellationToken>())).ReturnsAsync(Array.Empty<VaultRecord>());
        var corridors = new Mock<ICorridorRepository>();
        corridors.Setup(repo => repo.GetByInstitutionIdAsync(It.IsAny<Guid>(), It.IsAny<CancellationToken>())).ReturnsAsync(Array.Empty<CorridorRecord>());
        var toggles = new Mock<IToggleRepository>();
        toggles.Setup(repo => repo.GetByInstitutionIdAsync(It.IsAny<Guid>(), It.IsAny<CancellationToken>())).ReturnsAsync(Array.Empty<ToggleRecord>());
        var executor = new S17_ReadinessValidationExecutor(Mock.Of<IInstitutionRepository>(), Mock.Of<ISignatoryRepository>(),
            accounts.Object, Mock.Of<ITreasuryProfileRepository>(), vaults.Object, corridors.Object, toggles.Object,
            _merge.Object, _sync.Object, _audit.Object, NullLogger<S17_ReadinessValidationExecutor>.Instance);
        var result = await executor.ExecuteAsync(_context);
        using var detail = JsonDocument.Parse(result.DetailJson!);
        Assert.False(detail.RootElement.GetProperty("checks").GetProperty("ledger_sync_confirmed").GetBoolean());
        Assert.Equal(!empty, detail.RootElement.GetProperty("checks").GetProperty("ledger_merge_completed").GetBoolean());
    }

    private ISectionExecutor Executor(int section) => section switch
    {
        13 => new S13_LedgerReconciliationExecutor(_merge.Object, _audit.Object, _evidence.Object, NullLogger<S13_LedgerReconciliationExecutor>.Instance),
        14 => new S14_GlobalLedgerMergeExecutor(_merge.Object, _audit.Object, _evidence.Object, NullLogger<S14_GlobalLedgerMergeExecutor>.Instance),
        15 => new S15_PermanentLedgerSyncExecutor(_sync.Object, _audit.Object, _evidence.Object, NullLogger<S15_PermanentLedgerSyncExecutor>.Instance),
        _ => throw new ArgumentOutOfRangeException(nameof(section))
    };

    private List<LedgerMergeJob> MergeJobs() => Enum.GetValues<LedgerType>().Select(ledgerType =>
    {
        var job = LedgerMergeJob.Create(_context.TenantId, _context.RunId, ledgerType);
        job.Complete(0, 0, 0, 0, null);
        return job;
    }).ToList();

    private List<LedgerSyncEvent> SyncEvents() => Enum.GetValues<LedgerType>().Select(ledgerType =>
    {
        var sync = LedgerSyncEvent.Create(_context.TenantId, _context.RunId, ledgerType);
        sync.Complete(Checksum, false, null);
        return sync;
    }).ToList();
}