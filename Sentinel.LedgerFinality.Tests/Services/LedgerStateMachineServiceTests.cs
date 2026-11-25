using FluentAssertions;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Sentinel.LedgerFinality.Data;
using Sentinel.LedgerFinality.Enums;
using Sentinel.LedgerFinality.Services;
using Xunit;
using System.Security.Cryptography;

namespace Sentinel.LedgerFinality.Tests.Services;

public class LedgerStateMachineServiceTests : IDisposable
{
    private readonly LedgerFinalityDbContext _dbContext;
    private readonly ILickSignatureService _lickService;
    private readonly ILedgerStateMachineService _service;
    private readonly ILoggerFactory _loggerFactory;
    private readonly IConfiguration _configuration;

    public LedgerStateMachineServiceTests()
    {
        var options = new DbContextOptionsBuilder<LedgerFinalityDbContext>()
            .UseInMemoryDatabase(databaseName: $"LedgerFinality_StateMachine_{Guid.NewGuid()}")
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
        _service = new LedgerStateMachineService(
            _dbContext,
            _lickService,
            _loggerFactory.CreateLogger<LedgerStateMachineService>());
    }

    public void Dispose()
    {
        _dbContext.Database.EnsureDeleted();
        _dbContext.Dispose();
        _loggerFactory.Dispose();
    }

    [Fact]
    public async Task CreateTransactionAsync_ShouldCreateTransactionInInitiatedState()
    {
        var request = new CreateTransactionRequest
        {
            KoreId = $"KORE-{Guid.NewGuid():N}",
            Uetr = Guid.NewGuid().ToString(),
            AmountMinorUnits = 100000,
            Currency = "USD",
            SenderBankCode = "SENDER001",
            ReceiverBankCode = "RECEIVER001",
            Corridor = "US-EU",
            AccountType = "TREASURY",
            RailType = "SWIFT"
        };

        var transaction = await _service.CreateTransactionAsync(request);

        transaction.Should().NotBeNull();
        transaction.Id.Should().NotBeEmpty();
        transaction.KoreId.Should().Be(request.KoreId);
        transaction.CurrentState.Should().Be(LedgerState.INITIATED);
        transaction.LickSignature.Should().NotBeNullOrEmpty();
        transaction.StateTransitions.Should().HaveCount(1);
        transaction.StateTransitions.First().ToState.Should().Be(LedgerState.INITIATED);
    }

    [Fact]
    public async Task TransitionStateAsync_ShouldTransitionFromInitiatedToAcknowledged()
    {
        var transaction = await CreateTestTransaction();

        var result = await _service.TransitionStateAsync(
            transaction.Id,
            LedgerState.ACKNOWLEDGED,
            new StateTransitionEvidence
            {
                EvidenceType = "BANK_ACK",
                TriggerEvidence = "Bank acknowledged receipt"
            });

        result.CurrentState.Should().Be(LedgerState.ACKNOWLEDGED);
        result.PreviousState.Should().Be(LedgerState.INITIATED);
        result.AcknowledgedAt.Should().NotBeNull();
        result.StateTransitions.Should().HaveCount(2);
    }

    [Fact]
    public async Task TransitionStateAsync_ShouldTransitionThroughFullHappyPath()
    {
        var transaction = await CreateTestTransaction();

        await _service.TransitionStateAsync(transaction.Id, LedgerState.ACKNOWLEDGED,
            new StateTransitionEvidence { EvidenceType = "BANK_ACK", TriggerEvidence = "Acknowledged" });

        await _service.TransitionStateAsync(transaction.Id, LedgerState.SETTLED,
            new StateTransitionEvidence { EvidenceType = "SETTLEMENT_PROOF", TriggerEvidence = "UETR confirmed" });

        await _service.TransitionStateAsync(transaction.Id, LedgerState.POSTED,
            new StateTransitionEvidence { EvidenceType = "POSTING_ATTESTATION", TriggerEvidence = "Bank confirmed posting" });

        await _service.TransitionStateAsync(transaction.Id, LedgerState.AVAILABLE,
            new StateTransitionEvidence { EvidenceType = "AVAILABILITY_CONFIRMED", TriggerEvidence = "Funds available" });

        var result = await _service.TransitionStateAsync(transaction.Id, LedgerState.SPENDABLE,
            new StateTransitionEvidence { EvidenceType = "SPENDABILITY_TEST", TriggerEvidence = "All tests passed" });

        result.CurrentState.Should().Be(LedgerState.SPENDABLE);
        result.SpendableAt.Should().NotBeNull();
        result.StateTransitions.Should().HaveCount(6);
    }

    [Fact]
    public async Task TransitionStateAsync_ShouldThrowOnInvalidTransition()
    {
        var transaction = await CreateTestTransaction();

        var act = async () => await _service.TransitionStateAsync(
            transaction.Id,
            LedgerState.POSTED,
            new StateTransitionEvidence { EvidenceType = "INVALID", TriggerEvidence = "Skip states" });

        await act.Should().ThrowAsync<LedgerStateMismatchException>()
            .WithMessage("*Invalid state transition*");
    }

    [Fact]
    public async Task TransitionStateAsync_ShouldAllowTransitionToFailed()
    {
        var transaction = await CreateTestTransaction();

        var result = await _service.TransitionStateAsync(
            transaction.Id,
            LedgerState.FAILED,
            new StateTransitionEvidence { EvidenceType = "FAILURE", TriggerEvidence = "Transaction failed" });

        result.CurrentState.Should().Be(LedgerState.FAILED);
    }

    [Fact]
    public async Task TransitionStateAsync_ShouldAllowTransitionToRejected()
    {
        var transaction = await CreateTestTransaction();

        var result = await _service.TransitionStateAsync(
            transaction.Id,
            LedgerState.REJECTED,
            new StateTransitionEvidence { EvidenceType = "REJECTION", TriggerEvidence = "Transaction rejected" });

        result.CurrentState.Should().Be(LedgerState.REJECTED);
    }

    [Fact]
    public async Task GetTransactionAsync_ShouldReturnTransactionWithRelatedEntities()
    {
        var transaction = await CreateTestTransaction();

        var result = await _service.GetTransactionAsync(transaction.Id);

        result.Should().NotBeNull();
        result!.Id.Should().Be(transaction.Id);
        result.StateTransitions.Should().NotBeEmpty();
    }

    [Fact]
    public async Task GetTransactionByKoreIdAsync_ShouldReturnCorrectTransaction()
    {
        var transaction = await CreateTestTransaction();

        var result = await _service.GetTransactionByKoreIdAsync(transaction.KoreId);

        result.Should().NotBeNull();
        result!.Id.Should().Be(transaction.Id);
    }

    [Fact]
    public async Task GetTransactionsInStateAsync_ShouldReturnTransactionsInSpecifiedState()
    {
        await CreateTestTransaction();
        await CreateTestTransaction();
        var acknowledged = await CreateTestTransaction();
        await _service.TransitionStateAsync(acknowledged.Id, LedgerState.ACKNOWLEDGED,
            new StateTransitionEvidence { EvidenceType = "ACK", TriggerEvidence = "Test" });

        var initiatedTransactions = await _service.GetTransactionsInStateAsync(LedgerState.INITIATED);
        var acknowledgedTransactions = await _service.GetTransactionsInStateAsync(LedgerState.ACKNOWLEDGED);

        initiatedTransactions.Should().HaveCount(2);
        acknowledgedTransactions.Should().HaveCount(1);
    }

    [Fact]
    public async Task IsValidTransitionAsync_ShouldReturnTrueForValidTransitions()
    {
        var result = await _service.IsValidTransitionAsync(LedgerState.INITIATED, LedgerState.ACKNOWLEDGED);
        result.Should().BeTrue();

        result = await _service.IsValidTransitionAsync(LedgerState.SETTLED, LedgerState.POSTED);
        result.Should().BeTrue();

        result = await _service.IsValidTransitionAsync(LedgerState.AVAILABLE, LedgerState.SPENDABLE);
        result.Should().BeTrue();
    }

    [Fact]
    public async Task IsValidTransitionAsync_ShouldReturnFalseForInvalidTransitions()
    {
        var result = await _service.IsValidTransitionAsync(LedgerState.INITIATED, LedgerState.POSTED);
        result.Should().BeFalse();

        result = await _service.IsValidTransitionAsync(LedgerState.SPENDABLE, LedgerState.INITIATED);
        result.Should().BeFalse();
    }

    [Fact]
    public async Task TransitionStateAsync_ShouldUpdateStateChainHash()
    {
        var transaction = await CreateTestTransaction();
        var initialHash = transaction.StateChainHash;

        await _service.TransitionStateAsync(transaction.Id, LedgerState.ACKNOWLEDGED,
            new StateTransitionEvidence { EvidenceType = "ACK", TriggerEvidence = "Test" });

        var updated = await _service.GetTransactionAsync(transaction.Id);
        updated!.StateChainHash.Should().NotBe(initialHash);
    }

    [Fact]
    public async Task TransitionStateAsync_ShouldIncrementStateVersion()
    {
        var transaction = await CreateTestTransaction();
        var initialVersion = transaction.StateVersion;

        await _service.TransitionStateAsync(transaction.Id, LedgerState.ACKNOWLEDGED,
            new StateTransitionEvidence { EvidenceType = "ACK", TriggerEvidence = "Test" });

        var updated = await _service.GetTransactionAsync(transaction.Id);
        updated!.StateVersion.Should().Be(initialVersion + 1);
    }

    [Fact]
    public async Task TransitionHashBindsStoredTimestampEvidenceAndPreviousLink()
    {
        var transaction = await CreateTestTransaction();
        var previousHash = transaction.StateChainHash;
        var result = await _service.TransitionStateAsync(transaction.Id, LedgerState.ACKNOWLEDGED,
            new StateTransitionEvidence { EvidenceType = "OFFLINE_OBSERVATION", TriggerEvidence = "Synthetic observation" });
        var transition = result.StateTransitions.Single(t => t.ToState == LedgerState.ACKNOWLEDGED);
        var payload = System.Text.Json.JsonSerializer.Serialize(new
        {
            Schema = "sentinel-ledger-transition.v2",
            TransactionId = transition.TransactionId,
            FromState = transition.FromState.ToString(),
            ToState = transition.ToState.ToString(),
            TransitionedAt = transition.TransitionedAt.ToString("O"),
            KoreId = transition.KoreId,
            EvidenceType = transition.EvidenceType,
            TriggerEvidence = transition.TriggerEvidence,
            PreviousTransitionHash = transition.PreviousTransitionHash
        });
        var expected = Convert.ToHexString(SHA256.HashData(System.Text.Encoding.UTF8.GetBytes(payload))).ToLowerInvariant();
        transition.PreviousTransitionHash.Should().Be(previousHash);
        transition.TransitionHash.Should().Be(expected);
        result.StateChainHash.Should().Be(expected);
    }

    private async Task<Entities.LedgerFinalityTransaction> CreateTestTransaction()
    {
        return await _service.CreateTransactionAsync(new CreateTransactionRequest
        {
            KoreId = $"KORE-{Guid.NewGuid():N}",
            Uetr = Guid.NewGuid().ToString(),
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
