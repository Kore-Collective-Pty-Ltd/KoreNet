using KoreTradeX.Module.Services;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreTradeX.Module.Tests;

public sealed class MarketSurveillanceEvaluatorTests
{
    private static readonly DateTime Start = new(2026, 7, 11, 8, 0, 0, DateTimeKind.Utc);
    private static readonly DateTime End = Start.AddHours(8);
    private readonly MarketSurveillanceEvaluator _evaluator = new(NullLogger<MarketSurveillanceEvaluator>.Instance);

    [Fact]
    public void Evaluate_DetectsWashTradeAndMarkingClose()
    {
        var request = EmptyRequest() with
        {
            ReferencePrices = new Dictionary<string, decimal> { ["ABC"] = 100m },
            Trades = [new SurveillanceTrade
            {
                TradeId = "T1", InstrumentId = "ABC", BuyerBeneficialOwnerKoreId = "KID-1",
                SellerBeneficialOwnerKoreId = "KID-1", Quantity = 10m, Price = 103m,
                TimestampUtc = End.AddMinutes(-1)
            }]
        };

        var verdict = _evaluator.Evaluate(request);

        Assert.Contains(verdict.Alerts, alert => alert.Typology == "wash_trade");
        Assert.Contains(verdict.Alerts, alert => alert.Typology == "marking_close");
        Assert.True(verdict.ShadowModeOnly);
    }

    [Fact]
    public void Evaluate_DetectsSpoofingAndLayering()
    {
        var events = new List<SurveillanceOrderEvent>();
        for (var index = 0; index < 3; index++)
        {
            events.Add(Event($"N{index}", $"O{index}", SurveillanceOrderEventType.New, SurveillanceSide.Sell,
                2000m, 100m + index, Start.AddMinutes(index)));
            events.Add(Event($"C{index}", $"O{index}", SurveillanceOrderEventType.Cancel, SurveillanceSide.Sell,
                2000m, 100m + index, Start.AddMinutes(index).AddSeconds(2)));
        }
        events.Add(Event("F1", "BUY-1", SurveillanceOrderEventType.Fill, SurveillanceSide.Buy,
            10m, 99m, Start.AddMinutes(1)));

        var verdict = _evaluator.Evaluate(EmptyRequest() with { OrderEvents = events });

        Assert.Contains(verdict.Alerts, alert => alert.Typology == "spoofing");
        Assert.Contains(verdict.Alerts, alert => alert.Typology == "layering");
    }

    [Fact]
    public void Evaluate_DetectsFrontRunningIndicator()
    {
        var proprietary = Event("P1", "PROP-1", SurveillanceOrderEventType.Fill, SurveillanceSide.Buy,
            10m, 100m, Start.AddMinutes(1)) with { IsProprietary = true, RelatedClientOrderId = "CLIENT-1" };
        var client = Event("CL1", "CLIENT-1", SurveillanceOrderEventType.Fill, SurveillanceSide.Buy,
            100m, 101m, Start.AddMinutes(2));

        var verdict = _evaluator.Evaluate(EmptyRequest() with { OrderEvents = [proprietary, client] });

        Assert.Contains(verdict.Alerts, alert => alert.Typology == "front_running_indicator");
    }

    [Fact]
    public void Evaluate_IsDeterministicRegardlessOfInputOrder()
    {
        var firstTrade = new SurveillanceTrade
        {
            TradeId = "T1", InstrumentId = "ABC", BuyerBeneficialOwnerKoreId = "KID-1",
            SellerBeneficialOwnerKoreId = "KID-1", Quantity = 1m, Price = 100m, TimestampUtc = Start
        };
        var secondTrade = firstTrade with { TradeId = "T2", BuyerBeneficialOwnerKoreId = "KID-2", SellerBeneficialOwnerKoreId = "KID-2" };

        var first = _evaluator.Evaluate(EmptyRequest() with { Trades = [firstTrade, secondTrade] });
        var second = _evaluator.Evaluate(EmptyRequest() with { Trades = [secondTrade, firstTrade] });

        Assert.Equal(first.EvidenceSha256, second.EvidenceSha256);
    }

    private static MarketSurveillanceRequest EmptyRequest() => new()
    {
        CorrelationId = "5cfdb02c-2fec-4e72-ae30-adacfc805450",
        CausationId = "surveillance-batch-001",
        WindowStartUtc = Start,
        WindowEndUtc = End,
        SessionCloseUtc = End,
        ReferencePrices = new Dictionary<string, decimal>(),
        OrderEvents = [],
        Trades = []
    };

    private static SurveillanceOrderEvent Event(
        string eventId, string orderId, SurveillanceOrderEventType type, SurveillanceSide side,
        decimal quantity, decimal price, DateTime timestamp) => new()
    {
        EventId = eventId, OrderId = orderId, AccountKoreId = "KID-ACCOUNT", BeneficialOwnerKoreId = "KID-OWNER",
        InstrumentId = "ABC", EventType = type, Side = side, Quantity = quantity, Price = price, TimestampUtc = timestamp
    };
}