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
/// Unit tests for SlaEngine.
/// Tests SLA breach detection and TIMEOUT_BREACH generation.
/// </summary>
public class SlaEngineTests
{
    private readonly SentinelDbContext _dbContext;
    private readonly SlaEngine _slaEngine;
    private readonly Mock<ILogger<SlaEngine>> _loggerMock;

    public SlaEngineTests()
    {
        var options = new DbContextOptionsBuilder<SentinelDbContext>()
            .UseInMemoryDatabase(databaseName: new Guid(RandomNumberGenerator.GetBytes(16)).ToString())
            .Options;

        _dbContext = new SentinelDbContext(options);
        _loggerMock = new Mock<ILogger<SlaEngine>>();
        _slaEngine = new SlaEngine(_dbContext, _loggerMock.Object);
    }

    [Fact]
    public void GetSlaProfile_ForFedwire_ReturnsCorrectProfile()
    {
        var profile = _slaEngine.GetSlaProfile(RailType.FEDWIRE);

        profile.Should().NotBeNull();
        profile.RailType.Should().Be(RailType.FEDWIRE);
        profile.Expectations.Should().HaveCountGreaterThan(0);
    }

    [Fact]
    public void GetSlaProfile_ForSwift_ReturnsCorrectProfile()
    {
        var profile = _slaEngine.GetSlaProfile(RailType.SWIFT);

        profile.Should().NotBeNull();
        profile.RailType.Should().Be(RailType.SWIFT);
        profile.Expectations.Should().Contain(e => e.EvidenceType == EvidenceType.MT910);
        profile.Expectations.Should().Contain(e => e.EvidenceType == EvidenceType.MT950);
    }

    [Fact]
    public async Task CreateExpectedEvidenceAsync_CreatesExpectationsForRailType()
    {
        // Arrange
        var transaction = new SentinelTransaction
        {
            Id = new Guid(RandomNumberGenerator.GetBytes(16)),
            KoreId = "KORE-SLA-001",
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
        var expectations = await _slaEngine.CreateExpectedEvidenceAsync(
            transaction.Id,
            RailType.SWIFT);

        // Assert
        expectations.Should().HaveCountGreaterThan(0);
        expectations.Should().OnlyContain(e => e.TransactionId == transaction.Id);
        expectations.Should().OnlyContain(e => e.Status == ExpectedEvidenceStatus.PENDING);
    }

    [Fact]
    public async Task CheckForSlaBreachesAsync_WithOverdueEvidence_CreatesTimeoutBreach()
    {
        // Arrange
        var transaction = new SentinelTransaction
        {
            Id = new Guid(RandomNumberGenerator.GetBytes(16)),
            KoreId = "KORE-SLA-002",
            Amount = 1000m,
            Currency = "USD",
            RailType = RailType.SWIFT,
            Direction = TransactionDirection.OUT,
            CurrentState = TransactionState.SUBMITTED,
            StateVersion = 1,
            CorrelationId = new Guid(RandomNumberGenerator.GetBytes(16)),
            CreatedAt = DateTime.UtcNow.AddDays(-2) // Created 2 days ago
        };

        _dbContext.Transactions.Add(transaction);

        // Add overdue expected evidence
        var expectedEvidence = new ExpectedEvidence
        {
            Id = new Guid(RandomNumberGenerator.GetBytes(16)),
            TransactionId = transaction.Id,
            EvidenceType = EvidenceType.MT910,
            Status = ExpectedEvidenceStatus.PENDING,
            DueByUtc = DateTime.UtcNow.AddHours(-1), // Overdue by 1 hour
            SlaMinutes = 240,
            RailType = RailType.SWIFT,
            SlaProfile = "SWIFT",
            CorrelationId = transaction.CorrelationId,
            TimeoutBreachRecorded = false,
            CreatedAt = DateTime.UtcNow.AddDays(-2)
        };

        _dbContext.ExpectedEvidences.Add(expectedEvidence);
        await _dbContext.SaveChangesAsync();

        // Act
        var breaches = await _slaEngine.CheckForSlaBreachesAsync();

        // Assert
        breaches.Should().HaveCount(1);
        breaches[0].TransactionId.Should().Be(transaction.Id);
        breaches[0].MissedEvidenceType.Should().Be(EvidenceType.MT910);
        breaches[0].TimeoutBreachEvidenceId.Should().NotBeEmpty();

        // Verify TIMEOUT_BREACH evidence was created
        var timeoutEvidence = await _dbContext.ExternalObservations
            .FirstOrDefaultAsync(o =>
                o.TransactionId == transaction.Id &&
                o.EvidenceType == EvidenceType.TIMEOUT_BREACH);

        timeoutEvidence.Should().NotBeNull();
        timeoutEvidence!.IsSystemGenerated.Should().BeTrue();

        // Verify expected evidence was marked as MISSED
        var updatedExpectation = await _dbContext.ExpectedEvidences.FindAsync(expectedEvidence.Id);
        updatedExpectation!.Status.Should().Be(ExpectedEvidenceStatus.MISSED);
        updatedExpectation.TimeoutBreachRecorded.Should().BeTrue();
    }

    [Fact]
    public async Task MarkEvidenceObservedAsync_UpdatesExpectedEvidence()
    {
        // Arrange
        var transaction = new SentinelTransaction
        {
            Id = new Guid(RandomNumberGenerator.GetBytes(16)),
            KoreId = "KORE-SLA-003",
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

        var expectedEvidence = new ExpectedEvidence
        {
            Id = new Guid(RandomNumberGenerator.GetBytes(16)),
            TransactionId = transaction.Id,
            EvidenceType = EvidenceType.MT910,
            Status = ExpectedEvidenceStatus.PENDING,
            DueByUtc = DateTime.UtcNow.AddHours(4),
            SlaMinutes = 240,
            RailType = RailType.SWIFT,
            SlaProfile = "SWIFT",
            CorrelationId = transaction.CorrelationId,
            CreatedAt = DateTime.UtcNow
        };

        _dbContext.ExpectedEvidences.Add(expectedEvidence);
        await _dbContext.SaveChangesAsync();

        var observedEvidenceId = new Guid(RandomNumberGenerator.GetBytes(16));

        // Act
        var result = await _slaEngine.MarkEvidenceObservedAsync(
            transaction.Id,
            EvidenceType.MT910,
            observedEvidenceId);

        // Assert
        result.Should().NotBeNull();
        result!.Status.Should().Be(ExpectedEvidenceStatus.OBSERVED);
        result.ObservedEvidenceId.Should().Be(observedEvidenceId);
        result.ObservedAt.Should().NotBeNull();
    }

    [Fact]
    public async Task GetPendingExpectedEvidenceAsync_ReturnsOnlyPending()
    {
        // Arrange
        var transaction = new SentinelTransaction
        {
            Id = new Guid(RandomNumberGenerator.GetBytes(16)),
            KoreId = "KORE-SLA-004",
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

        // Add pending evidence
        _dbContext.ExpectedEvidences.Add(new ExpectedEvidence
        {
            Id = new Guid(RandomNumberGenerator.GetBytes(16)),
            TransactionId = transaction.Id,
            EvidenceType = EvidenceType.MT910,
            Status = ExpectedEvidenceStatus.PENDING,
            DueByUtc = DateTime.UtcNow.AddHours(4),
            SlaMinutes = 240,
            RailType = RailType.SWIFT,
            CreatedAt = DateTime.UtcNow
        });

        // Add observed evidence
        _dbContext.ExpectedEvidences.Add(new ExpectedEvidence
        {
            Id = new Guid(RandomNumberGenerator.GetBytes(16)),
            TransactionId = transaction.Id,
            EvidenceType = EvidenceType.MT950,
            Status = ExpectedEvidenceStatus.OBSERVED,
            DueByUtc = DateTime.UtcNow.AddDays(1),
            SlaMinutes = 1440,
            RailType = RailType.SWIFT,
            CreatedAt = DateTime.UtcNow
        });

        await _dbContext.SaveChangesAsync();

        // Act
        var pending = await _slaEngine.GetPendingExpectedEvidenceAsync(transaction.Id);

        // Assert
        pending.Should().HaveCount(1);
        pending[0].EvidenceType.Should().Be(EvidenceType.MT910);
    }
}
