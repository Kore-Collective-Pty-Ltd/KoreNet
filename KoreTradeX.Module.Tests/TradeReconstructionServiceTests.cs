using KoreTradeX.Module.Services;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreTradeX.Module.Tests;

public sealed class TradeReconstructionServiceTests
{
    private static readonly DateTime Start = new(2026, 7, 11, 9, 0, 0, DateTimeKind.Utc);
    private readonly TradeReconstructionService _service = new(NullLogger<TradeReconstructionService>.Instance);

    [Fact]
    public void Reconstruct_CompleteLifecycleProducesHashChain()
    {
        var report = _service.Reconstruct(Request(
            Event(1, "ORDER_RECEIVED"), Event(2, "PRE_TRADE_APPROVED"), Event(3, "ORDER_ROUTED"),
            Event(4, "TRADE_FILLED"), Event(5, "TRADE_CONFIRMED"), Event(6, "TRADE_SETTLED")));

        Assert.True(report.Complete);
        Assert.Empty(report.Findings);
        Assert.Equal(6, report.Timeline.Count);
        Assert.Equal(new string('0', 64), report.Timeline[0].PreviousEventSha256);
        Assert.Equal(report.Timeline[^1].EventSha256, report.ChainHeadSha256);
    }

    [Fact]
    public void Reconstruct_DetectsSequenceClockAndPredecessorFailures()
    {
        var report = _service.Reconstruct(Request(
            Event(1, "ORDER_RECEIVED") with { OccurredAtUtc = Start.AddMinutes(2), ReceivedAtUtc = Start.AddMinutes(3) },
            Event(3, "TRADE_SETTLED") with { OccurredAtUtc = Start.AddMinutes(1), ReceivedAtUtc = Start.AddMinutes(3) }));

        Assert.False(report.Complete);
        Assert.Contains(report.Findings, item => item.Code == "SEQUENCE_GAP");
        Assert.Contains(report.Findings, item => item.Code == "CLOCK_REGRESSION");
        Assert.Contains(report.Findings, item => item.Code == "MISSING_PREDECESSOR");
    }

    [Fact]
    public void Reconstruct_IsDeterministicRegardlessOfInputOrder()
    {
        var events = new[] { Event(1, "ORDER_RECEIVED"), Event(2, "ORDER_CANCELLED") };

        var first = _service.Reconstruct(Request(events));
        var second = _service.Reconstruct(Request(events.Reverse().ToArray()));

        Assert.Equal(first.ChainHeadSha256, second.ChainHeadSha256);
        Assert.Equal(first.Findings, second.Findings);
    }

    [Fact]
    public void Reconstruct_RejectsInvalidPayloadHash()
    {
        Assert.Throws<ArgumentException>(() =>
            _service.Reconstruct(Request(Event(1, "ORDER_RECEIVED") with { PayloadSha256 = "bad" })));
    }

    [Fact]
    public void Reconstruct_ContiguousLifecycleStartingAfterOneIsIncomplete()
    {
        var report = _service.Reconstruct(Request(
            Event(5, "ORDER_RECEIVED"), Event(6, "ORDER_CANCELLED")));

        Assert.False(report.Complete);
        Assert.Contains(report.Findings, item => item.Code == "SEQUENCE_ORIGIN_INVALID");
    }

    [Fact]
    public void Reconstruct_RejectsEventsAfterCancellation()
    {
        var report = _service.Reconstruct(Request(
            Event(1, "ORDER_RECEIVED"), Event(2, "ORDER_CANCELLED"), Event(3, "ORDER_ROUTED")));

        Assert.False(report.Complete);
        Assert.Contains(report.Findings, item => item.Code == "EVENT_AFTER_TERMINAL" && item.EventId == "E3");
    }

    [Fact]
    public void Reconstruct_RejectsMultipleTerminalEvents()
    {
        var report = _service.Reconstruct(Request(
            Event(1, "ORDER_RECEIVED"), Event(2, "ORDER_CANCELLED"), Event(3, "ORDER_REJECTED")));

        Assert.False(report.Complete);
        Assert.Contains(report.Findings, item => item.Code == "MULTIPLE_TERMINAL_EVENTS" && item.EventId == "E3");
    }

    [Fact]
    public void Reconstruct_UnverifiedEvidenceCannotBeComplete()
    {
        var report = _service.Reconstruct(Request(
            Event(1, "ORDER_RECEIVED"), Event(2, "ORDER_CANCELLED")) with
        {
            EvidenceAuthenticityVerified = false
        });

        Assert.False(report.Complete);
        Assert.Contains(report.Findings, item => item.Code == "EVIDENCE_AUTHENTICITY_UNVERIFIED");
    }

    private static TradeReconstructionRequest Request(params TradeLifecycleEvent[] events) => new()
    {
        CorrelationId = "5cfdb02c-2fec-4e72-ae30-adacfc805450",
        CausationId = "drop-copy-batch-001",
        OrderId = "ORDER-001",
        EvidenceAuthenticityVerified = true,
        Events = events
    };

    private static TradeLifecycleEvent Event(long sequence, string type) => new()
    {
        EventId = $"E{sequence}", Sequence = sequence, EventType = type, Source = "drop-copy",
        OccurredAtUtc = Start.AddMinutes(sequence), ReceivedAtUtc = Start.AddMinutes(sequence).AddSeconds(1),
        PayloadSha256 = new string(sequence.ToString("x")[^1], 64)
    };
}