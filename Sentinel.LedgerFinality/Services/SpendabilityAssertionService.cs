using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Sentinel.LedgerFinality.Data;
using Sentinel.LedgerFinality.Entities;
using Sentinel.LedgerFinality.Enums;
using Sentinel.LedgerFinality.Models;

namespace Sentinel.LedgerFinality.Services;

/// <summary>
/// Phase 7: Spendability Assertion Service
/// Posting is meaningless without movement. This service automatically tests if funds are actually spendable.
/// Failure raises SPENDABILITY_WITHHELD_EXCEPTION, treated equal to non-posting.
/// </summary>
public interface ISpendabilityAssertionService
{
    Task<IEnumerable<SpendabilityTest>> RunSpendabilityTestsAsync(Guid transactionId);
    Task<SpendabilityTest> RunSingleTestAsync(Guid transactionId, SpendabilityTestType testType);
    Task<SpendabilityTest> RecordTestResultAsync(Guid testId, SpendabilityTestResultInput result);
    Task<IEnumerable<SpendabilityTest>> GetTestsForTransactionAsync(Guid transactionId);
    Task<bool> AreAllRequiredTestsPassedAsync(Guid transactionId);
    Task ProcessPendingTestsAsync();
}

public class SpendabilityAssertionService : ISpendabilityAssertionService
{
    private readonly LedgerFinalityDbContext _dbContext;
    private readonly ILickSignatureService _lickService;
    private readonly ILedgerStateMachineService _stateMachineService;
    private readonly ILogger<SpendabilityAssertionService> _logger;

    public SpendabilityAssertionService(
        LedgerFinalityDbContext dbContext,
        ILickSignatureService lickService,
        ILedgerStateMachineService stateMachineService,
        ILogger<SpendabilityAssertionService> logger)
    {
        _dbContext = dbContext;
        _lickService = lickService;
        _stateMachineService = stateMachineService;
        _logger = logger;
    }

    public async Task<IEnumerable<SpendabilityTest>> RunSpendabilityTestsAsync(Guid transactionId)
    {
        var transaction = await _dbContext.Transactions.FindAsync(transactionId);
        if (transaction == null)
        {
            throw new ArgumentException($"Transaction {transactionId} not found");
        }

        // Only run spendability tests if transaction is in AVAILABLE state
        if (transaction.CurrentState != LedgerState.AVAILABLE)
        {
            _logger.LogWarning(
                "Cannot run spendability tests for transaction {TransactionId} in state {State}. Expected AVAILABLE.",
                transactionId, transaction.CurrentState);
            return Enumerable.Empty<SpendabilityTest>(); // Production: empty enumerable return
        }

        var tests = new List<SpendabilityTest>();

        // Run all configured tests in priority order
        foreach (var testConfig in SpendabilityTestConfiguration.Tests.Values.OrderBy(t => t.Priority))
        {
            var test = await CreateTestAsync(transaction, testConfig);
            tests.Add(test);
        }

        await _dbContext.SaveChangesAsync();

        _logger.LogInformation(
            "Created {Count} spendability tests for transaction {TransactionId}",
            tests.Count, transactionId);

        return tests;
    }

    public async Task<SpendabilityTest> RunSingleTestAsync(Guid transactionId, SpendabilityTestType testType)
    {
        var transaction = await _dbContext.Transactions.FindAsync(transactionId);
        if (transaction == null)
        {
            throw new ArgumentException($"Transaction {transactionId} not found");
        }

        if (!SpendabilityTestConfiguration.Tests.TryGetValue(testType, out var testConfig))
        {
            throw new ArgumentException($"Unknown test type: {testType}");
        }

        var test = await CreateTestAsync(transaction, testConfig);
        await _dbContext.SaveChangesAsync();

        return test;
    }

    public async Task<SpendabilityTest> RecordTestResultAsync(Guid testId, SpendabilityTestResultInput result)
    {
        var test = await _dbContext.SpendabilityTests
            .Include(t => t.Transaction)
            .FirstOrDefaultAsync(t => t.Id == testId);

        if (test == null)
        {
            throw new ArgumentException($"Test {testId} not found");
        }

        test.Result = result.Result;
        test.CompletedAt = DateTime.UtcNow;
        test.FailureReason = result.FailureReason;
        test.FailureCode = result.FailureCode;
        test.RawResponseJson = result.RawResponseJson;
        test.UpdatedAt = DateTime.UtcNow;

        // Update LICK signature
        test.LickSignature = await _lickService.GenerateSignatureAsync(
            $"{test.Id}|{test.Result}|{test.CompletedAt:O}");
        test.RecordHash = ComputeHash($"{test.Id}|{test.Result}|{test.CompletedAt:O}");

        // Handle test failure
        if (result.Result == SpendabilityTestResult.FAILED || result.Result == SpendabilityTestResult.TIMEOUT)
        {
            await HandleTestFailureAsync(test);
        }
        else if (result.Result == SpendabilityTestResult.PASSED)
        {
            await HandleTestSuccessAsync(test);
        }

        await _dbContext.SaveChangesAsync();

        _logger.LogInformation(
            "Recorded test result for test {TestId}: {Result}",
            testId, result.Result);

        return test;
    }

    public async Task<IEnumerable<SpendabilityTest>> GetTestsForTransactionAsync(Guid transactionId)
    {
        return await _dbContext.SpendabilityTests
            .Where(t => t.TransactionId == transactionId)
            .OrderBy(t => t.InitiatedAt)
            .ToListAsync();
    }

    public async Task<bool> AreAllRequiredTestsPassedAsync(Guid transactionId)
    {
        var tests = await GetTestsForTransactionAsync(transactionId);
        
        foreach (var testConfig in SpendabilityTestConfiguration.Tests.Values.Where(t => t.IsRequired))
        {
            var test = tests.FirstOrDefault(t => t.TestType == testConfig.TestType);
            if (test == null || test.Result != SpendabilityTestResult.PASSED)
            {
                return false;
            }
        }

        return true;
    }

    public async Task ProcessPendingTestsAsync()
    {
        var now = DateTime.UtcNow;
        var pendingTests = await _dbContext.SpendabilityTests
            .Where(t => t.Result == SpendabilityTestResult.PENDING && t.TimeoutDeadline < now)
            .Include(t => t.Transaction)
            .ToListAsync();

        foreach (var test in pendingTests)
        {
            _logger.LogWarning(
                "Spendability test {TestId} timed out for transaction {TransactionId}",
                test.Id, test.TransactionId);

            test.Result = SpendabilityTestResult.TIMEOUT;
            test.CompletedAt = DateTime.UtcNow;
            test.FailureReason = "Test timed out without response";
            test.UpdatedAt = DateTime.UtcNow;

            await HandleTestFailureAsync(test);
        }

        await _dbContext.SaveChangesAsync();
    }

    private async Task<SpendabilityTest> CreateTestAsync(LedgerFinalityTransaction transaction, SpendabilityTestConfig config)
    {
        var test = new SpendabilityTest
        {
            TransactionId = transaction.Id,
            TestType = config.TestType,
            Result = SpendabilityTestResult.PENDING,
            TestAmountMinorUnits = config.TestAmountMinorUnits,
            TestCurrency = transaction.Currency,
            TimeoutDeadline = DateTime.UtcNow.AddMinutes(config.TimeoutMinutes),
            TestReferenceId = $"SPEND-TEST-{transaction.KoreId}-{config.TestType}-{DateTime.UtcNow:yyyyMMddHHmmss}"
        };

        test.LickSignature = await _lickService.GenerateSignatureAsync(
            $"{test.Id}|{test.TestType}|{test.InitiatedAt:O}");

        _dbContext.SpendabilityTests.Add(test);

        _logger.LogInformation(
            "Created spendability test {TestType} for transaction {TransactionId}. Reference: {Reference}",
            config.TestType, transaction.Id, test.TestReferenceId);

        return test;
    }

    private async Task HandleTestFailureAsync(SpendabilityTest test)
    {
        var testConfig = SpendabilityTestConfiguration.Tests.GetValueOrDefault(test.TestType);
        
        // Only trigger violation for required tests
        if (testConfig?.IsRequired != true)
        {
            return;
        }

        test.HasTriggeredViolation = true;
        test.ViolationTriggeredAt = DateTime.UtcNow;

        // Record SPENDABILITY_WITHHELD_EXCEPTION
        var violation = new LedgerViolationEvent
        {
            TransactionId = test.TransactionId,
            ViolationType = LedgerViolationType.SPENDABILITY_WITHHELD,
            ViolationCode = "SPENDABILITY-WITHHELD",
            Description = $"Spendability test {test.TestType} failed: {test.FailureReason ?? "Unknown reason"}. " +
                         $"Funds marked as AVAILABLE but not actually spendable. This is treated equal to non-posting.",
            Severity = 5,
            ResponsibleBankCode = test.Transaction?.ReceiverBankCode,
            HasTriggeredAutoEscalation = true,
            AutoEscalationTriggeredAt = DateTime.UtcNow,
            EscalationTierAtViolation = test.Transaction?.EscalationTier ?? 0,
            EvidenceJson = JsonSerializer.Serialize(new
            {
                TestId = test.Id,
                TestType = test.TestType.ToString(),
                TestReferenceId = test.TestReferenceId,
                FailureReason = test.FailureReason,
                FailureCode = test.FailureCode,
                TestAmount = test.TestAmountMinorUnits,
                TestCurrency = test.TestCurrency
            }),
            RecordHash = ComputeHash($"{test.TransactionId}|SPENDABILITY-WITHHELD|{DateTime.UtcNow:O}")
        };

        violation.LickSignature = await _lickService.GenerateSignatureAsync(
            $"{violation.Id}|{violation.ViolationCode}|{violation.DetectedAt:O}");

        _dbContext.ViolationEvents.Add(violation);

        // Update transaction violation status
        if (test.Transaction != null)
        {
            test.Transaction.IsInViolation = true;
            test.Transaction.ViolationType = LedgerViolationType.SPENDABILITY_WITHHELD;
            test.Transaction.ViolationDetectedAt = DateTime.UtcNow;
        }

        _logger.LogWarning(
            "SPENDABILITY_WITHHELD_EXCEPTION raised for transaction {TransactionId}. Test: {TestType}",
            test.TransactionId, test.TestType);
    }

    private async Task HandleTestSuccessAsync(SpendabilityTest test)
    {
        // Check if all required tests are now passed
        var allPassed = await AreAllRequiredTestsPassedAsync(test.TransactionId);

        if (allPassed && test.Transaction != null)
        {
            // All required tests passed - transition to SPENDABLE
            if (test.Transaction.CurrentState == LedgerState.AVAILABLE)
            {
                try
                {
                    await _stateMachineService.TransitionStateAsync(
                        test.TransactionId,
                        LedgerState.SPENDABLE,
                        new StateTransitionEvidence
                        {
                            EvidenceType = "SPENDABILITY_TESTS_PASSED",
                            TriggerEvidence = $"All required spendability tests passed. Last test: {test.TestType}"
                        });

                    _logger.LogInformation(
                        "Transaction {TransactionId} transitioned to SPENDABLE after all spendability tests passed",
                        test.TransactionId);
                }
                catch (LedgerStateMismatchException ex)
                {
                    _logger.LogError(ex, "Failed to transition transaction {TransactionId} to SPENDABLE", test.TransactionId);
                }
            }
        }
    }

    private static string ComputeHash(string data)
    {
        var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(data));
        return Convert.ToHexString(bytes).ToLowerInvariant();
    }
}

public class SpendabilityTestResultInput
{
    public SpendabilityTestResult Result { get; set; }
    public string? FailureReason { get; set; }
    public string? FailureCode { get; set; }
    public string? RawResponseJson { get; set; }
}
