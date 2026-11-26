using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.Extensions.Logging;

namespace KoreTradeX.Module.Services;

public enum SurveillanceSide { Buy, Sell }
public enum SurveillanceOrderEventType { New, Cancel, Fill }

public sealed record SurveillanceOrderEvent
{
    public required string EventId { get; init; }
    public required string OrderId { get; init; }
    public required string AccountKoreId { get; init; }
    public required string BeneficialOwnerKoreId { get; init; }
    public required string InstrumentId { get; init; }
    public required SurveillanceOrderEventType EventType { get; init; }
    public required SurveillanceSide Side { get; init; }
    public required decimal Quantity { get; init; }
    public required decimal Price { get; init; }
    public required DateTime TimestampUtc { get; init; }
    public bool IsProprietary { get; init; }
    public string? RelatedClientOrderId { get; init; }
}

public sealed record SurveillanceTrade
{
    public required string TradeId { get; init; }
    public required string InstrumentId { get; init; }
    public required string BuyerBeneficialOwnerKoreId { get; init; }
    public required string SellerBeneficialOwnerKoreId { get; init; }
    public required decimal Quantity { get; init; }
    public required decimal Price { get; init; }
    public required DateTime TimestampUtc { get; init; }
}

public sealed record MarketSurveillancePolicy
{
    public decimal LargeOrderNotional { get; init; } = 100000m;
    public TimeSpan SpoofingLifetime { get; init; } = TimeSpan.FromSeconds(10);
    public TimeSpan InfluenceWindow { get; init; } = TimeSpan.FromMinutes(2);
    public int LayeringOrderCount { get; init; } = 3;
    public TimeSpan LayeringWindow { get; init; } = TimeSpan.FromMinutes(5);
    public TimeSpan FrontRunningWindow { get; init; } = TimeSpan.FromMinutes(5);
    public TimeSpan CloseWindow { get; init; } = TimeSpan.FromMinutes(5);
    public decimal ClosingPriceDeviationBps { get; init; } = 100m;
}

public sealed record MarketSurveillanceRequest
{
    public required string CorrelationId { get; init; }
    public required string CausationId { get; init; }
    public required DateTime WindowStartUtc { get; init; }
    public required DateTime WindowEndUtc { get; init; }
    public required DateTime SessionCloseUtc { get; init; }
    public required IReadOnlyDictionary<string, decimal> ReferencePrices { get; init; }
    public required IReadOnlyList<SurveillanceOrderEvent> OrderEvents { get; init; }
    public required IReadOnlyList<SurveillanceTrade> Trades { get; init; }
}

public sealed record MarketSurveillanceAlert
{
    public required string Typology { get; init; }
    public required string Severity { get; init; }
    public required string SubjectKoreId { get; init; }
    public required string InstrumentId { get; init; }
    public required string Reason { get; init; }
    public required IReadOnlyList<string> EvidenceIds { get; init; }
}

public sealed record MarketSurveillanceVerdict
{
    public required string EventType { get; init; }
    public required string CorrelationId { get; init; }
    public required string CausationId { get; init; }
    public required DateTime TimestampUtc { get; init; }
    public required bool ShadowModeOnly { get; init; }
    public required IReadOnlyList<MarketSurveillanceAlert> Alerts { get; init; }
    public required string EvidenceSha256 { get; init; }
}

public interface IMarketSurveillanceEvaluator
{
    MarketSurveillanceVerdict Evaluate(MarketSurveillanceRequest request, MarketSurveillancePolicy? policy = null);
}

public sealed class MarketSurveillanceEvaluator : IMarketSurveillanceEvaluator
{
    private readonly ILogger<MarketSurveillanceEvaluator> _logger;

    public MarketSurveillanceEvaluator(ILogger<MarketSurveillanceEvaluator> logger) => _logger = logger;

    public MarketSurveillanceVerdict Evaluate(
        MarketSurveillanceRequest request,
        MarketSurveillancePolicy? policy = null)
    {
        ArgumentNullException.ThrowIfNull(request);
        policy ??= new MarketSurveillancePolicy();
        Validate(request, policy);
        var orders = request.OrderEvents
            .Where(item => item.TimestampUtc >= request.WindowStartUtc && item.TimestampUtc <= request.WindowEndUtc)
            .OrderBy(item => item.TimestampUtc).ThenBy(item => item.EventId, StringComparer.Ordinal).ToArray();
        var trades = request.Trades
            .Where(item => item.TimestampUtc >= request.WindowStartUtc && item.TimestampUtc <= request.WindowEndUtc)
            .OrderBy(item => item.TimestampUtc).ThenBy(item => item.TradeId, StringComparer.Ordinal).ToArray();
        var alerts = new List<MarketSurveillanceAlert>();

        alerts.AddRange(DetectWashTrades(trades));
        alerts.AddRange(DetectSpoofing(orders, policy));
        alerts.AddRange(DetectLayering(orders, policy));
        alerts.AddRange(DetectFrontRunning(orders, policy));
        alerts.AddRange(DetectMarkingClose(trades, request, policy));
        var orderedAlerts = alerts
            .OrderBy(alert => alert.Typology, StringComparer.Ordinal)
            .ThenBy(alert => alert.SubjectKoreId, StringComparer.Ordinal)
            .ThenBy(alert => alert.InstrumentId, StringComparer.Ordinal)
            .ThenBy(alert => string.Join("|", alert.EvidenceIds), StringComparer.Ordinal)
            .ToArray();
        var hash = Hash(new
        {
            request.CorrelationId,
            request.CausationId,
            request.WindowStartUtc,
            request.WindowEndUtc,
            Alerts = orderedAlerts
        });
        var verdict = new MarketSurveillanceVerdict
        {
            EventType = "trading.surveillance.evaluated",
            CorrelationId = request.CorrelationId,
            CausationId = request.CausationId,
            TimestampUtc = request.WindowEndUtc,
            ShadowModeOnly = true,
            Alerts = orderedAlerts,
            EvidenceSha256 = hash
        };
        _logger.LogInformation(
            "Market surveillance shadow evaluation produced {AlertCount} alerts; correlationId={CorrelationId}; evidenceSha256={EvidenceSha256}",
            verdict.Alerts.Count, verdict.CorrelationId, verdict.EvidenceSha256);
        return verdict;
    }

    private static IEnumerable<MarketSurveillanceAlert> DetectWashTrades(IEnumerable<SurveillanceTrade> trades) =>
        trades.Where(trade => trade.BuyerBeneficialOwnerKoreId == trade.SellerBeneficialOwnerKoreId)
            .Select(trade => Alert("wash_trade", "CRITICAL", trade.BuyerBeneficialOwnerKoreId,
                trade.InstrumentId, "SAME_BENEFICIAL_OWNER_BOTH_SIDES", trade.TradeId));

    private static IEnumerable<MarketSurveillanceAlert> DetectSpoofing(
        IReadOnlyList<SurveillanceOrderEvent> orders,
        MarketSurveillancePolicy policy)
    {
        foreach (var group in orders.GroupBy(item => item.OrderId, StringComparer.Ordinal))
        {
            var placed = group.FirstOrDefault(item => item.EventType == SurveillanceOrderEventType.New);
            var cancelled = group.FirstOrDefault(item => item.EventType == SurveillanceOrderEventType.Cancel);
            if (placed is null || cancelled is null || cancelled.TimestampUtc - placed.TimestampUtc > policy.SpoofingLifetime ||
                placed.Quantity * placed.Price < policy.LargeOrderNotional) continue;
            var oppositeFill = orders.FirstOrDefault(item =>
                item.BeneficialOwnerKoreId == placed.BeneficialOwnerKoreId && item.InstrumentId == placed.InstrumentId &&
                item.Side != placed.Side && item.EventType == SurveillanceOrderEventType.Fill &&
                item.TimestampUtc >= cancelled.TimestampUtc && item.TimestampUtc <= cancelled.TimestampUtc + policy.InfluenceWindow);
            if (oppositeFill is not null)
                yield return Alert("spoofing", "HIGH", placed.BeneficialOwnerKoreId, placed.InstrumentId,
                    "LARGE_ORDER_CANCELLED_BEFORE_OPPOSITE_FILL", placed.EventId, cancelled.EventId, oppositeFill.EventId);
        }
    }

    private static IEnumerable<MarketSurveillanceAlert> DetectLayering(
        IReadOnlyList<SurveillanceOrderEvent> orders,
        MarketSurveillancePolicy policy)
    {
        var cancelledLarge = orders.Where(item => item.EventType == SurveillanceOrderEventType.Cancel &&
            item.Quantity * item.Price >= policy.LargeOrderNotional);
        foreach (var group in cancelledLarge.GroupBy(item =>
                     (item.BeneficialOwnerKoreId, item.InstrumentId, item.Side)))
        {
            var events = group.OrderBy(item => item.TimestampUtc).ToArray();
            if (events.Length < policy.LayeringOrderCount ||
                events[^1].TimestampUtc - events[0].TimestampUtc > policy.LayeringWindow ||
                events.Select(item => item.Price).Distinct().Count() < policy.LayeringOrderCount) continue;
            yield return Alert("layering", "HIGH", group.Key.BeneficialOwnerKoreId, group.Key.InstrumentId,
                "MULTIPLE_LARGE_CANCELLED_PRICE_LEVELS", events.Select(item => item.EventId).ToArray());
        }
    }

    private static IEnumerable<MarketSurveillanceAlert> DetectFrontRunning(
        IReadOnlyList<SurveillanceOrderEvent> orders,
        MarketSurveillancePolicy policy)
    {
        foreach (var proprietary in orders.Where(item => item.IsProprietary &&
                     item.EventType == SurveillanceOrderEventType.Fill && item.RelatedClientOrderId is not null))
        {
            var client = orders.FirstOrDefault(item => item.OrderId == proprietary.RelatedClientOrderId &&
                !item.IsProprietary && item.EventType == SurveillanceOrderEventType.Fill &&
                item.InstrumentId == proprietary.InstrumentId && item.Side == proprietary.Side &&
                item.TimestampUtc >= proprietary.TimestampUtc &&
                item.TimestampUtc <= proprietary.TimestampUtc + policy.FrontRunningWindow);
            if (client is not null)
                yield return Alert("front_running_indicator", "CRITICAL", proprietary.BeneficialOwnerKoreId,
                    proprietary.InstrumentId, "PROPRIETARY_FILL_PRECEDED_RELATED_CLIENT_FILL",
                    proprietary.EventId, client.EventId);
        }
    }

    private static IEnumerable<MarketSurveillanceAlert> DetectMarkingClose(
        IEnumerable<SurveillanceTrade> trades,
        MarketSurveillanceRequest request,
        MarketSurveillancePolicy policy)
    {
        foreach (var trade in trades.Where(item => item.TimestampUtc >= request.SessionCloseUtc - policy.CloseWindow &&
                     item.TimestampUtc <= request.SessionCloseUtc))
        {
            if (!request.ReferencePrices.TryGetValue(trade.InstrumentId, out var reference) || reference <= 0m)
                continue;
            var deviation = Math.Abs(trade.Price - reference) / reference * 10000m;
            if (deviation > policy.ClosingPriceDeviationBps)
                yield return Alert("marking_close", "HIGH", trade.BuyerBeneficialOwnerKoreId, trade.InstrumentId,
                    "CLOSE_WINDOW_PRICE_DEVIATION", trade.TradeId);
        }
    }

    private static MarketSurveillanceAlert Alert(
        string typology, string severity, string subject, string instrument, string reason, params string[] evidence) => new()
    {
        Typology = typology,
        Severity = severity,
        SubjectKoreId = subject,
        InstrumentId = instrument,
        Reason = reason,
        EvidenceIds = evidence.OrderBy(id => id, StringComparer.Ordinal).ToArray()
    };

    private static void Validate(MarketSurveillanceRequest request, MarketSurveillancePolicy policy)
    {
        if (string.IsNullOrWhiteSpace(request.CorrelationId) || string.IsNullOrWhiteSpace(request.CausationId))
            throw new ArgumentException("Correlation and causation IDs are required");
        if (new[] { request.WindowStartUtc, request.WindowEndUtc, request.SessionCloseUtc }
            .Any(value => value.Kind != DateTimeKind.Utc) || request.WindowStartUtc >= request.WindowEndUtc)
            throw new ArgumentException("Surveillance windows must be valid UTC timestamps");
        if (policy.LargeOrderNotional <= 0m || policy.SpoofingLifetime <= TimeSpan.Zero ||
            policy.InfluenceWindow <= TimeSpan.Zero || policy.LayeringOrderCount < 2 ||
            policy.LayeringWindow <= TimeSpan.Zero || policy.FrontRunningWindow <= TimeSpan.Zero ||
            policy.CloseWindow <= TimeSpan.Zero || policy.ClosingPriceDeviationBps < 0m)
            throw new ArgumentException("Surveillance policy is invalid");
        if (request.OrderEvents.Any(item => item.TimestampUtc.Kind != DateTimeKind.Utc || item.Quantity <= 0m ||
                item.Price <= 0m || string.IsNullOrWhiteSpace(item.EventId) || string.IsNullOrWhiteSpace(item.OrderId) ||
                string.IsNullOrWhiteSpace(item.BeneficialOwnerKoreId) || string.IsNullOrWhiteSpace(item.InstrumentId)) ||
            request.Trades.Any(item => item.TimestampUtc.Kind != DateTimeKind.Utc || item.Quantity <= 0m ||
                item.Price <= 0m || string.IsNullOrWhiteSpace(item.TradeId) ||
                string.IsNullOrWhiteSpace(item.BuyerBeneficialOwnerKoreId) ||
                string.IsNullOrWhiteSpace(item.SellerBeneficialOwnerKoreId) || string.IsNullOrWhiteSpace(item.InstrumentId)))
            throw new ArgumentException("Surveillance events contain invalid identity, timestamp or financial values");
    }

    private static string Hash(object value) => Convert.ToHexString(SHA256.HashData(
        Encoding.UTF8.GetBytes(JsonSerializer.Serialize(value)))).ToLowerInvariant();
}