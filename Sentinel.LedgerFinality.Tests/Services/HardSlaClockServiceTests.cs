using FluentAssertions;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Sentinel.LedgerFinality.Data;
using Sentinel.LedgerFinality.Entities;
using Sentinel.LedgerFinality.Enums;
using Sentinel.LedgerFinality.Services;
using Xunit;
using System.Security.Cryptography;

namespace Sentinel.LedgerFinality.Tests.Services;

public class HardSlaClockServiceTests : IDisposable
{
    private readonly LedgerFinalityDbContext _dbContext;
    private readonly ILickSignatureService _lickService;
    private readonly ILedgerStateMachineService _stateMachineService;
    private readonly IRegulatorBundleService _regulatorBundleService;
    private readonly IHardSlaClockService _service;
    private readonly ILoggerFactory _loggerFactory;
    private readonly IConfiguration _configuration;

    public HardSlaClockServiceTests()
    {
        var options = new DbContextOptionsBuilder<LedgerFinalityDbContext>()
            .UseInMemoryDatabase(databaseName: $"LedgerFinality_HardSla_{new Guid(RandomNumberGenerator.GetBytes(16))}")
            .Options;

        _dbContext = new LedgerFinalityDbContext(options);
        _dbContext.Database.EnsureCreated();

        _loggerFactory = LoggerFactory.Create(builder => builder.AddConsole());
        _configuration = new ConfigurationBuilder()
            .AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["Lick:MasterSecret"] = "test-master-secret-for-unit-tests-only"
            })
            .Build();
        _lickService = new LickSignatureService(_configuration, _loggerFactory.CreateLogger<LickSignatureService>());
        _stateMachineService = new LedgerStateMachineService(
            _dbContext,
            _lickService,
            _loggerFactory.CreateLogger<LedgerStateMachineService>());
        _regulatorBundleService = new RegulatorBundleService(
            _dbContext,
            _lickService,
            _loggerFactory.CreateLogger<RegulatorBundleService>());
        _service = new HardSlaClockService(
            _dbContext,
            _lickService,
            _regulatorBundleService,
            _loggerFactory.CreateLogger<HardSlaClockService>());
    }

    public void Dispose()
    {
        _dbContext.Database.EnsureDeleted();
        _dbContext.Dispose();
        _loggerFactory.Dispose();
    }

    [Fact]
    public async Task CreateSlaEntriesForTransactionAsync_ShouldCreateEntriesForSettledTransaction()
    {
        var transaction = await CreateSettledTransaction();

        var entries = await _service.CreateSlaEntriesForTransactionAsync(transaction.Id);

        entries.Should().NotBeEmpty();
        entries.All(e => e.TransactionId == transaction.Id).Should().BeTrue();
        entries.All(e => e.IsActive).Should().BeTrue();
        entries.Should().Contain(e => e.SlaTier == "T+X");
        entries.Should().Contain(e => e.SlaTier == "T+Y");
        entries.Should().Contain(e => e.SlaTier == "T+Z");
    }

    [Fact]
    public async Task CreateSlaEntriesForTransactionAsync_ShouldThrowForUnsettledTransaction()
    {
        var transaction = await CreateTestTransaction();

        var act = async () => await _service.CreateSlaEntriesForTransactionAsync(transaction.Id);

        await act.Should().ThrowAsync<InvalidOperationException>()
            .WithMessage("*has not been settled*");
    }

    [Fact]
    public async Task CreateSlaEntriesForTransactionAsync_ShouldSetCorrectDeadlines()
    {
        var transaction = await CreateSettledTransaction();

        var entries = (await _service.CreateSlaEntriesForTransactionAsync(transaction.Id)).ToList();

        var txEntry = entries.First(e => e.SlaTier == "T+X");
        var tyEntry = entries.First(e => e.SlaTier == "T+Y");
        var tzEntry = entries.First(e => e.SlaTier == "T+Z");

        txEntry.Deadline.Should().BeBefore(tyEntry.Deadline);
        tyEntry.Deadline.Should().BeBefore(tzEntry.Deadline);
    }

    [Fact]
    public async Task GetActiveEntriesAsync_ShouldReturnOnlyActiveEntries()
    {
        var transaction = await CreateSettledTransaction();
        await _service.CreateSlaEntriesForTransactionAsync(transaction.Id);

        var activeEntries = await _service.GetActiveEntriesAsync();

        activeEntries.Should().NotBeEmpty();
        activeEntries.All(e => e.IsActive && !e.SlaMet).Should().BeTrue();
    }

    [Fact]
    public async Task GetBreachedEntriesAsync_ShouldReturnOverdueEntries()
    {
        var transaction = await CreateSettledTransaction();
        var entries = (await _service.CreateSlaEntriesForTransactionAsync(transaction.Id)).ToList();

        var entry = entries.First();
        entry.Deadline = DateTime.UtcNow.AddHours(-1);
        await _dbContext.SaveChangesAsync();

        var breached = await _service.GetBreachedEntriesAsync();

        breached.Should().ContainSingle();
        breached.First().Id.Should().Be(entry.Id);
    }

    [Fact]
    public async Task MarkSlaMetAsync_ShouldDeactivateEntry()
    {
        var transaction = await CreateSettledTransaction();
        await _service.CreateSlaEntriesForTransactionAsync(transaction.Id);

        await _service.MarkSlaMetAsync(transaction.Id, "T+X");

        var entry = await _dbContext.HardSlaClockEntries
            .FirstOrDefaultAsync(e => e.TransactionId == transaction.Id && e.SlaTier == "T+X");

        entry!.SlaMet.Should().BeTrue();
        entry.IsActive.Should().BeFalse();
        entry.SlaMetAt.Should().NotBeNull();
    }

    [Fact]
    public async Task GetEntryAsync_ShouldReturnEntryWithTransaction()
    {
        var transaction = await CreateSettledTransaction();
        var entries = (await _service.CreateSlaEntriesForTransactionAsync(transaction.Id)).ToList();

        var result = await _service.GetEntryAsync(entries.First().Id);

        result.Should().NotBeNull();
        result!.Transaction.Should().NotBeNull();
    }

    [Fact]
    public async Task ProcessBreachedEntriesAsync_ShouldExecutePreNoticeAction()
    {
        var transaction = await CreateSettledTransaction();
        var entries = (await _service.CreateSlaEntriesForTransactionAsync(transaction.Id)).ToList();

        var preNoticeEntry = entries.First(e => e.ActionType == HardSlaAction.PRE_NOTICE);
        preNoticeEntry.Deadline = DateTime.UtcNow.AddHours(-1);
        await _dbContext.SaveChangesAsync();

        await _service.ProcessBreachedEntriesAsync();

        var updated = await _dbContext.HardSlaClockEntries.FindAsync(preNoticeEntry.Id);
        updated!.DeadlineReached.Should().BeTrue();
        updated.ActionExecuted.Should().BeTrue();
        updated.NoticeContent.Should().NotBeNullOrEmpty();

        var actionLogs = await _dbContext.AutoActionLogs
            .Where(a => a.TransactionId == transaction.Id)
            .ToListAsync();
        actionLogs.Should().ContainSingle(a => a.ActionCode == "PRE-NOTICE-T+X");
    }

    [Fact]
    public async Task ProcessBreachedEntriesAsync_ShouldExecuteRegulatorBundleAction()
    {
        var transaction = await CreateSettledTransaction();
        var entries = (await _service.CreateSlaEntriesForTransactionAsync(transaction.Id)).ToList();

        var bundleEntry = entries.First(e => e.ActionType == HardSlaAction.REGULATOR_BUNDLE);
        bundleEntry.Deadline = DateTime.UtcNow.AddHours(-1);
        await _dbContext.SaveChangesAsync();

        await _service.ProcessBreachedEntriesAsync();

        var updated = await _dbContext.HardSlaClockEntries.FindAsync(bundleEntry.Id);
        updated!.ActionExecuted.Should().BeTrue();
        updated.RegulatorBundleId.Should().NotBeNull();

        var bundles = await _dbContext.RegulatorBundles
            .Where(b => b.TransactionId == transaction.Id)
            .ToListAsync();
        bundles.Should().NotBeEmpty();
    }

    [Fact]
    public async Task ProcessBreachedEntriesAsync_ShouldExecuteTreasuryRecallAction()
    {
        var transaction = await CreateSettledTransaction();
        var entries = (await _service.CreateSlaEntriesForTransactionAsync(transaction.Id)).ToList();

        var recallEntry = entries.First(e => e.ActionType == HardSlaAction.TREASURY_RECALL);
        recallEntry.Deadline = DateTime.UtcNow.AddHours(-1);
        await _dbContext.SaveChangesAsync();

        await _service.ProcessBreachedEntriesAsync();

        var updated = await _dbContext.HardSlaClockEntries.FindAsync(recallEntry.Id);
        updated!.ActionExecuted.Should().BeTrue();
        updated.TreasuryInstructionId.Should().NotBeNullOrEmpty();

        var updatedTransaction = await _dbContext.Transactions.FindAsync(transaction.Id);
        updatedTransaction!.IsFrozen.Should().BeTrue();
    }

    [Fact]
    public async Task CreateSlaEntriesForTransactionAsync_ShouldGenerateLickSignatures()
    {
        var transaction = await CreateSettledTransaction();

        var entries = await _service.CreateSlaEntriesForTransactionAsync(transaction.Id);

        entries.All(e => !string.IsNullOrEmpty(e.LickSignature)).Should().BeTrue();
    }

    [Fact]
    public async Task CreateSlaEntriesForTransactionAsync_ShouldSetTargetEntity()
    {
        var transaction = await CreateSettledTransaction();

        var entries = await _service.CreateSlaEntriesForTransactionAsync(transaction.Id);

        entries.All(e => e.TargetEntity == transaction.ReceiverBankCode).Should().BeTrue();
    }

    private async Task<LedgerFinalityTransaction> CreateTestTransaction()
    {
        return await _stateMachineService.CreateTransactionAsync(new CreateTransactionRequest
        {
            KoreId = $"KORE-{new Guid(RandomNumberGenerator.GetBytes(16)):N}",
            Uetr = new Guid(RandomNumberGenerator.GetBytes(16)).ToString(),
            AmountMinorUnits = 100000,
            Currency = "USD",
            SenderBankCode = "SENDER001",
            ReceiverBankCode = "RECEIVER001",
            Corridor = "US-EU",
            AccountType = "TREASURY",
            RailType = "SWIFT"
        });
    }

    private async Task<LedgerFinalityTransaction> CreateSettledTransaction()
    {
        var transaction = await CreateTestTransaction();
        await _stateMachineService.TransitionStateAsync(transaction.Id, LedgerState.ACKNOWLEDGED,
            new StateTransitionEvidence { EvidenceType = "ACK", TriggerEvidence = "Test" });
        return await _stateMachineService.TransitionStateAsync(transaction.Id, LedgerState.SETTLED,
            new StateTransitionEvidence { EvidenceType = "SETTLEMENT", TriggerEvidence = "Test" });
    }
}
