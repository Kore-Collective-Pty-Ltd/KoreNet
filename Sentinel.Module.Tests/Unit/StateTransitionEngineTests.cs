using FluentAssertions;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Moq;
using Sentinel.Module.Data;
using Sentinel.Module.Entities;
using Sentinel.Module.Enums;
using Sentinel.Module.Services;
using Xunit;
using System.Security.Cryptography;

namespace Sentinel.Module.Tests.Unit;

/// <summary>
/// Unit tests for StateTransitionEngine.
/// Tests that state transitions are blocked without evidence.
/// </summary>
public class StateTransitionEngineTests
{
    private readonly SentinelDbContext _dbContext;
    private readonly StateTransitionEngine _engine;
    private readonly Mock<ILogger<StateTransitionEngine>> _loggerMock;

    public StateTransitionEngineTests()
    {
        var options = new DbContextOptionsBuilder<SentinelDbContext>()
            .UseInMemoryDatabase(databaseName: new Guid(RandomNumberGenerator.GetBytes(16)).ToString())
            .Options;

        _dbContext = new SentinelDbContext(options);
        _loggerMock = new Mock<ILogger<StateTransitionEngine>>();
        _engine = new StateTransitionEngine(_dbContext, _loggerMock.Object);
    }

    [Fact]
    public void IsValidTransition_WithValidEvidenceType_ReturnsTrue()
    {
        // SUBMITTED → BANK_ACCEPTED requires BANK_ACK
        var result = _engine.IsValidTransition(
            TransactionState.SUBMITTED,
            TransactionState.BANK_ACCEPTED,
            EvidenceType.BANK_ACK);

        result.Should().BeTrue();
    }

    [Fact]
    public void IsValidTransition_WithInvalidEvidenceType_ReturnsFalse()
    {
        // SUBMITTED → BANK_ACCEPTED does NOT accept MT910
        var result = _engine.IsValidTransition(
            TransactionState.SUBMITTED,
            TransactionState.BANK_ACCEPTED,
            EvidenceType.MT910);

        result.Should().BeFalse();
    }

    [Fact]
    public void GetTargetState_WithValidEvidence_ReturnsTargetState()
    {
        // IN_CLEARING + MT910 → CREDITED
        var result = _engine.GetTargetState(TransactionState.IN_CLEARING, EvidenceType.MT910);

        result.Should().Be(TransactionState.CREDITED);
    }

    [Fact]
    public void GetTargetState_WithInvalidEvidence_ReturnsNull()
    {
        // CREATED + MT910 → no valid transition
        var result = _engine.GetTargetState(TransactionState.CREATED, EvidenceType.MT910);

        result.Should().BeNull();
    }

    [Fact]
    public async Task EvaluateTransactionAsync_WithNoEvidence_DoesNotTransition()
    {
        // Arrange
        var transaction = new SentinelTransaction
        {
            Id = new Guid(RandomNumberGenerator.GetBytes(16)),
            KoreId = "KORE-TEST-001",
            Amount = 1000m,
            Currency = "USD",
            RailType = RailType.SWIFT,
            Direction = TransactionDirection.OUT,
            CurrentState = TransactionState.SUBMITTED,
            StateVersion = 1,
            CreatedAt = DateTime.UtcNow
        };

        _dbContext.Transactions.Add(transaction);
        await _dbContext.SaveChangesAsync();

        // Act - No evidence exists, so no transition should occur
        var result = await _engine.EvaluateTransactionAsync(transaction.Id);

        // Assert
        result.TransitionOccurred.Should().BeFalse();
        result.PreviousState.Should().Be(TransactionState.SUBMITTED);
    }

    [Fact]
    public async Task EvaluateTransactionAsync_WithQualifyingEvidence_Transitions()
    {
        // Arrange
        var transaction = new SentinelTransaction
        {
            Id = new Guid(RandomNumberGenerator.GetBytes(16)),
            KoreId = "KORE-TEST-002",
            Amount = 1000m,
            Currency = "USD",
            RailType = RailType.SWIFT,
            Direction = TransactionDirection.OUT,
            CurrentState = TransactionState.SUBMITTED,
            StateVersion = 1,
            CorrelationId = new Guid(RandomNumberGenerator.GetBytes(16)),
            CreatedAt = DateTime.UtcNow
        };

        _dbContext.Transactions.Add(transaction);

        // Add qualifying evidence (BANK_ACK for SUBMITTED → BANK_ACCEPTED)
        var evidence = new ExternalObservation
        {
            Id = new Guid(RandomNumberGenerator.GetBytes(16)),
            TransactionId = transaction.Id,
            EvidenceType = EvidenceType.BANK_ACK,
            Source = EvidenceSource.BANK_FEED,
            ObservedAt = DateTime.UtcNow,
            ReceivedAt = DateTime.UtcNow,
            PayloadHash = "abc123",
            QualifiesForTransition = true,
            CreatedAt = DateTime.UtcNow
        };

        _dbContext.ExternalObservations.Add(evidence);
        await _dbContext.SaveChangesAsync();

        // Act
        var result = await _engine.EvaluateTransactionAsync(transaction.Id);

        // Assert
        result.TransitionOccurred.Should().BeTrue();
        result.PreviousState.Should().Be(TransactionState.SUBMITTED);
        result.NewState.Should().Be(TransactionState.BANK_ACCEPTED);
    }

    [Fact]
    public async Task EvaluateTransactionAsync_TransactionNotFound_ReturnsError()
    {
        // Act
        var result = await _engine.EvaluateTransactionAsync(new Guid(RandomNumberGenerator.GetBytes(16)));

        // Assert
        result.TransitionOccurred.Should().BeFalse();
        result.ErrorMessage.Should().Contain("not found");
    }

    [Theory]
    [InlineData(TransactionState.IN_CLEARING, EvidenceType.MT910, TransactionState.CREDITED)]
    [InlineData(TransactionState.IN_CLEARING, EvidenceType.CAMT054, TransactionState.CREDITED)]
    [InlineData(TransactionState.IN_CLEARING, EvidenceType.PROVIDER_CREDIT_ACK, TransactionState.CREDITED)]
    [InlineData(TransactionState.CREDITED, EvidenceType.MT950, TransactionState.FINAL)]
    [InlineData(TransactionState.CREDITED, EvidenceType.CAMT053, TransactionState.FINAL)]
    public void GetTargetState_ValidTransitions_ReturnsExpectedState(
        TransactionState currentState,
        EvidenceType evidenceType,
        TransactionState expectedState)
    {
        var result = _engine.GetTargetState(currentState, evidenceType);

        result.Should().Be(expectedState);
    }

    [Fact]
    public async Task ApplyTransitionAsync_CreatesTransitionRecord()
    {
        // Arrange
        var transaction = new SentinelTransaction
        {
            Id = new Guid(RandomNumberGenerator.GetBytes(16)),
            KoreId = "KORE-TEST-003",
            Amount = 1000m,
            Currency = "USD",
            RailType = RailType.SWIFT,
            Direction = TransactionDirection.OUT,
            CurrentState = TransactionState.SUBMITTED,
            StateVersion = 1,
            CorrelationId = new Guid(RandomNumberGenerator.GetBytes(16)),
            CreatedAt = DateTime.UtcNow
        };

        _dbContext.Transactions.Add(transaction);
        await _dbContext.SaveChangesAsync();

        // Act
        var transition = await _engine.ApplyTransitionAsync(
            transaction.Id,
            TransactionState.BANK_ACCEPTED,
            null,
            "Test transition");

        // Assert
        transition.Should().NotBeNull();
        transition.FromState.Should().Be(TransactionState.SUBMITTED);
        transition.ToState.Should().Be(TransactionState.BANK_ACCEPTED);
        transition.StateVersion.Should().Be(2);
        transition.RecordHash.Should().NotBeNullOrEmpty();

        // Verify transaction was updated
        var updatedTransaction = await _dbContext.Transactions.FindAsync(transaction.Id);
        updatedTransaction!.CurrentState.Should().Be(TransactionState.BANK_ACCEPTED);
        updatedTransaction.StateVersion.Should().Be(2);
    }
}
