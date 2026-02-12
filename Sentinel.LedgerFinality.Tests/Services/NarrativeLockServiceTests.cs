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

public class NarrativeLockServiceTests : IDisposable
{
    private readonly LedgerFinalityDbContext _dbContext;
    private readonly ILickSignatureService _lickService;
    private readonly ILedgerStateMachineService _stateMachineService;
    private readonly INarrativeLockService _service;
    private readonly ILoggerFactory _loggerFactory;
    private readonly IConfiguration _configuration;

    public NarrativeLockServiceTests()
    {
        var options = new DbContextOptionsBuilder<LedgerFinalityDbContext>()
            .UseInMemoryDatabase(databaseName: $"LedgerFinality_Narrative_{new Guid(RandomNumberGenerator.GetBytes(16))}")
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
        _service = new NarrativeLockService(
            _dbContext,
            _lickService,
            _loggerFactory.CreateLogger<NarrativeLockService>());
    }

    public void Dispose()
    {
        _dbContext.Database.EnsureDeleted();
        _dbContext.Dispose();
        _loggerFactory.Dispose();
    }

    [Fact]
    public async Task RecordNarrativeAsync_ShouldCreateFirstNarrativeAsLocked()
    {
        var transaction = await CreateTestTransaction();

        var narrative = await _service.RecordNarrativeAsync(
            transaction.Id,
            new NarrativeInput
            {
                BankCode = "BANK001",
                NarrativeText = "Funds have been posted and are available",
                NarrativeSource = "EMAIL"
            });

        narrative.Should().NotBeNull();
        narrative.TransactionId.Should().Be(transaction.Id);
        narrative.BankCode.Should().Be("BANK001");
        narrative.IsFirstNarrative.Should().BeTrue();
        narrative.Status.Should().Be(NarrativeLockStatus.LOCKED);
        narrative.SequenceNumber.Should().Be(1);
        narrative.NarrativeHash.Should().NotBeNullOrEmpty();
    }

    [Fact]
    public async Task RecordNarrativeAsync_ShouldDetectDriftOnContradictoryNarrative()
    {
        var transaction = await CreateTestTransaction();

        await _service.RecordNarrativeAsync(transaction.Id, new NarrativeInput
        {
            BankCode = "BANK001",
            NarrativeText = "Funds have been posted and are available for withdrawal",
            NarrativeSource = "EMAIL"
        });

        var secondNarrative = await _service.RecordNarrativeAsync(transaction.Id, new NarrativeInput
        {
            BankCode = "BANK001",
            NarrativeText = "Funds are not posted and unavailable due to compliance hold",
            NarrativeSource = "PHONE"
        });

        secondNarrative.IsFirstNarrative.Should().BeFalse();
        secondNarrative.SequenceNumber.Should().Be(2);
        secondNarrative.DriftDetected.Should().BeTrue();
        secondNarrative.DriftScore.Should().BeGreaterThan(30);
    }

    [Fact]
    public async Task RecordNarrativeAsync_ShouldTriggerCredibilityBreachWithoutDeltaExplanation()
    {
        var transaction = await CreateTestTransaction();

        await _service.RecordNarrativeAsync(transaction.Id, new NarrativeInput
        {
            BankCode = "BANK001",
            NarrativeText = "Transaction completed successfully and funds are credited",
            NarrativeSource = "EMAIL"
        });

        var secondNarrative = await _service.RecordNarrativeAsync(transaction.Id, new NarrativeInput
        {
            BankCode = "BANK001",
            NarrativeText = "Transaction failed and funds were rejected by the system",
            NarrativeSource = "PHONE"
        });

        secondNarrative.CredibilityBreachTriggered.Should().BeTrue();
        secondNarrative.Status.Should().Be(NarrativeLockStatus.CREDIBILITY_BREACH);

        var violations = await _dbContext.ViolationEvents
            .Where(v => v.TransactionId == transaction.Id)
            .ToListAsync();
        violations.Should().ContainSingle(v => v.ViolationType == LedgerViolationType.NARRATIVE_DRIFT);
    }

    [Fact]
    public async Task RecordNarrativeAsync_ShouldNotTriggerBreachWithDeltaExplanation()
    {
        var transaction = await CreateTestTransaction();

        await _service.RecordNarrativeAsync(transaction.Id, new NarrativeInput
        {
            BankCode = "BANK001",
            NarrativeText = "Funds have been posted and are available",
            NarrativeSource = "EMAIL"
        });

        var secondNarrative = await _service.RecordNarrativeAsync(transaction.Id, new NarrativeInput
        {
            BankCode = "BANK001",
            NarrativeText = "Funds are not posted due to compliance review",
            NarrativeSource = "PHONE",
            DeltaExplanation = "Initial posting was reversed due to AML compliance flag"
        });

        secondNarrative.DriftDetected.Should().BeTrue();
        secondNarrative.CredibilityBreachTriggered.Should().BeFalse();
        secondNarrative.Status.Should().Be(NarrativeLockStatus.DRIFT_DETECTED);
    }

    [Fact]
    public async Task RecordNarrativeAsync_ShouldAllowConsistentNarratives()
    {
        var transaction = await CreateTestTransaction();

        await _service.RecordNarrativeAsync(transaction.Id, new NarrativeInput
        {
            BankCode = "BANK001",
            NarrativeText = "Funds have been posted and are available",
            NarrativeSource = "EMAIL"
        });

        var secondNarrative = await _service.RecordNarrativeAsync(transaction.Id, new NarrativeInput
        {
            BankCode = "BANK001",
            NarrativeText = "Funds have been posted and are now available for use",
            NarrativeSource = "PHONE"
        });

        secondNarrative.DriftDetected.Should().BeFalse();
        secondNarrative.Status.Should().Be(NarrativeLockStatus.AWAITING);
    }

    [Fact]
    public async Task GetFirstNarrativeAsync_ShouldReturnFirstNarrativeForBank()
    {
        var transaction = await CreateTestTransaction();

        var first = await _service.RecordNarrativeAsync(transaction.Id, new NarrativeInput
        {
            BankCode = "BANK001",
            NarrativeText = "First narrative",
            NarrativeSource = "EMAIL"
        });

        await _service.RecordNarrativeAsync(transaction.Id, new NarrativeInput
        {
            BankCode = "BANK001",
            NarrativeText = "Second narrative",
            NarrativeSource = "PHONE"
        });

        var result = await _service.GetFirstNarrativeAsync(transaction.Id, "BANK001");

        result.Should().NotBeNull();
        result!.Id.Should().Be(first.Id);
        result.IsFirstNarrative.Should().BeTrue();
    }

    [Fact]
    public async Task GetNarrativeHistoryAsync_ShouldReturnAllNarrativesInOrder()
    {
        var transaction = await CreateTestTransaction();

        await _service.RecordNarrativeAsync(transaction.Id, new NarrativeInput
        {
            BankCode = "BANK001",
            NarrativeText = "First",
            NarrativeSource = "EMAIL"
        });

        await _service.RecordNarrativeAsync(transaction.Id, new NarrativeInput
        {
            BankCode = "BANK001",
            NarrativeText = "Second",
            NarrativeSource = "PHONE"
        });

        await _service.RecordNarrativeAsync(transaction.Id, new NarrativeInput
        {
            BankCode = "BANK002",
            NarrativeText = "Different bank",
            NarrativeSource = "API"
        });

        var history = await _service.GetNarrativeHistoryAsync(transaction.Id);

        history.Should().HaveCount(3);
    }

    [Fact]
    public async Task DetectDriftAsync_ShouldReturnTrueForContradictoryNarrative()
    {
        var transaction = await CreateTestTransaction();

        await _service.RecordNarrativeAsync(transaction.Id, new NarrativeInput
        {
            BankCode = "BANK001",
            NarrativeText = "Funds posted and available",
            NarrativeSource = "EMAIL"
        });

        var hasDrift = await _service.DetectDriftAsync(
            transaction.Id,
            "BANK001",
            "Funds not posted and unavailable");

        hasDrift.Should().BeTrue();
    }

    [Fact]
    public async Task DetectDriftAsync_ShouldReturnFalseForConsistentNarrative()
    {
        var transaction = await CreateTestTransaction();

        await _service.RecordNarrativeAsync(transaction.Id, new NarrativeInput
        {
            BankCode = "BANK001",
            NarrativeText = "Funds posted and available",
            NarrativeSource = "EMAIL"
        });

        var hasDrift = await _service.DetectDriftAsync(
            transaction.Id,
            "BANK001",
            "Funds have been posted and are available");

        hasDrift.Should().BeFalse();
    }

    [Fact]
    public async Task CalculateDriftScoreAsync_ShouldReturnHighScoreForContradictions()
    {
        var score = await _service.CalculateDriftScoreAsync(
            "Funds have been posted and are available",
            "Funds are not posted and unavailable");

        score.Should().BeGreaterThan(30);
    }

    [Fact]
    public async Task CalculateDriftScoreAsync_ShouldReturnLowScoreForSimilarText()
    {
        var score = await _service.CalculateDriftScoreAsync(
            "Funds have been posted and are available",
            "Funds have been posted and are now available");

        score.Should().BeLessThanOrEqualTo(30);
    }

    [Fact]
    public async Task RecordNarrativeAsync_ShouldTrackPriorNarrativeHash()
    {
        var transaction = await CreateTestTransaction();

        var first = await _service.RecordNarrativeAsync(transaction.Id, new NarrativeInput
        {
            BankCode = "BANK001",
            NarrativeText = "First narrative",
            NarrativeSource = "EMAIL"
        });

        var second = await _service.RecordNarrativeAsync(transaction.Id, new NarrativeInput
        {
            BankCode = "BANK001",
            NarrativeText = "Second narrative",
            NarrativeSource = "PHONE"
        });

        second.PriorNarrativeHash.Should().Be(first.NarrativeHash);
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
}
