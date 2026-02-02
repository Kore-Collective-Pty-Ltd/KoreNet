using FluentAssertions;
using Moq;
using Microsoft.Extensions.Logging;
using KoreNet.Ledger.Core.Domain;
using KoreNet.Ledger.Core.Enums;
using KoreNet.Ledger.Core.Interfaces;
using KoreNet.Ledger.Core.Services;
using Xunit;
using System.Security.Cryptography;

namespace KoreNet.Ledger.Core.Tests;

public class PromotionEngineTests
{
    private readonly Mock<ILedgerRepository> _ledgerRepositoryMock;
    private readonly Mock<IAuditService> _auditServiceMock;
    private readonly Mock<ISigningService> _signingServiceMock;
    private readonly Mock<ILogger<PromotionEngine>> _loggerMock;
    private readonly PromotionEngine _promotionEngine;

    public PromotionEngineTests()
    {
        _ledgerRepositoryMock = new Mock<ILedgerRepository>();
        _auditServiceMock = new Mock<IAuditService>();
        _signingServiceMock = new Mock<ISigningService>();
        _loggerMock = new Mock<ILogger<PromotionEngine>>();
        _signingServiceMock.Setup(s => s.SignAsync(It.IsAny<string>()))
            .ReturnsAsync("test-signature");
        _promotionEngine = new PromotionEngine(
            _loggerMock.Object,
            _ledgerRepositoryMock.Object,
            _auditServiceMock.Object,
            _signingServiceMock.Object);
    }

    [Fact]
    public void IsValidTransition_EventToRecognized_ShouldBeValid()
    {
        var result = _promotionEngine.IsValidTransition(PromotionState.EVENT, PromotionState.RECOGNIZED);
        result.Should().BeTrue();
    }

    [Fact]
    public void IsValidTransition_RecognizedToLegallyPending_ShouldBeValid()
    {
        var result = _promotionEngine.IsValidTransition(PromotionState.RECOGNIZED, PromotionState.LEGALLY_PENDING);
        result.Should().BeTrue();
    }

    [Fact]
    public void IsValidTransition_LegallyPendingToPromoted_ShouldBeValid()
    {
        var result = _promotionEngine.IsValidTransition(PromotionState.LEGALLY_PENDING, PromotionState.PROMOTED);
        result.Should().BeTrue();
    }

    [Fact]
    public void IsValidTransition_PromotedToSettled_ShouldBeValid()
    {
        var result = _promotionEngine.IsValidTransition(PromotionState.PROMOTED, PromotionState.SETTLED);
        result.Should().BeTrue();
    }

    [Fact]
    public void IsValidTransition_SettledToImmutable_ShouldBeValid()
    {
        var result = _promotionEngine.IsValidTransition(PromotionState.SETTLED, PromotionState.IMMUTABLE);
        result.Should().BeTrue();
    }

    [Fact]
    public void IsValidTransition_BypassPath_ShouldBeInvalid()
    {
        var result = _promotionEngine.IsValidTransition(PromotionState.EVENT, PromotionState.PROMOTED);
        result.Should().BeFalse();
    }

    [Fact]
    public void IsValidTransition_SkipRecognized_ShouldBeInvalid()
    {
        var result = _promotionEngine.IsValidTransition(PromotionState.EVENT, PromotionState.LEGALLY_PENDING);
        result.Should().BeFalse();
    }

    [Fact]
    public void IsValidTransition_ReverseTransition_ShouldBeInvalid()
    {
        var result = _promotionEngine.IsValidTransition(PromotionState.PROMOTED, PromotionState.RECOGNIZED);
        result.Should().BeFalse();
    }

    [Fact]
    public void GetNextState_FromEvent_ShouldReturnRecognized()
    {
        var result = _promotionEngine.GetNextState(PromotionState.EVENT);
        result.Should().Be(PromotionState.RECOGNIZED);
    }

    [Fact]
    public void GetNextState_FromRecognized_ShouldReturnLegallyPending()
    {
        var result = _promotionEngine.GetNextState(PromotionState.RECOGNIZED);
        result.Should().Be(PromotionState.LEGALLY_PENDING);
    }

    [Fact]
    public void GetNextState_FromImmutable_ShouldReturnNull()
    {
        var result = _promotionEngine.GetNextState(PromotionState.IMMUTABLE);
        result.Should().BeNull();
    }

    [Fact]
    public async Task PromoteAsync_EntryNotFound_ShouldReturnFailure()
    {
        var entryId = new Guid(RandomNumberGenerator.GetBytes(16));
                _ledgerRepositoryMock.Setup(r => r.GetEntryAsync(entryId, It.IsAny<CancellationToken>()))
                    .ReturnsAsync((LedgerEntry?)null);

        var result = await _promotionEngine.PromoteAsync(entryId, "test-user");

        result.Success.Should().BeFalse();
        result.ErrorCode.Should().Be("ENTRY_NOT_FOUND");
    }

    [Fact]
    public async Task PromoteAsync_ValidEntry_ShouldSucceed()
    {
        var entryId = new Guid(RandomNumberGenerator.GetBytes(16));
        var entry = CreateTestEntry(entryId, PromotionState.EVENT);
        
                _ledgerRepositoryMock.Setup(r => r.GetEntryAsync(entryId, It.IsAny<CancellationToken>()))
                    .ReturnsAsync(entry);
                _ledgerRepositoryMock.Setup(r => r.UpdateEntryAsync(It.IsAny<LedgerEntry>(), It.IsAny<CancellationToken>()))
                    .ReturnsAsync((LedgerEntry e, CancellationToken _) => e);
                _ledgerRepositoryMock.Setup(r => r.AddPromotionHistoryAsync(It.IsAny<PromotionHistoryEntry>(), It.IsAny<CancellationToken>()))
                    .Returns(Task.CompletedTask);

        var result = await _promotionEngine.PromoteAsync(entryId, "test-user");

        result.Success.Should().BeTrue();
        result.PreviousState.Should().Be(PromotionState.EVENT);
        result.NewState.Should().Be(PromotionState.RECOGNIZED);
    }

    [Fact]
    public async Task RejectAsync_ValidEntry_ShouldSucceed()
    {
        var entryId = new Guid(RandomNumberGenerator.GetBytes(16));
        var entry = CreateTestEntry(entryId, PromotionState.RECOGNIZED);
        
                _ledgerRepositoryMock.Setup(r => r.GetEntryAsync(entryId, It.IsAny<CancellationToken>()))
                    .ReturnsAsync(entry);
                _ledgerRepositoryMock.Setup(r => r.UpdateEntryAsync(It.IsAny<LedgerEntry>(), It.IsAny<CancellationToken>()))
                    .ReturnsAsync((LedgerEntry e, CancellationToken _) => e);
                _ledgerRepositoryMock.Setup(r => r.AddPromotionHistoryAsync(It.IsAny<PromotionHistoryEntry>(), It.IsAny<CancellationToken>()))
                    .Returns(Task.CompletedTask);

        var result = await _promotionEngine.RejectAsync(entryId, "test-user", "Test rejection");

        result.Success.Should().BeTrue();
        result.NewState.Should().Be(PromotionState.REJECTED);
    }

    [Fact]
    public async Task RejectAsync_ImmutableEntry_ShouldFail()
    {
        var entryId = new Guid(RandomNumberGenerator.GetBytes(16));
        var entry = CreateTestEntry(entryId, PromotionState.IMMUTABLE);
        
                _ledgerRepositoryMock.Setup(r => r.GetEntryAsync(entryId, It.IsAny<CancellationToken>()))
                    .ReturnsAsync(entry);

        var result = await _promotionEngine.RejectAsync(entryId, "test-user", "Test rejection");

        result.Success.Should().BeFalse();
        result.ErrorCode.Should().Be("TERMINAL_STATE");
    }

    [Fact]
    public async Task SuspendAsync_ValidEntry_ShouldSucceed()
    {
        var entryId = new Guid(RandomNumberGenerator.GetBytes(16));
        var entry = CreateTestEntry(entryId, PromotionState.RECOGNIZED);
        
                _ledgerRepositoryMock.Setup(r => r.GetEntryAsync(entryId, It.IsAny<CancellationToken>()))
                    .ReturnsAsync(entry);
                _ledgerRepositoryMock.Setup(r => r.UpdateEntryAsync(It.IsAny<LedgerEntry>(), It.IsAny<CancellationToken>()))
                    .ReturnsAsync((LedgerEntry e, CancellationToken _) => e);
                _ledgerRepositoryMock.Setup(r => r.AddPromotionHistoryAsync(It.IsAny<PromotionHistoryEntry>(), It.IsAny<CancellationToken>()))
                    .Returns(Task.CompletedTask);

        var result = await _promotionEngine.SuspendAsync(entryId, "test-user", "Test suspension");

        result.Success.Should().BeTrue();
        result.NewState.Should().Be(PromotionState.SUSPENDED);
    }

    [Fact]
    public async Task ValidatePromotionAsync_EntryNotFound_ShouldReturnCannotPromote()
    {
        var entryId = new Guid(RandomNumberGenerator.GetBytes(16));
                _ledgerRepositoryMock.Setup(r => r.GetEntryAsync(entryId, It.IsAny<CancellationToken>()))
                    .ReturnsAsync((LedgerEntry?)null);

        var result = await _promotionEngine.ValidatePromotionAsync(entryId);

        result.CanPromote.Should().BeFalse();
        result.BlockingReasons.Should().Contain("Entry not found");
    }

    [Fact]
    public async Task ValidatePromotionAsync_SuspendedEntry_ShouldReturnCannotPromote()
    {
        var entryId = new Guid(RandomNumberGenerator.GetBytes(16));
        var entry = CreateTestEntry(entryId, PromotionState.SUSPENDED);
        
                _ledgerRepositoryMock.Setup(r => r.GetEntryAsync(entryId, It.IsAny<CancellationToken>()))
                    .ReturnsAsync(entry);

        var result = await _promotionEngine.ValidatePromotionAsync(entryId);

        result.CanPromote.Should().BeFalse();
        result.BlockingReasons.Should().Contain(r => r.Contains("suspended"));
    }

    [Fact]
    public async Task GetPromotionHistoryAsync_ShouldReturnHistory()
    {
        var entryId = new Guid(RandomNumberGenerator.GetBytes(16));
        var history = new List<PromotionHistoryEntry>
        {
            new() { EntryId = entryId, FromState = PromotionState.EVENT, ToState = PromotionState.RECOGNIZED },
            new() { EntryId = entryId, FromState = PromotionState.RECOGNIZED, ToState = PromotionState.LEGALLY_PENDING }
        };

                _ledgerRepositoryMock.Setup(r => r.GetPromotionHistoryAsync(entryId, It.IsAny<CancellationToken>()))
                    .ReturnsAsync(history);

        var result = await _promotionEngine.GetPromotionHistoryAsync(entryId);

        result.Should().HaveCount(2);
        result[0].FromState.Should().Be(PromotionState.EVENT);
        result[1].FromState.Should().Be(PromotionState.RECOGNIZED);
    }

    private static LedgerEntry CreateTestEntry(Guid id, PromotionState state)
    {
        return new LedgerEntry
        {
            Id = id,
            KoreId = $"KORE-{id:N}",
            EntryType = "CREDIT",
            Amount = 1000m,
            Currency = "USD",
            SourceAccountId = "SOURCE-001",
            TargetAccountId = "TARGET-001",
            PromotionState = state,
            LegalStatus = LegalStatus.RECOGNIZED,
            RecognitionState = RecognitionState.FULL,
            Layer = LedgerLayer.OPERATIONAL,
            CreatedAtUtc = DateTime.UtcNow,
            CreatedBy = "test-user"
        };
    }
}
