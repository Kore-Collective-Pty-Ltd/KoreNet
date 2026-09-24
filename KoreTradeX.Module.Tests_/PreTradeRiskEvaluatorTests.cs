using KoreTradeX.Module.Services;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreTradeX.Module.Tests;

public sealed class PreTradeRiskEvaluatorTests
{
    private static readonly DateTime Now = new(2026, 7, 11, 12, 0, 0, DateTimeKind.Utc);
    private readonly PreTradeRiskEvaluator _evaluator = new(
        NullLogger<PreTradeRiskEvaluator>.Instance,
        new FixedTimeProvider(new DateTimeOffset(Now)));

    [Fact]
    public void Evaluate_HealthyOrderPassesAllEightControlsReadOnly()
    {
        var verdict = _evaluator.Evaluate(ValidRequest());

        Assert.True(verdict.Allowed);
        Assert.True(verdict.ShadowModeOnly);
        Assert.Equal("READ_ONLY_RISK_CLEAR", verdict.Decision);
        Assert.False(verdict.AuthoritativeIssued);
        Assert.Equal(8, verdict.Findings.Count);
        Assert.All(verdict.Findings, finding => Assert.True(finding.Passed));
        Assert.Equal(64, verdict.PayloadSha256.Length);
    }

    [Fact]
    public void Evaluate_StaleSanctionedRestrictedOrderFailsClosed()
    {
        var request = ValidRequest() with
        {
            MarketDataAsOfUtc = Now.AddMinutes(-1),
            CounterpartySanctioned = true,
            InstrumentRestricted = true,
            KillSwitchArmed = true
        };

        var verdict = _evaluator.Evaluate(request);

        Assert.False(verdict.Allowed);
        Assert.Equal("READ_ONLY_RISK_BLOCKED", verdict.Decision);
        Assert.Contains(verdict.Findings, finding => finding.Reason == "KILL_SWITCH_ARMED");
        Assert.Contains(verdict.Findings, finding => finding.Reason == "MARKET_DATA_STALE");
        Assert.Contains(verdict.Findings, finding => finding.Reason == "COUNTERPARTY_SANCTIONED");
        Assert.Contains(verdict.Findings, finding => finding.Reason == "INSTRUMENT_RESTRICTED");
    }

    [Fact]
    public void Evaluate_BlocksFatFingerPriceCreditAndConcentrationBreaches()
    {
        var request = ValidRequest() with
        {
            Quantity = 1000m,
            LimitPrice = 120m,
            CurrentCounterpartyExposure = 95000m,
            CounterpartyCreditLimit = 100000m,
            CurrentInstrumentExposure = 49000m,
            AbsoluteConcentrationLimit = 50000m
        };

        var verdict = _evaluator.Evaluate(request);

        Assert.False(verdict.Allowed);
        Assert.Contains(verdict.Findings, finding => finding.Control == "fat_finger" && !finding.Passed);
        Assert.Contains(verdict.Findings, finding => finding.Control == "price_collar" && !finding.Passed);
        Assert.Contains(verdict.Findings, finding => finding.Control == "counterparty_credit" && !finding.Passed);
        Assert.Contains(verdict.Findings, finding => finding.Control == "concentration" && !finding.Passed);
    }

    [Fact]
    public void Evaluate_ProducesDeterministicProofForSameInputsAndTime()
    {
        var first = _evaluator.Evaluate(ValidRequest());
        var second = _evaluator.Evaluate(ValidRequest());

        Assert.Equal(first.PayloadSha256, second.PayloadSha256);
    }

    [Fact]
    public void Evaluate_RejectsNonUtcOrNonPositiveFinancialInputs()
    {
        Assert.Throws<ArgumentException>(() => _evaluator.Evaluate(
            ValidRequest() with { MarketDataAsOfUtc = DateTime.SpecifyKind(Now, DateTimeKind.Unspecified) }));
        Assert.Throws<ArgumentException>(() => _evaluator.Evaluate(ValidRequest() with { Quantity = 0m }));
    }

    [Fact]
    public void Evaluate_ReevaluationNeverIssuesApprovalAuthority()
    {
        var evaluator = new PreTradeRiskEvaluator(
            NullLogger<PreTradeRiskEvaluator>.Instance,
            new FixedTimeProvider(new DateTimeOffset(Now)));
        var request = ValidRequest();

        var first = evaluator.Evaluate(request);
        var replay = evaluator.Evaluate(request);
        var secondOrder = evaluator.Evaluate(request with { OrderId = "ORDER-002" });

        Assert.Equal(first.PayloadSha256, replay.PayloadSha256);
        Assert.False(first.AuthoritativeIssued);
        Assert.False(replay.AuthoritativeIssued);
        Assert.False(secondOrder.AuthoritativeIssued);
        Assert.Equal("ORDER-002", secondOrder.OrderId);
    }

    private static PreTradeRiskRequest ValidRequest() => new()
    {
        CorrelationId = "5cfdb02c-2fec-4e72-ae30-adacfc805450",
        CausationId = "order-request-001",
        OrderId = "ORDER-001",
        SubjectKoreId = "KID-0123456789ABCD",
        CounterpartyId = "CP-001",
        InstrumentId = "ZAR-USD",
        Side = SurveillanceSide.Buy,
        Quantity = 10m,
        LimitPrice = 100m,
        MarkPrice = 100m,
        BidPrice = 99.75m,
        AskPrice = 100.25m,
        MarketDataAsOfUtc = Now.AddSeconds(-5),
        AverageDailyOrderNotional = 10000m,
        AbsoluteMaximumOrderNotional = 50000m,
        CurrentCounterpartyExposure = 10000m,
        CounterpartyCreditLimit = 100000m,
        CurrentInstrumentExposure = 5000m,
        PortfolioAum = 1000000m,
        AbsoluteConcentrationLimit = 100000m,
        KillSwitchArmed = false,
        InstrumentRestricted = false,
        CounterpartySanctioned = false
    };

    private sealed class FixedTimeProvider(DateTimeOffset value) : TimeProvider
    {
        public override DateTimeOffset GetUtcNow() => value;
    }
}