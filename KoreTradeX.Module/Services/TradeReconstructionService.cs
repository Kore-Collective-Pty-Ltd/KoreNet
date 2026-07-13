using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.Extensions.Logging;

namespace KoreTradeX.Module.Services;

public sealed record TradeLifecycleEvent
{
    public required string EventId { get; init; }
    public required long Sequence { get; init; }
    public required string EventType { get; init; }
    public required string Source { get; init; }
    public required DateTime OccurredAtUtc { get; init; }
    public required DateTime ReceivedAtUtc { get; init; }
    public required string PayloadSha256 { get; init; }
}

public sealed record TradeReconstructionRequest
{
    public required string CorrelationId { get; init; }
    public required string CausationId { get; init; }
    public required string OrderId { get; init; }
    public required bool EvidenceAuthenticityVerified { get; init; }
    public required IReadOnlyList<TradeLifecycleEvent> Events { get; init; }
}

public sealed record ReconstructedTradeEvent
{
    public required TradeLifecycleEvent Event { get; init; }
    public required string PreviousEventSha256 { get; init; }
    public required string EventSha256 { get; init; }
}

public sealed record TradeReconstructionFinding
{
    public required string Code { get; init; }
    public required string Detail { get; init; }
    public string? EventId { get; init; }
}

public sealed record TradeReconstructionReport
{
    public required string EventType { get; init; }
    public required string CorrelationId { get; init; }
    public required string CausationId { get; init; }
    public required string OrderId { get; init; }
    public required bool ShadowModeOnly { get; init; }
    public required bool Complete { get; init; }
    public required IReadOnlyList<ReconstructedTradeEvent> Timeline { get; init; }
    public required IReadOnlyList<TradeReconstructionFinding> Findings { get; init; }
    public required string ChainHeadSha256 { get; init; }
}

public interface ITradeReconstructionService
{
    TradeReconstructionReport Reconstruct(TradeReconstructionRequest request);
}

public sealed class TradeReconstructionService : ITradeReconstructionService
{
    private static readonly HashSet<string> TerminalEvents = new(StringComparer.Ordinal)
    {
        "ORDER_REJECTED", "ORDER_CANCELLED", "TRADE_SETTLED"
    };
    private readonly ILogger<TradeReconstructionService> _logger;

    public TradeReconstructionService(ILogger<TradeReconstructionService> logger) => _logger = logger;

    public TradeReconstructionReport Reconstruct(TradeReconstructionRequest request)
    {
        ArgumentNullException.ThrowIfNull(request);
        Validate(request);
        var ordered = request.Events.OrderBy(item => item.Sequence)
            .ThenBy(item => item.OccurredAtUtc).ThenBy(item => item.EventId, StringComparer.Ordinal).ToArray();
        var findings = new List<TradeReconstructionFinding>();
        if (!request.EvidenceAuthenticityVerified)
            findings.Add(Finding("EVIDENCE_AUTHENTICITY_UNVERIFIED",
                "Lifecycle evidence was not verified by an authoritative event-store adapter"));
        foreach (var duplicate in ordered.GroupBy(item => item.EventId, StringComparer.Ordinal).Where(group => group.Count() > 1))
            findings.Add(Finding("DUPLICATE_EVENT_ID", $"Event ID {duplicate.Key} appears more than once", duplicate.Key));
        foreach (var duplicate in ordered.GroupBy(item => item.Sequence).Where(group => group.Count() > 1))
            findings.Add(Finding("DUPLICATE_SEQUENCE", $"Sequence {duplicate.Key} appears more than once"));
        if (ordered.Length > 0 && ordered[0].Sequence != 1)
            findings.Add(Finding("SEQUENCE_ORIGIN_INVALID", $"Lifecycle must begin at sequence 1, found {ordered[0].Sequence}", ordered[0].EventId));
        for (var index = 1; index < ordered.Length; index++)
        {
            if (ordered[index].Sequence != ordered[index - 1].Sequence + 1)
                findings.Add(Finding("SEQUENCE_GAP", $"Expected sequence {ordered[index - 1].Sequence + 1} before {ordered[index].Sequence}", ordered[index].EventId));
            if (ordered[index].OccurredAtUtc < ordered[index - 1].OccurredAtUtc)
                findings.Add(Finding("CLOCK_REGRESSION", "Occurred timestamp regressed after sequence ordering", ordered[index].EventId));
        }
        if (ordered.Length == 0 || ordered[0].EventType != "ORDER_RECEIVED")
            findings.Add(Finding("MISSING_ORDER_RECEIVED", "Lifecycle must begin with ORDER_RECEIVED"));
        CheckPredecessor(ordered, findings, "ORDER_ROUTED", "PRE_TRADE_APPROVED");
        CheckPredecessor(ordered, findings, "TRADE_FILLED", "ORDER_ROUTED");
        CheckPredecessor(ordered, findings, "TRADE_CONFIRMED", "TRADE_FILLED");
        CheckPredecessor(ordered, findings, "TRADE_SETTLED", "TRADE_CONFIRMED");
        var firstTerminalIndex = Array.FindIndex(ordered, item => TerminalEvents.Contains(item.EventType));
        if (firstTerminalIndex >= 0)
        {
            foreach (var item in ordered.Skip(firstTerminalIndex + 1))
                findings.Add(Finding("EVENT_AFTER_TERMINAL", $"{item.EventType} occurred after terminal event {ordered[firstTerminalIndex].EventType}", item.EventId));
            foreach (var item in ordered.Skip(firstTerminalIndex + 1).Where(item => TerminalEvents.Contains(item.EventType)))
                findings.Add(Finding("MULTIPLE_TERMINAL_EVENTS", $"Additional terminal event {item.EventType} follows {ordered[firstTerminalIndex].EventType}", item.EventId));
        }
        if (ordered.Length > 0 && !TerminalEvents.Contains(ordered[^1].EventType))
            findings.Add(Finding("MISSING_TERMINAL_EVENT", "Lifecycle has no terminal rejected, cancelled or settled event", ordered[^1].EventId));

        var timeline = new List<ReconstructedTradeEvent>();
        var previous = new string('0', 64);
        foreach (var item in ordered)
        {
            var eventHash = Hash(new
            {
                request.OrderId,
                request.EvidenceAuthenticityVerified,
                item.EventId,
                item.Sequence,
                item.EventType,
                item.Source,
                item.OccurredAtUtc,
                item.ReceivedAtUtc,
                item.PayloadSha256,
                PreviousEventSha256 = previous
            });
            timeline.Add(new ReconstructedTradeEvent
            {
                Event = item, PreviousEventSha256 = previous, EventSha256 = eventHash
            });
            previous = eventHash;
        }
        var orderedFindings = findings.OrderBy(item => item.Code, StringComparer.Ordinal)
            .ThenBy(item => item.EventId, StringComparer.Ordinal).ToArray();
        var report = new TradeReconstructionReport
        {
            EventType = "trading.lifecycle.reconstructed",
            CorrelationId = request.CorrelationId,
            CausationId = request.CausationId,
            OrderId = request.OrderId,
            ShadowModeOnly = true,
            Complete = orderedFindings.Length == 0,
            Timeline = timeline,
            Findings = orderedFindings,
            ChainHeadSha256 = previous
        };
        _logger.LogInformation(
            "Trade reconstruction complete={Complete} for {OrderId}; findings={FindingCount}; correlationId={CorrelationId}; chainHead={ChainHead}",
            report.Complete, report.OrderId, report.Findings.Count, report.CorrelationId, report.ChainHeadSha256);
        return report;
    }

    private static void CheckPredecessor(
        IReadOnlyList<TradeLifecycleEvent> events,
        ICollection<TradeReconstructionFinding> findings,
        string eventType,
        string requiredPredecessor)
    {
        foreach (var item in events.Where(item => item.EventType == eventType))
        {
            if (!events.Any(candidate => candidate.Sequence < item.Sequence && candidate.EventType == requiredPredecessor))
                findings.Add(Finding("MISSING_PREDECESSOR", $"{eventType} requires prior {requiredPredecessor}", item.EventId));
        }
    }

    private static TradeReconstructionFinding Finding(string code, string detail, string? eventId = null) => new()
    {
        Code = code, Detail = detail, EventId = eventId
    };

    private static void Validate(TradeReconstructionRequest request)
    {
        if (string.IsNullOrWhiteSpace(request.CorrelationId) || string.IsNullOrWhiteSpace(request.CausationId) ||
            string.IsNullOrWhiteSpace(request.OrderId))
            throw new ArgumentException("Correlation, causation and order IDs are required");
        if (request.Events.Any(item => item.Sequence < 1 || string.IsNullOrWhiteSpace(item.EventId) ||
            string.IsNullOrWhiteSpace(item.EventType) || string.IsNullOrWhiteSpace(item.Source) ||
            item.OccurredAtUtc.Kind != DateTimeKind.Utc || item.ReceivedAtUtc.Kind != DateTimeKind.Utc ||
            item.ReceivedAtUtc < item.OccurredAtUtc || !System.Text.RegularExpressions.Regex.IsMatch(item.PayloadSha256, "^[a-f0-9]{64}$")))
            throw new ArgumentException("Lifecycle events contain invalid sequence, identity, UTC timestamp or payload hash");
    }

    private static string Hash(object value) => Convert.ToHexString(SHA256.HashData(
        Encoding.UTF8.GetBytes(JsonSerializer.Serialize(value)))).ToLowerInvariant();
}