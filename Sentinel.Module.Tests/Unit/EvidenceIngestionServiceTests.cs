using FluentAssertions;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Moq;
using Sentinel.Module.Data;
using Sentinel.Module.Entities;
using Sentinel.Module.Enums;
using Sentinel.Module.Models;
using Sentinel.Module.Services;
using Xunit;
using System.Security.Cryptography;

namespace Sentinel.Module.Tests.Unit;

/// <summary>
/// Unit tests for EvidenceIngestionService.
/// Tests deduplication and evidence ingestion.
/// </summary>
public class EvidenceIngestionServiceTests
{
    private readonly SentinelDbContext _dbContext;
    private readonly Mock<IStateTransitionEngine> _stateTransitionEngineMock;
    private readonly Mock<ISlaEngine> _slaEngineMock;
    private readonly Mock<ILogger<EvidenceIngestionService>> _loggerMock;
    private readonly EvidenceIngestionService _service;

    public EvidenceIngestionServiceTests()
    {
        var options = new DbContextOptionsBuilder<SentinelDbContext>()
            .UseInMemoryDatabase(databaseName: new Guid(RandomNumberGenerator.GetBytes(16)).ToString())
            .Options;

        _dbContext = new SentinelDbContext(options);
        _stateTransitionEngineMock = new Mock<IStateTransitionEngine>();
        _slaEngineMock = new Mock<ISlaEngine>();
        _loggerMock = new Mock<ILogger<EvidenceIngestionService>>();

        _service = new EvidenceIngestionService(
            _dbContext,
            _stateTransitionEngineMock.Object,
            _slaEngineMock.Object,
            _loggerMock.Object);
    }

    [Fact]
    public void ComputePayloadHash_ReturnsConsistentHash()
    {
        var payload = System.Text.Encoding.UTF8.GetBytes("test payload");

        var hash1 = _service.ComputePayloadHash(payload);
        var hash2 = _service.ComputePayloadHash(payload);

        hash1.Should().Be(hash2);
        hash1.Should().NotBeNullOrEmpty();
    }

    [Fact]
    public void ComputePayloadHash_EmptyPayload_ReturnsHash()
    {
        var payload = Array.Empty<byte>();

        var hash = _service.ComputePayloadHash(payload);

        hash.Should().NotBeNullOrEmpty();
    }

    [Fact]
    public async Task IngestObservationAsync_TransactionNotFound_ReturnsError()
    {
        // Arrange
        var request = new EvidenceIngestionRequest
        {
            TransactionId = new Guid(RandomNumberGenerator.GetBytes(16)),
            EvidenceType = EvidenceType.MT910,
            Source = EvidenceSource.SWIFT,
            ObservedAt = DateTime.UtcNow
        };

        // Act
        var result = await _service.IngestObservationAsync(request);

        // Assert
        result.Success.Should().BeFalse();
        result.ErrorCode.Should().Be("TRANSACTION_NOT_FOUND");
    }

    [Fact]
    public async Task IngestObservationAsync_NewEvidence_CreatesObservation()
    {
        // Arrange
        var transaction = new SentinelTransaction
        {
            Id = new Guid(RandomNumberGenerator.GetBytes(16)),
            KoreId = "KORE-ING-001",
            Amount = 1000m,
            Currency = "USD",
            RailType = RailType.SWIFT,
            Direction = TransactionDirection.OUT,
            CurrentState = TransactionState.IN_CLEARING,
            StateVersion = 1,
            CorrelationId = new Guid(RandomNumberGenerator.GetBytes(16)),
            CreatedAt = DateTime.UtcNow
        };

        _dbContext.Transactions.Add(transaction);
        await _dbContext.SaveChangesAsync();

        _stateTransitionEngineMock
            .Setup(x => x.GetTargetState(It.IsAny<TransactionState>(), It.IsAny<EvidenceType>()))
            .Returns(TransactionState.CREDITED);

        var request = new EvidenceIngestionRequest
        {
            TransactionId = transaction.Id,
            EvidenceType = EvidenceType.MT910,
            Source = EvidenceSource.SWIFT,
            ObservedAt = DateTime.UtcNow,
            RawPayload = System.Text.Encoding.UTF8.GetBytes("MT910 content")
        };

        // Act
        var result = await _service.IngestObservationAsync(request);

        // Assert
        result.Success.Should().BeTrue();
        result.IsDuplicate.Should().BeFalse();
        result.ObservationId.Should().NotBeNull();
        result.PayloadHash.Should().NotBeNullOrEmpty();
        result.QualifiesForTransition.Should().BeTrue();

        // Verify observation was created
        var observation = await _dbContext.ExternalObservations
            .FirstOrDefaultAsync(o => o.Id == result.ObservationId);
        observation.Should().NotBeNull();
        observation!.EvidenceType.Should().Be(EvidenceType.MT910);
    }

    [Fact]
    public async Task IngestObservationAsync_DuplicateEvidence_ReturnsDuplicate()
    {
        // Arrange
        var transaction = new SentinelTransaction
        {
            Id = new Guid(RandomNumberGenerator.GetBytes(16)),
            KoreId = "KORE-ING-002",
            Amount = 1000m,
            Currency = "USD",
            RailType = RailType.SWIFT,
            Direction = TransactionDirection.OUT,
            CurrentState = TransactionState.IN_CLEARING,
            StateVersion = 1,
            CorrelationId = new Guid(RandomNumberGenerator.GetBytes(16)),
            CreatedAt = DateTime.UtcNow
        };

        _dbContext.Transactions.Add(transaction);

        var payload = System.Text.Encoding.UTF8.GetBytes("MT910 content");
        var payloadHash = _service.ComputePayloadHash(payload);

        // Add existing observation with same hash
        var existingObservation = new ExternalObservation
        {
            Id = new Guid(RandomNumberGenerator.GetBytes(16)),
            TransactionId = transaction.Id,
            EvidenceType = EvidenceType.MT910,
            Source = EvidenceSource.SWIFT,
            ObservedAt = DateTime.UtcNow.AddMinutes(-5),
            ReceivedAt = DateTime.UtcNow.AddMinutes(-5),
            PayloadHash = payloadHash,
            QualifiesForTransition = true,
            CreatedAt = DateTime.UtcNow.AddMinutes(-5)
        };

        _dbContext.ExternalObservations.Add(existingObservation);
        await _dbContext.SaveChangesAsync();

        var request = new EvidenceIngestionRequest
        {
            TransactionId = transaction.Id,
            EvidenceType = EvidenceType.MT910,
            Source = EvidenceSource.SWIFT,
            ObservedAt = DateTime.UtcNow,
            RawPayload = payload
        };

        // Act
        var result = await _service.IngestObservationAsync(request);

        // Assert
        result.Success.Should().BeTrue();
        result.IsDuplicate.Should().BeTrue();
        result.ExistingObservationId.Should().Be(existingObservation.Id);
    }

    [Fact]
    public async Task EvidenceExistsAsync_WithExistingEvidence_ReturnsTrue()
    {
        // Arrange
        var transaction = new SentinelTransaction
        {
            Id = new Guid(RandomNumberGenerator.GetBytes(16)),
            KoreId = "KORE-ING-003",
            Amount = 1000m,
            Currency = "USD",
            RailType = RailType.SWIFT,
            Direction = TransactionDirection.OUT,
            CurrentState = TransactionState.IN_CLEARING,
            StateVersion = 1,
            CreatedAt = DateTime.UtcNow
        };

        _dbContext.Transactions.Add(transaction);

        var observation = new ExternalObservation
        {
            Id = new Guid(RandomNumberGenerator.GetBytes(16)),
            TransactionId = transaction.Id,
            EvidenceType = EvidenceType.MT910,
            Source = EvidenceSource.SWIFT,
            ObservedAt = DateTime.UtcNow,
            ReceivedAt = DateTime.UtcNow,
            PayloadHash = "abc123",
            CreatedAt = DateTime.UtcNow
        };

        _dbContext.ExternalObservations.Add(observation);
        await _dbContext.SaveChangesAsync();

        // Act
        var exists = await _service.EvidenceExistsAsync(
            transaction.Id,
            EvidenceType.MT910,
            "abc123");

        // Assert
        exists.Should().BeTrue();
    }

    [Fact]
    public async Task EvidenceExistsAsync_WithNoEvidence_ReturnsFalse()
    {
        // Act
        var exists = await _service.EvidenceExistsAsync(
            new Guid(RandomNumberGenerator.GetBytes(16)),
            EvidenceType.MT910,
            "nonexistent");

        // Assert
        exists.Should().BeFalse();
    }

    [Fact]
    public async Task GetObservationsAsync_ReturnsOrderedObservations()
    {
        // Arrange
        var transaction = new SentinelTransaction
        {
            Id = new Guid(RandomNumberGenerator.GetBytes(16)),
            KoreId = "KORE-ING-004",
            Amount = 1000m,
            Currency = "USD",
            RailType = RailType.SWIFT,
            Direction = TransactionDirection.OUT,
            CurrentState = TransactionState.IN_CLEARING,
            StateVersion = 1,
            CreatedAt = DateTime.UtcNow
        };

        _dbContext.Transactions.Add(transaction);

        // Add observations in reverse order
        _dbContext.ExternalObservations.Add(new ExternalObservation
        {
            Id = new Guid(RandomNumberGenerator.GetBytes(16)),
            TransactionId = transaction.Id,
            EvidenceType = EvidenceType.MT950,
            Source = EvidenceSource.SWIFT,
            ObservedAt = DateTime.UtcNow,
            ReceivedAt = DateTime.UtcNow,
            PayloadHash = "hash2",
            CreatedAt = DateTime.UtcNow
        });

        _dbContext.ExternalObservations.Add(new ExternalObservation
        {
            Id = new Guid(RandomNumberGenerator.GetBytes(16)),
            TransactionId = transaction.Id,
            EvidenceType = EvidenceType.MT910,
            Source = EvidenceSource.SWIFT,
            ObservedAt = DateTime.UtcNow.AddHours(-1),
            ReceivedAt = DateTime.UtcNow.AddHours(-1),
            PayloadHash = "hash1",
            CreatedAt = DateTime.UtcNow.AddHours(-1)
        });

        await _dbContext.SaveChangesAsync();

        // Act
        var observations = await _service.GetObservationsAsync(transaction.Id);

        // Assert
        observations.Should().HaveCount(2);
        observations[0].EvidenceType.Should().Be(EvidenceType.MT910); // Earlier
        observations[1].EvidenceType.Should().Be(EvidenceType.MT950); // Later
    }
}
