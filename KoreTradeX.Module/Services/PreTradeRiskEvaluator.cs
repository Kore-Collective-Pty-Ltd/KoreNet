using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.Extensions.Logging;

namespace KoreTradeX.Module.Services;

public sealed record PreTradeRiskPolicy
{
    public TimeSpan MaximumMarketDataAge { get; init; } = TimeSpan.FromSeconds(30);
    public decimal FatFingerAverageMultiple { get; init; } = 2m;
    public decimal MaximumPriceDeviationBps { get; init; } = 100m;
    public decimal MaximumSpreadBps { get; init; } = 100m;
    public decimal MaximumConcentrationBps { get; init; } = 500m;
}

public sealed record PreTradeRiskRequest
{
    public required string CorrelationId { get; init; }
    public required string CausationId { get; init; }
    public required string OrderId { get; init; }
    public required string SubjectKoreId { get; init; }
    public required string CounterpartyId { get; init; }
    public required string InstrumentId { get; init; }
    public required SurveillanceSide Side { get; init; }
    public required decimal Quantity { get; init; }
    public required decimal LimitPrice { get; init; }
    public required decimal MarkPrice { get; init; }
    public required decimal BidPrice { get; init; }
    public required decimal AskPrice { get; init; }
    public required DateTime MarketDataAsOfUtc { get; init; }
    public required decimal AverageDailyOrderNotional { get; init; }
    public required decimal AbsoluteMaximumOrderNotional { get; init; }
    public required decimal CurrentCounterpartyExposure { get; init; }
    public required decimal CounterpartyCreditLimit { get; init; }
    public required decimal CurrentInstrumentExposure { get; init; }
    public required decimal PortfolioAum { get; init; }
    public required decimal AbsoluteConcentrationLimit { get; init; }
    public required bool KillSwitchArmed { get; init; }
    public required bool InstrumentRestricted { get; init; }
    public required bool CounterpartySanctioned { get; init; }
}

public sealed record PreTradeRiskFinding
{
    public required string Control { get; init; }
    public required bool Passed { get; init; }
    public required string Reason { get; init; }
    public decimal? ObservedValue { get; init; }
    public decimal? LimitValue { get; init; }
}

public sealed record PreTradeRiskVerdict
{
    public required string EventType { get; init; }
    public required DateTime TimestampUtc { get; init; }
    public required string CorrelationId { get; init; }
    public required string CausationId { get; init; }
    public required string OrderId { get; init; }
    public required string SubjectKoreId { get; init; }
    public required string CounterpartyId { get; init; }
    public required string InstrumentId { get; init; }
    public required SurveillanceSide Side { get; init; }
    public required decimal Quantity { get; init; }
    public required decimal LimitPrice { get; init; }
    public required bool ShadowModeOnly { get; init; }
    public required bool AuthoritativeIssued { get; init; }
    public required bool Allowed { get; init; }
    public required string Decision { get; init; }
    public required decimal OrderNotional { get; init; }
    public required IReadOnlyList<PreTradeRiskFinding> Findings { get; init; }
    public required string PayloadSha256 { get; init; }
}

public interface IPreTradeRiskEvaluator
{
    PreTradeRiskVerdict Evaluate(PreTradeRiskRequest request, PreTradeRiskPolicy? policy = null);
}

public sealed class PreTradeRiskEvaluator : IPreTradeRiskEvaluator
{
    private readonly ILogger<PreTradeRiskEvaluator> _logger;
    private readonly TimeProvider _timeProvider;

    public PreTradeRiskEvaluator(
        ILogger<PreTradeRiskEvaluator> logger,
        TimeProvider? timeProvider = null)
    {
        _logger = logger;
        _timeProvider = timeProvider ?? TimeProvider.System;
    }

    public PreTradeRiskVerdict Evaluate(PreTradeRiskRequest request, PreTradeRiskPolicy? policy = null)
        => EvaluateCore(request, policy);

    private PreTradeRiskVerdict EvaluateCore(
        PreTradeRiskRequest request,
        PreTradeRiskPolicy? policy)
    {
        ArgumentNullException.ThrowIfNull(request);
        policy ??= new PreTradeRiskPolicy();
        Validate(request, policy);
        var evaluatedAt = _timeProvider.GetUtcNow().UtcDateTime;
        var orderNotional = request.Quantity * request.LimitPrice;
        var fatFingerLimit = Math.Min(
            request.AverageDailyOrderNotional * policy.FatFingerAverageMultiple,
            request.AbsoluteMaximumOrderNotional);
        var priceDeviationBps = Math.Abs(request.LimitPrice - request.MarkPrice) / request.MarkPrice * 10000m;
        var spreadBps = (request.AskPrice - request.BidPrice) / request.MarkPrice * 10000m;
        var projectedCredit = request.CurrentCounterpartyExposure + orderNotional;
        var concentrationLimit = Math.Min(
            request.PortfolioAum * policy.MaximumConcentrationBps / 10000m,
            request.AbsoluteConcentrationLimit);
        var projectedConcentration = request.CurrentInstrumentExposure + orderNotional;
        var age = evaluatedAt - request.MarketDataAsOfUtc;

        var findings = new[]
        {
            Finding("kill_switch", !request.KillSwitchArmed, request.KillSwitchArmed ? "KILL_SWITCH_ARMED" : "KILL_SWITCH_CLEAR"),
            Finding("market_data_freshness", age <= policy.MaximumMarketDataAge && age >= TimeSpan.Zero,
                age < TimeSpan.Zero ? "MARKET_DATA_FROM_FUTURE" : age <= policy.MaximumMarketDataAge ? "MARKET_DATA_FRESH" : "MARKET_DATA_STALE",
                (decimal)age.TotalSeconds, (decimal)policy.MaximumMarketDataAge.TotalSeconds),
            Finding("restricted_instrument", !request.InstrumentRestricted,
                request.InstrumentRestricted ? "INSTRUMENT_RESTRICTED" : "INSTRUMENT_ALLOWED"),
            Finding("sanctions", !request.CounterpartySanctioned,
                request.CounterpartySanctioned ? "COUNTERPARTY_SANCTIONED" : "SANCTIONS_CLEAR"),
            Finding("fat_finger", orderNotional <= fatFingerLimit,
                orderNotional <= fatFingerLimit ? "ORDER_SIZE_WITHIN_LIMIT" : "ORDER_SIZE_EXCEEDS_LIMIT",
                orderNotional, fatFingerLimit),
            Finding("price_collar", priceDeviationBps <= policy.MaximumPriceDeviationBps && spreadBps <= policy.MaximumSpreadBps,
                priceDeviationBps > policy.MaximumPriceDeviationBps ? "PRICE_DEVIATION_EXCEEDS_COLLAR" :
                    spreadBps > policy.MaximumSpreadBps ? "MARKET_SPREAD_EXCEEDS_LIMIT" : "PRICE_WITHIN_COLLAR",
                Math.Max(priceDeviationBps, spreadBps), Math.Min(policy.MaximumPriceDeviationBps, policy.MaximumSpreadBps)),
            Finding("counterparty_credit", projectedCredit <= request.CounterpartyCreditLimit,
                projectedCredit <= request.CounterpartyCreditLimit ? "CREDIT_WITHIN_LIMIT" : "CREDIT_LIMIT_EXCEEDED",
                projectedCredit, request.CounterpartyCreditLimit),
            Finding("concentration", projectedConcentration <= concentrationLimit,
                projectedConcentration <= concentrationLimit ? "CONCENTRATION_WITHIN_LIMIT" : "CONCENTRATION_LIMIT_EXCEEDED",
                projectedConcentration, concentrationLimit)
        };
        var allowed = findings.All(finding => finding.Passed);
        var payloadHash = Hash(new
        {
            request.CorrelationId,
            request.CausationId,
            request.OrderId,
            request.SubjectKoreId,
            request.CounterpartyId,
            request.InstrumentId,
            request.Side,
            request.Quantity,
            request.LimitPrice,
            OrderNotional = orderNotional,
            Findings = findings
        });
        var verdict = new PreTradeRiskVerdict
        {
            EventType = "trading.pretrade.risk.evaluated",
            TimestampUtc = evaluatedAt,
            CorrelationId = request.CorrelationId,
            CausationId = request.CausationId,
            OrderId = request.OrderId,
            SubjectKoreId = request.SubjectKoreId,
            CounterpartyId = request.CounterpartyId,
            InstrumentId = request.InstrumentId,
            Side = request.Side,
            Quantity = request.Quantity,
            LimitPrice = request.LimitPrice,
            ShadowModeOnly = true,
            AuthoritativeIssued = false,
            Allowed = allowed,
            Decision = allowed ? "READ_ONLY_RISK_CLEAR" : "READ_ONLY_RISK_BLOCKED",
            OrderNotional = orderNotional,
            Findings = findings,
            PayloadSha256 = payloadHash
        };
        _logger.LogInformation(
            "Pre-trade shadow evaluation {Decision} for order {OrderId}; correlationId={CorrelationId}; payloadSha256={PayloadSha256}",
            verdict.Decision, verdict.OrderId, verdict.CorrelationId, verdict.PayloadSha256);
        return verdict;
    }

    private static PreTradeRiskFinding Finding(
        string control, bool passed, string reason, decimal? observed = null, decimal? limit = null) => new()
    {
        Control = control, Passed = passed, Reason = reason, ObservedValue = observed, LimitValue = limit
    };

    private static void Validate(PreTradeRiskRequest request, PreTradeRiskPolicy policy)
    {
        if (string.IsNullOrWhiteSpace(request.CorrelationId) || string.IsNullOrWhiteSpace(request.CausationId) ||
            string.IsNullOrWhiteSpace(request.OrderId) || string.IsNullOrWhiteSpace(request.SubjectKoreId) ||
            string.IsNullOrWhiteSpace(request.CounterpartyId) || string.IsNullOrWhiteSpace(request.InstrumentId))
            throw new ArgumentException("Correlation, causation, order, KoreID, counterparty and instrument are required");
        if (request.MarketDataAsOfUtc.Kind != DateTimeKind.Utc)
            throw new ArgumentException("Market data timestamp must be UTC");
        var positive = new[]
        {
            request.Quantity, request.LimitPrice, request.MarkPrice, request.BidPrice, request.AskPrice,
            request.AverageDailyOrderNotional, request.AbsoluteMaximumOrderNotional,
            request.CounterpartyCreditLimit, request.PortfolioAum, request.AbsoluteConcentrationLimit
        };
        if (positive.Any(value => value <= 0m) || request.AskPrice < request.BidPrice ||
            request.CurrentCounterpartyExposure < 0m || request.CurrentInstrumentExposure < 0m)
            throw new ArgumentException("Prices, quantities and limits must be positive and exposures non-negative");
        if (policy.MaximumMarketDataAge <= TimeSpan.Zero || policy.FatFingerAverageMultiple <= 0m ||
            policy.MaximumPriceDeviationBps < 0m || policy.MaximumSpreadBps < 0m ||
            policy.MaximumConcentrationBps is <= 0m or > 10000m)
            throw new ArgumentException("Pre-trade policy limits are invalid");
    }

    private static string Hash(object value) => Convert.ToHexString(SHA256.HashData(
        Encoding.UTF8.GetBytes(JsonSerializer.Serialize(value)))).ToLowerInvariant();
}