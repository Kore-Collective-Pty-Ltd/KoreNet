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

public class SentinelAutoExecutionServiceTests : IDisposable
{
    private readonly LedgerFinalityDbContext _dbContext;
    private readonly ILickSignatureService _lickService;
    private readonly ILedgerStateMachineService _stateMachineService;
    private readonly IRegulatorBundleService _regulatorBundleService;
    private readonly IPatternCorrelationService _patternCorrelationService;
    private readonly ISentinelAutoExecutionService _service;
    private readonly ILoggerFactory _loggerFactory;
    private readonly IConfiguration _configuration;

    public SentinelAutoExecutionServiceTests()
    {
        var options = new DbContextOptionsBuilder<LedgerFinalityDbContext>()
            .UseInMemoryDatabase(databaseName: $"LedgerFinality_Sentinel_{new Guid(RandomNumberGenerator.GetBytes(16))}")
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
        _patternCorrelationService = new PatternCorrelationService(
            _dbContext,
            _lickService,
            _loggerFactory.CreateLogger<PatternCorrelationService>());
        _service = new SentinelAutoExecutionService(
            _dbContext,
            _lickService,
            _regulatorBundleService,
            _patternCorrelationService,
            _loggerFactory.CreateLogger<SentinelAutoExecutionService>());
    }

    public void Dispose()
    {
        _dbContext.Database.EnsureDeleted();
        _dbContext.Dispose();
        _loggerFactory.Dispose();
    }

    [Fact]
    public async Task ProcessViolationAsync_ShouldProcessViolation()
    {
        var transaction = await CreateSettledTransaction();
        var violation = await CreateViolation(transaction.Id);

        await _service.ProcessViolationAsync(violation.Id);

        var actions = await _service.GetActionLogsAsync(transaction.Id);
        actions.Should().NotBeEmpty();
    }

    [Fact]
    public async Task ProcessViolationAsync_ShouldMarkViolationAsProcessed()
    {
        var transaction = await CreateSettledTransaction();
        var violation = await CreateViolation(transaction.Id);

        await _service.ProcessViolationAsync(violation.Id);

        var updated = await _dbContext.ViolationEvents.FindAsync(violation.Id);
        updated!.HasTriggeredAutoEscalation.Should().BeTrue();
    }

    [Fact]
    public async Task ProcessAllPendingViolationsAsync_ShouldProcessAllPending()
    {
        var transaction1 = await CreateSettledTransaction();
        var transaction2 = await CreateSettledTransaction();
        await CreateViolation(transaction1.Id);
        await CreateViolation(transaction2.Id);

        await _service.ProcessAllPendingViolationsAsync();

        var actions1 = await _service.GetActionLogsAsync(transaction1.Id);
        var actions2 = await _service.GetActionLogsAsync(transaction2.Id);
        actions1.Should().NotBeEmpty();
        actions2.Should().NotBeEmpty();
    }

    [Fact]
    public async Task ExecuteActionAsync_ShouldCreateActionLog()
    {
        var transaction = await CreateSettledTransaction();

        var actionLog = await _service.ExecuteActionAsync(
            transaction.Id,
            SentinelAutoAction.LOG_AUDIT_TRAIL,
            "TEST");

        actionLog.Should().NotBeNull();
        actionLog.TransactionId.Should().Be(transaction.Id);
        actionLog.ActionType.Should().Be(SentinelAutoAction.LOG_AUDIT_TRAIL);
    }

    [Fact]
    public async Task ExecuteActionAsync_ShouldMarkAsIrreversible()
    {
        var transaction = await CreateSettledTransaction();

        var actionLog = await _service.ExecuteActionAsync(
            transaction.Id,
            SentinelAutoAction.DISPATCH_BANK_NOTICE,
            "TEST");

        actionLog.IsIrreversible.Should().BeTrue();
    }

    [Fact]
    public async Task ExecuteActionAsync_ShouldGenerateLickSignature()
    {
        var transaction = await CreateSettledTransaction();

        var actionLog = await _service.ExecuteActionAsync(
            transaction.Id,
            SentinelAutoAction.NOTIFY_SENTINEL_OPERATOR,
            "TEST");

        actionLog.LickSignature.Should().NotBeNullOrEmpty();
    }

    [Fact]
    public async Task ExecuteActionAsync_ShouldSetCompletedAt()
    {
        var transaction = await CreateSettledTransaction();

        var actionLog = await _service.ExecuteActionAsync(
            transaction.Id,
            SentinelAutoAction.LOG_AUDIT_TRAIL,
            "TEST");

        actionLog.CompletedAt.Should().NotBeNull();
    }

    [Fact]
    public async Task GetActionLogsAsync_ShouldReturnActionsForTransaction()
    {
        var transaction = await CreateSettledTransaction();
        await _service.ExecuteActionAsync(transaction.Id, SentinelAutoAction.LOG_AUDIT_TRAIL, "TEST");
        await _service.ExecuteActionAsync(transaction.Id, SentinelAutoAction.NOTIFY_SENTINEL_OPERATOR, "TEST");

        var logs = await _service.GetActionLogsAsync(transaction.Id);

        logs.Should().HaveCount(2);
    }

    [Fact]
    public async Task GetRecentActionsAsync_ShouldReturnRecentActions()
    {
        var transaction = await CreateSettledTransaction();
        await _service.ExecuteActionAsync(transaction.Id, SentinelAutoAction.LOG_AUDIT_TRAIL, "TEST");

        var recent = await _service.GetRecentActionsAsync(10);

        recent.Should().NotBeEmpty();
    }

    [Fact]
    public async Task ExecuteActionAsync_ShouldThrowForNonExistentTransaction()
    {
        var nonExistentId = new Guid(RandomNumberGenerator.GetBytes(16));

        var act = async () => await _service.ExecuteActionAsync(
            nonExistentId,
            SentinelAutoAction.LOG_AUDIT_TRAIL,
            "TEST");

        await act.Should().ThrowAsync<ArgumentException>();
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

    private async Task<LedgerViolationEvent> CreateViolation(
        Guid transactionId,
        bool autoEscalationTriggered = false)
    {
        var violation = new LedgerViolationEvent
        {
            TransactionId = transactionId,
            ViolationType = LedgerViolationType.SETTLED_TO_POSTED_SLA_BREACH,
            ViolationCode = "SLA-BREACH-TEST",
            Description = "Test violation for SLA breach",
            Severity = 4,
            ResponsibleBankCode = "RECEIVER001",
            HasTriggeredAutoEscalation = autoEscalationTriggered,
            RecordHash = new Guid(RandomNumberGenerator.GetBytes(16)).ToString()
        };

        _dbContext.ViolationEvents.Add(violation);
        await _dbContext.SaveChangesAsync();

        return violation;
    }
}
