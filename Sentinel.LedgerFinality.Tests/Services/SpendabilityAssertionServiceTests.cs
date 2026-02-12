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

public class SpendabilityAssertionServiceTests : IDisposable
{
    private readonly LedgerFinalityDbContext _dbContext;
    private readonly ILickSignatureService _lickService;
    private readonly ILedgerStateMachineService _stateMachineService;
    private readonly ISpendabilityAssertionService _service;
    private readonly ILoggerFactory _loggerFactory;
    private readonly IConfiguration _configuration;

    public SpendabilityAssertionServiceTests()
    {
        var options = new DbContextOptionsBuilder<LedgerFinalityDbContext>()
            .UseInMemoryDatabase(databaseName: $"LedgerFinality_Spendability_{new Guid(RandomNumberGenerator.GetBytes(16))}")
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
        _service = new SpendabilityAssertionService(
            _dbContext,
            _lickService,
            _stateMachineService,
            _loggerFactory.CreateLogger<SpendabilityAssertionService>());
    }

    public void Dispose()
    {
        _dbContext.Database.EnsureDeleted();
        _dbContext.Dispose();
        _loggerFactory.Dispose();
    }

    [Fact]
    public async Task RunSpendabilityTestsAsync_ShouldCreateTestsForAvailableTransaction()
    {
        var transaction = await CreateAvailableTransaction();

        var tests = await _service.RunSpendabilityTestsAsync(transaction.Id);

        tests.Should().NotBeEmpty();
        tests.All(t => t.TransactionId == transaction.Id).Should().BeTrue();
        tests.All(t => t.Result == SpendabilityTestResult.PENDING).Should().BeTrue();
    }

    [Fact]
    public async Task RunSpendabilityTestsAsync_ShouldNotCreateTestsForNonAvailableTransaction()
    {
        var transaction = await CreateTestTransaction();

        var tests = await _service.RunSpendabilityTestsAsync(transaction.Id);

        tests.Should().BeEmpty();
    }

    [Fact]
    public async Task RunSingleTestAsync_ShouldCreateSpecificTest()
    {
        var transaction = await CreateAvailableTransaction();

        var test = await _service.RunSingleTestAsync(transaction.Id, SpendabilityTestType.MICRO_DEBIT);

        test.Should().NotBeNull();
        test.TestType.Should().Be(SpendabilityTestType.MICRO_DEBIT);
        test.Result.Should().Be(SpendabilityTestResult.PENDING);
        test.TestReferenceId.Should().StartWith("SPEND-TEST-");
    }

    [Fact]
    public async Task RecordTestResultAsync_ShouldUpdateTestWithPassedResult()
    {
        var transaction = await CreateAvailableTransaction();
        var test = await _service.RunSingleTestAsync(transaction.Id, SpendabilityTestType.MICRO_DEBIT);

        var result = await _service.RecordTestResultAsync(test.Id, new SpendabilityTestResultInput
        {
            Result = SpendabilityTestResult.PASSED,
            RawResponseJson = "{\"status\": \"success\"}"
        });

        result.Result.Should().Be(SpendabilityTestResult.PASSED);
        result.CompletedAt.Should().NotBeNull();
    }

    [Fact]
    public async Task RecordTestResultAsync_ShouldTriggerViolationOnRequiredTestFailure()
    {
        var transaction = await CreateAvailableTransaction();
        var test = await _service.RunSingleTestAsync(transaction.Id, SpendabilityTestType.MICRO_DEBIT);

        var result = await _service.RecordTestResultAsync(test.Id, new SpendabilityTestResultInput
        {
            Result = SpendabilityTestResult.FAILED,
            FailureReason = "Insufficient funds",
            FailureCode = "INSUF_FUNDS"
        });

        result.Result.Should().Be(SpendabilityTestResult.FAILED);
        result.HasTriggeredViolation.Should().BeTrue();

        var violations = await _dbContext.ViolationEvents
            .Where(v => v.TransactionId == transaction.Id)
            .ToListAsync();
        violations.Should().ContainSingle(v => v.ViolationType == LedgerViolationType.SPENDABILITY_WITHHELD);
    }

    [Fact]
    public async Task GetTestsForTransactionAsync_ShouldReturnAllTests()
    {
        var transaction = await CreateAvailableTransaction();
        await _service.RunSingleTestAsync(transaction.Id, SpendabilityTestType.MICRO_DEBIT);
        await _service.RunSingleTestAsync(transaction.Id, SpendabilityTestType.INTERNAL_TRANSFER);

        var tests = await _service.GetTestsForTransactionAsync(transaction.Id);

        tests.Should().HaveCount(2);
    }

    [Fact]
    public async Task AreAllRequiredTestsPassedAsync_ShouldReturnFalseWhenTestsPending()
    {
        var transaction = await CreateAvailableTransaction();
        await _service.RunSingleTestAsync(transaction.Id, SpendabilityTestType.MICRO_DEBIT);

        var allPassed = await _service.AreAllRequiredTestsPassedAsync(transaction.Id);

        allPassed.Should().BeFalse();
    }

    [Fact]
    public async Task ProcessPendingTestsAsync_ShouldTimeoutOverdueTests()
    {
        var transaction = await CreateAvailableTransaction();
        var test = await _service.RunSingleTestAsync(transaction.Id, SpendabilityTestType.MICRO_DEBIT);

        test.TimeoutDeadline = DateTime.UtcNow.AddHours(-1);
        await _dbContext.SaveChangesAsync();

        await _service.ProcessPendingTestsAsync();

        var updated = await _dbContext.SpendabilityTests.FindAsync(test.Id);
        updated!.Result.Should().Be(SpendabilityTestResult.TIMEOUT);
        updated.CompletedAt.Should().NotBeNull();
    }

    [Fact]
    public async Task RecordTestResultAsync_ShouldUpdateLickSignature()
    {
        var transaction = await CreateAvailableTransaction();
        var test = await _service.RunSingleTestAsync(transaction.Id, SpendabilityTestType.MICRO_DEBIT);
        var originalSignature = test.LickSignature;

        var result = await _service.RecordTestResultAsync(test.Id, new SpendabilityTestResultInput
        {
            Result = SpendabilityTestResult.PASSED
        });

        result.LickSignature.Should().NotBe(originalSignature);
    }

    [Fact]
    public async Task RunSingleTestAsync_ShouldSetTimeoutDeadline()
    {
        var transaction = await CreateAvailableTransaction();

        var test = await _service.RunSingleTestAsync(transaction.Id, SpendabilityTestType.MICRO_DEBIT);

        test.TimeoutDeadline.Should().BeAfter(DateTime.UtcNow);
    }

    [Fact]
    public async Task RecordTestResultAsync_ShouldStoreRawResponse()
    {
        var transaction = await CreateAvailableTransaction();
        var test = await _service.RunSingleTestAsync(transaction.Id, SpendabilityTestType.MICRO_DEBIT);
        var rawResponse = "{\"status\": \"success\", \"amount\": 1}";

        var result = await _service.RecordTestResultAsync(test.Id, new SpendabilityTestResultInput
        {
            Result = SpendabilityTestResult.PASSED,
            RawResponseJson = rawResponse
        });

        result.RawResponseJson.Should().Be(rawResponse);
    }

    [Fact]
    public async Task RecordTestResultAsync_ShouldStoreFailureDetails()
    {
        var transaction = await CreateAvailableTransaction();
        var test = await _service.RunSingleTestAsync(transaction.Id, SpendabilityTestType.MICRO_DEBIT);

        var result = await _service.RecordTestResultAsync(test.Id, new SpendabilityTestResultInput
        {
            Result = SpendabilityTestResult.FAILED,
            FailureReason = "Account blocked",
            FailureCode = "ACCT_BLOCKED"
        });

        result.FailureReason.Should().Be("Account blocked");
        result.FailureCode.Should().Be("ACCT_BLOCKED");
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

    private async Task<LedgerFinalityTransaction> CreateAvailableTransaction()
    {
        var transaction = await CreateTestTransaction();
        await _stateMachineService.TransitionStateAsync(transaction.Id, LedgerState.ACKNOWLEDGED,
            new StateTransitionEvidence { EvidenceType = "ACK", TriggerEvidence = "Test" });
        await _stateMachineService.TransitionStateAsync(transaction.Id, LedgerState.SETTLED,
            new StateTransitionEvidence { EvidenceType = "SETTLEMENT", TriggerEvidence = "Test" });
        await _stateMachineService.TransitionStateAsync(transaction.Id, LedgerState.POSTED,
            new StateTransitionEvidence { EvidenceType = "POSTING", TriggerEvidence = "Test" });
        return await _stateMachineService.TransitionStateAsync(transaction.Id, LedgerState.AVAILABLE,
            new StateTransitionEvidence { EvidenceType = "AVAILABILITY", TriggerEvidence = "Test" });
    }
}
