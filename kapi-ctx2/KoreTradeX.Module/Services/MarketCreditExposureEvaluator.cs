using System.Security.Cryptography;
using System.Text;
using System.Text.Json;

namespace KoreTradeX.Module.Services;

public sealed record ExposurePosition
{
    public required string PositionId { get; init; }
    public required string InstrumentId { get; init; }
    public required string CounterpartyId { get; init; }
    public required decimal SignedQuantity { get; init; }
    public required decimal CostPrice { get; init; }
    public required decimal MarkPrice { get; init; }
    public required DateTime MarkAsOfUtc { get; init; }
}

public sealed record ExposureLimitPolicy
{
    public required decimal GrossExposureLimit { get; init; }
    public required decimal AbsoluteNetExposureLimit { get; init; }
    public required decimal CounterpartyExposureLimit { get; init; }
    public required decimal InstrumentConcentrationLimit { get; init; }
    public required TimeSpan MaximumPriceAge { get; init; }
    public IReadOnlyList<decimal> StressShocks { get; init; } = [-0.10m, 0.10m];
}

public sealed record MarketCreditExposureRequest
{
    public required string CorrelationId { get; init; }
    public required string CausationId { get; init; }
    public required DateTime EvaluatedAtUtc { get; init; }
    public required IReadOnlyList<ExposurePosition> Positions { get; init; }
    public required ExposureLimitPolicy Limits { get; init; }
}

public sealed record ExposureFinding(string Code, string SubjectId, decimal Observed, decimal Limit);
public sealed record StressExposureResult(decimal Shock, decimal PortfolioValue, decimal ProfitAndLoss);

public sealed record MarketCreditExposureReport
{
    public required string EventType { get; init; }
    public required string CorrelationId { get; init; }
    public required string CausationId { get; init; }
    public required DateTime TimestampUtc { get; init; }
    public required bool ShadowModeOnly { get; init; }
    public required bool WithinLimits { get; init; }
    public required decimal GrossExposure { get; init; }
    public required decimal NetExposure { get; init; }
    public required decimal UnrealizedProfitAndLoss { get; init; }
    public required IReadOnlyDictionary<string, decimal> CounterpartyExposure { get; init; }
    public required IReadOnlyDictionary<string, decimal> InstrumentExposure { get; init; }
    public required IReadOnlyList<StressExposureResult> StressResults { get; init; }
    public required IReadOnlyList<ExposureFinding> Findings { get; init; }
    public required string ReportSha256 { get; init; }
}

public sealed class MarketCreditExposureEvaluator
{
    public MarketCreditExposureReport Evaluate(MarketCreditExposureRequest request)
    {
        ArgumentNullException.ThrowIfNull(request);
        Validate(request);
        var findings = new List<ExposureFinding>();
        foreach (var position in request.Positions.Where(item =>
                     item.MarkAsOfUtc > request.EvaluatedAtUtc || request.EvaluatedAtUtc - item.MarkAsOfUtc > request.Limits.MaximumPriceAge))
            findings.Add(new("STALE_OR_FUTURE_MARK", position.PositionId,
                (decimal)(request.EvaluatedAtUtc - position.MarkAsOfUtc).TotalSeconds,
                (decimal)request.Limits.MaximumPriceAge.TotalSeconds));
        var values = request.Positions.ToDictionary(
            item => item.PositionId, item => item.SignedQuantity * item.MarkPrice, StringComparer.Ordinal);
        var gross = values.Values.Sum(value => Math.Abs(value));
        var net = values.Values.Sum();
        var pnl = request.Positions.Sum(item => item.SignedQuantity * (item.MarkPrice - item.CostPrice));
        var counterparties = new SortedDictionary<string, decimal>(StringComparer.Ordinal);
        foreach (var group in request.Positions.GroupBy(item => item.CounterpartyId, StringComparer.Ordinal))
            counterparties[group.Key] = group.Sum(item => Math.Abs(values[item.PositionId]));
        var instruments = new SortedDictionary<string, decimal>(StringComparer.Ordinal);
        foreach (var group in request.Positions.GroupBy(item => item.InstrumentId, StringComparer.Ordinal))
            instruments[group.Key] = group.Sum(item => Math.Abs(values[item.PositionId]));
        if (gross > request.Limits.GrossExposureLimit)
            findings.Add(new("GROSS_LIMIT_EXCEEDED", "portfolio", gross, request.Limits.GrossExposureLimit));
        if (Math.Abs(net) > request.Limits.AbsoluteNetExposureLimit)
            findings.Add(new("NET_LIMIT_EXCEEDED", "portfolio", Math.Abs(net), request.Limits.AbsoluteNetExposureLimit));
        findings.AddRange(counterparties.Where(item => item.Value > request.Limits.CounterpartyExposureLimit)
            .Select(item => new ExposureFinding("COUNTERPARTY_LIMIT_EXCEEDED", item.Key, item.Value, request.Limits.CounterpartyExposureLimit)));
        findings.AddRange(instruments.Where(item => item.Value > request.Limits.InstrumentConcentrationLimit)
            .Select(item => new ExposureFinding("CONCENTRATION_LIMIT_EXCEEDED", item.Key, item.Value, request.Limits.InstrumentConcentrationLimit)));
        var currentPortfolioValue = net;
        var stress = request.Limits.StressShocks.Order().Select(shock =>
        {
            var stressed = request.Positions.Sum(item => item.SignedQuantity * item.MarkPrice * (1m + shock));
            return new StressExposureResult(shock, stressed, stressed - currentPortfolioValue);
        }).ToArray();
        var ordered = findings.OrderBy(item => item.Code, StringComparer.Ordinal).ThenBy(item => item.SubjectId, StringComparer.Ordinal).ToArray();
        var hash = Hash(new
        {
            request.CorrelationId, request.CausationId, request.EvaluatedAtUtc,
            Gross = gross, Net = net, Pnl = pnl, Counterparties = counterparties,
            Instruments = instruments, Stress = stress, Findings = ordered
        });
        return new MarketCreditExposureReport
        {
            EventType = "trading.exposure.evaluated", CorrelationId = request.CorrelationId,
            CausationId = request.CausationId, TimestampUtc = request.EvaluatedAtUtc, ShadowModeOnly = true,
            WithinLimits = ordered.Length == 0, GrossExposure = gross, NetExposure = net,
            UnrealizedProfitAndLoss = pnl, CounterpartyExposure = counterparties,
            InstrumentExposure = instruments, StressResults = stress, Findings = ordered, ReportSha256 = hash
        };
    }

    private static void Validate(MarketCreditExposureRequest request)
    {
        if (string.IsNullOrWhiteSpace(request.CorrelationId) || string.IsNullOrWhiteSpace(request.CausationId) ||
            request.EvaluatedAtUtc.Kind != DateTimeKind.Utc || request.Positions.Count == 0)
            throw new ArgumentException("Correlation, causation, UTC evaluation time and positions are required");
        var limits = request.Limits;
        if (limits.GrossExposureLimit <= 0m || limits.AbsoluteNetExposureLimit <= 0m ||
            limits.CounterpartyExposureLimit <= 0m || limits.InstrumentConcentrationLimit <= 0m ||
            limits.MaximumPriceAge <= TimeSpan.Zero || limits.StressShocks.Any(shock => shock <= -1m))
            throw new ArgumentException("Exposure limits or stress shocks are invalid");
        if (request.Positions.Select(item => item.PositionId).Distinct(StringComparer.Ordinal).Count() != request.Positions.Count ||
            request.Positions.Any(item => string.IsNullOrWhiteSpace(item.PositionId) ||
                string.IsNullOrWhiteSpace(item.InstrumentId) || string.IsNullOrWhiteSpace(item.CounterpartyId) ||
                item.SignedQuantity == 0m || item.CostPrice <= 0m || item.MarkPrice <= 0m ||
                item.MarkAsOfUtc.Kind != DateTimeKind.Utc))
            throw new ArgumentException("Position identity, financial values or UTC marks are invalid");
    }
    private static string Hash(object value) => Convert.ToHexString(SHA256.HashData(
        Encoding.UTF8.GetBytes(JsonSerializer.Serialize(value)))).ToLowerInvariant();
}