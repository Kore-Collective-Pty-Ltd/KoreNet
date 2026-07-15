using KoreTradeX.Module.Services;
using Xunit;

namespace KoreTradeX.Module.Tests;

public sealed class MarketCreditExposureEvaluatorTests
{
    private static readonly DateTime Now = new(2026, 7, 11, 12, 0, 0, DateTimeKind.Utc);
    private readonly MarketCreditExposureEvaluator _evaluator = new();

    [Fact]
    public void Evaluate_ComputesExactGrossNetPnlAndStress()
    {
        var report = _evaluator.Evaluate(Request(
            Position("P1", "ABC", "CP1", 10m, 90m, 100m),
            Position("P2", "XYZ", "CP2", -5m, 110m, 100m)));
        Assert.Equal(1500m, report.GrossExposure);
        Assert.Equal(500m, report.NetExposure);
        Assert.Equal(150m, report.UnrealizedProfitAndLoss);
        Assert.Equal(2, report.StressResults.Count);
        Assert.True(report.WithinLimits);
    }

    [Fact]
    public void Evaluate_DetectsStaleAndAllLimitBreaches()
    {
        var report = _evaluator.Evaluate(Request(Position("P1", "ABC", "CP1", 20m, 90m, 100m) with
        {
            MarkAsOfUtc = Now.AddMinutes(-5)
        }) with
        {
            Limits = Limits() with
            {
                GrossExposureLimit = 1000m, AbsoluteNetExposureLimit = 1000m,
                CounterpartyExposureLimit = 1000m, InstrumentConcentrationLimit = 1000m
            }
        });
        Assert.False(report.WithinLimits);
        Assert.Contains(report.Findings, item => item.Code == "STALE_OR_FUTURE_MARK");
        Assert.Contains(report.Findings, item => item.Code == "GROSS_LIMIT_EXCEEDED");
        Assert.Contains(report.Findings, item => item.Code == "NET_LIMIT_EXCEEDED");
        Assert.Contains(report.Findings, item => item.Code == "COUNTERPARTY_LIMIT_EXCEEDED");
        Assert.Contains(report.Findings, item => item.Code == "CONCENTRATION_LIMIT_EXCEEDED");
    }

    [Fact]
    public void Evaluate_IsDeterministicAcrossPositionOrder()
    {
        var positions = new[] { Position("P1", "ABC", "CP1", 10m, 90m, 100m), Position("P2", "XYZ", "CP2", -5m, 110m, 100m) };
        var first = _evaluator.Evaluate(Request(positions));
        var second = _evaluator.Evaluate(Request(positions.Reverse().ToArray()));
        Assert.Equal(first.ReportSha256, second.ReportSha256);
    }

    private static MarketCreditExposureRequest Request(params ExposurePosition[] positions) => new()
    {
        CorrelationId = "5cfdb02c-2fec-4e72-ae30-adacfc805450", CausationId = "positions-001",
        EvaluatedAtUtc = Now, Positions = positions, Limits = Limits()
    };
    private static ExposureLimitPolicy Limits() => new()
    {
        GrossExposureLimit = 10000m, AbsoluteNetExposureLimit = 10000m,
        CounterpartyExposureLimit = 10000m, InstrumentConcentrationLimit = 10000m,
        MaximumPriceAge = TimeSpan.FromMinutes(1), StressShocks = [-0.10m, 0.10m]
    };
    private static ExposurePosition Position(string id, string instrument, string counterparty, decimal quantity, decimal cost, decimal mark) => new()
    {
        PositionId = id, InstrumentId = instrument, CounterpartyId = counterparty,
        SignedQuantity = quantity, CostPrice = cost, MarkPrice = mark, MarkAsOfUtc = Now.AddSeconds(-5)
    };
}