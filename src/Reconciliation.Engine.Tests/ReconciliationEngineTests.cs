using FluentAssertions;
using KoreNet.Common.Eventing;
using KoreNet.Reconciliation.Engine.Models;
using KoreNet.Reconciliation.Engine.Services;
using Microsoft.Extensions.Logging;
using Moq;
using Xunit;

namespace KoreNet.Reconciliation.Engine.Tests;

/// <summary>
/// Verifies matching logic: exact-amount match, amount-mismatch exception, and no-counter-entry (unmatched).
/// </summary>
public class ReconciliationEngineTests
{
    private readonly Mock<IReconciliationRepository> _repo      = new();
    private readonly Mock<IEventPublisher>           _publisher = new();
    private readonly Mock<ILogger<ReconciliationEngineService>> _log = new();

    private ReconciliationEngineService BuildSvc() =>
        new(_repo.Object, _publisher.Object, _log.Object);

    private static IngestLedgerEntryRequest MakeRequest(
        string txIntentId, decimal amount, string asset = "USD", string net = "EVM") => new()
    {
        Type           = LedgerEntryType.BankStatement,
        Asset          = asset,
        Net            = net,
        Amount         = amount,
        TxIntentId     = txIntentId,
        CorrelationId  = $"corr-{txIntentId}",
        EntryTimestamp = DateTimeOffset.UtcNow
    };

    private static LedgerEntry MakeEntry(
        string id, string txIntentId, decimal amount,
        MatchStatus status = MatchStatus.Unmatched, string asset = "USD", string net = "EVM") => new()
    {
        Id             = id,
        Type           = LedgerEntryType.ChainEvent,
        Asset          = asset,
        Net            = net,
        Amount         = amount,
        TxIntentId     = txIntentId,
        CorrelationId  = $"corr-{txIntentId}",
        MatchStatus    = status,
        EntryTimestamp = DateTimeOffset.UtcNow
    };

    // ── Exact-amount match ─────────────────────────────────────────────────────

    [Fact]
    public async Task Ingest_WithMatchingCounterEntry_SetsMatchedStatus()
    {
        var counter = MakeEntry("LE-counter-001", "intent-001", 5_000m);

        _repo.Setup(r => r.FindCandidatesAsync(
                "USD", "EVM", "intent-001", null, It.IsAny<CancellationToken>()))
             .ReturnsAsync([counter]);

        LedgerEntry? savedEntry   = null;
        LedgerEntry? savedCounter = null;
        _repo.Setup(r => r.SaveEntryAsync(It.IsAny<LedgerEntry>(), It.IsAny<CancellationToken>()))
             .Callback<LedgerEntry, CancellationToken>((e, _) =>
             {
                 if (e.Id != counter.Id) savedEntry   = e;
                 else                    savedCounter = e;
             })
             .Returns(Task.CompletedTask);

        _publisher.Setup(p => p.PublishAsync(It.IsAny<EventEnvelope>(), It.IsAny<string>(), It.IsAny<CancellationToken>()))
                  .Returns(Task.CompletedTask);
        _publisher.Setup(p => p.PublishErrorAsync(It.IsAny<ErrorEvent>(), It.IsAny<string>(), It.IsAny<CancellationToken>()))
                  .Returns(Task.CompletedTask);

        var svc    = BuildSvc();
        var result = await svc.IngestAsync(MakeRequest("intent-001", 5_000m));

        result.Should().NotBeNull();
        savedEntry!.MatchStatus.Should().Be(MatchStatus.Matched);
        savedCounter!.MatchStatus.Should().Be(MatchStatus.Matched);
        savedEntry.MatchedToId.Should().Be(counter.Id);
        savedCounter.MatchedToId.Should().Be(savedEntry.Id);
    }

    // ── Amount mismatch → ReconciliationException ──────────────────────────────

    [Fact]
    public async Task Ingest_WithAmountMismatch_RaisesException()
    {
        // Counter entry has a different amount → AMOUNT_MISMATCH exception
        var counter = MakeEntry("LE-counter-002", "intent-002", 4_000m);

        _repo.Setup(r => r.FindCandidatesAsync(
                "USD", "EVM", "intent-002", null, It.IsAny<CancellationToken>()))
             .ReturnsAsync([counter]);

        _repo.Setup(r => r.SaveEntryAsync(It.IsAny<LedgerEntry>(), It.IsAny<CancellationToken>()))
             .Returns(Task.CompletedTask);

        ReconciliationException? captured = null;
        _repo.Setup(r => r.SaveExceptionAsync(It.IsAny<ReconciliationException>(), It.IsAny<CancellationToken>()))
             .Callback<ReconciliationException, CancellationToken>((ex, _) => captured = ex)
             .Returns(Task.CompletedTask);

        _publisher.Setup(p => p.PublishErrorAsync(It.IsAny<ErrorEvent>(), It.IsAny<string>(), It.IsAny<CancellationToken>()))
                  .Returns(Task.CompletedTask);
        _publisher.Setup(p => p.PublishAsync(It.IsAny<EventEnvelope>(), It.IsAny<string>(), It.IsAny<CancellationToken>()))
                  .Returns(Task.CompletedTask);

        await BuildSvc().IngestAsync(MakeRequest("intent-002", 5_000m));

        captured.Should().NotBeNull();
        captured!.ExceptionType.Should().Be("AMOUNT_MISMATCH");
        captured.Discrepancy.Should().Be(1_000m);
    }

    // ── No counter → entry stays Unmatched ────────────────────────────────────

    [Fact]
    public async Task Ingest_WithNoCounterEntry_StaysUnmatched()
    {
        _repo.Setup(r => r.FindCandidatesAsync(
                It.IsAny<string>(), It.IsAny<string>(),
                It.IsAny<string?>(), It.IsAny<string?>(),
                It.IsAny<CancellationToken>()))
             .ReturnsAsync([]);

        LedgerEntry? saved = null;
        _repo.Setup(r => r.SaveEntryAsync(It.IsAny<LedgerEntry>(), It.IsAny<CancellationToken>()))
             .Callback<LedgerEntry, CancellationToken>((e, _) => saved = e)
             .Returns(Task.CompletedTask);

        _publisher.Setup(p => p.PublishAsync(It.IsAny<EventEnvelope>(), It.IsAny<string>(), It.IsAny<CancellationToken>()))
                  .Returns(Task.CompletedTask);
        _publisher.Setup(p => p.PublishErrorAsync(It.IsAny<ErrorEvent>(), It.IsAny<string>(), It.IsAny<CancellationToken>()))
                  .Returns(Task.CompletedTask);

        await BuildSvc().IngestAsync(MakeRequest("intent-003", 1_000m));

        saved!.MatchStatus.Should().Be(MatchStatus.Unmatched);
    }

    // ── No anchor (no TxIntentId/SettlementId) → match is skipped ─────────────

    [Fact]
    public async Task Ingest_WithoutAnchor_SkipsMatchAttempt()
    {
        _repo.Setup(r => r.SaveEntryAsync(It.IsAny<LedgerEntry>(), It.IsAny<CancellationToken>()))
             .Returns(Task.CompletedTask);
        _publisher.Setup(p => p.PublishAsync(It.IsAny<EventEnvelope>(), It.IsAny<string>(), It.IsAny<CancellationToken>()))
                  .Returns(Task.CompletedTask);
        _publisher.Setup(p => p.PublishErrorAsync(It.IsAny<ErrorEvent>(), It.IsAny<string>(), It.IsAny<CancellationToken>()))
                  .Returns(Task.CompletedTask);

        // No TxIntentId / SettlementId → FindCandidates must never be called
        await BuildSvc().IngestAsync(new IngestLedgerEntryRequest
        {
            Type           = LedgerEntryType.ManualAdjustment,
            Asset          = "ZAR",
            Net            = "NOSTRO",
            Amount         = 100m,
            EntryTimestamp = DateTimeOffset.UtcNow
        });

        _repo.Verify(r => r.FindCandidatesAsync(
            It.IsAny<string>(), It.IsAny<string>(),
            It.IsAny<string?>(), It.IsAny<string?>(),
            It.IsAny<CancellationToken>()), Times.Never);
    }
}
