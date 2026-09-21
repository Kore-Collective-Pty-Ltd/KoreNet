using CardManagementPortal.Module.Services;
using Xunit;

namespace CardManagementPortal.Module.Tests;

public sealed class MonetaryAggregateCalculatorTests
{
    private static readonly DateTime AsOfUtc = new(2026, 8, 21, 0, 0, 0, DateTimeKind.Utc);

    [Fact]
    public void CalculateBuildsCumulativeM0ThroughM4WithExactDecimals()
    {
        var request = Request(Enumerable.Range(1, 14).Select(value => (decimal)value).ToArray());

        var result = MonetaryAggregateCalculator.Calculate(request, AsOfUtc);

        Assert.Equal([3m, 10m, 28m, 55m, 105m], result.Aggregates.Select(item => item.Amount));
        Assert.Equal(["M0", "M1", "M2", "M3", "M4"], result.Aggregates.Select(item => item.Code));
        Assert.Equal(14, result.Aggregates[^1].ComponentIds.Count);
        Assert.False(result.FinancialMutationEnabled);
        Assert.False(result.AutonomousMintingEnabled);
    }

    [Fact]
    public void CalculateProducesStableLineageHashRegardlessOfInputOrder()
    {
        var observations = Request(Enumerable.Repeat(1m, 14).ToArray()).Observations;
        var reversed = observations.Reverse().ToArray();

        var first = MonetaryAggregateCalculator.Calculate(
            new MonetaryAggregateRequest("USD", AsOfUtc, observations), AsOfUtc);
        var second = MonetaryAggregateCalculator.Calculate(
            new MonetaryAggregateRequest("USD", AsOfUtc, reversed), AsOfUtc);

        Assert.Equal(first.LineageHash, second.LineageHash);
    }

    [Fact]
    public void CalculateRejectsMissingDuplicateNegativeCurrencyAndStaleComponents()
    {
        var valid = Request(Enumerable.Repeat(1m, 14).ToArray());
        Assert.Throws<ArgumentException>(() => MonetaryAggregateCalculator.Calculate(
            valid with { Observations = valid.Observations.Skip(1).ToArray() }, AsOfUtc));
        Assert.Throws<ArgumentException>(() => MonetaryAggregateCalculator.Calculate(
            valid with { Observations = valid.Observations.Append(valid.Observations.First()).ToArray() }, AsOfUtc));
        Assert.Throws<ArgumentException>(() => MonetaryAggregateCalculator.Calculate(
            Replace(valid, 0, valid.Observations.First() with { Amount = -1m }), AsOfUtc));
        Assert.Throws<ArgumentException>(() => MonetaryAggregateCalculator.Calculate(
            Replace(valid, 0, valid.Observations.First() with { Currency = "EUR" }), AsOfUtc));
        Assert.Throws<ArgumentException>(() => MonetaryAggregateCalculator.Calculate(
            Replace(valid, 0, valid.Observations.First() with { ObservedAtUtc = AsOfUtc.AddDays(-2) }), AsOfUtc));
    }

    private static MonetaryAggregateRequest Request(IReadOnlyList<decimal> amounts)
    {
        var components = MonetaryAggregateCalculator.LayerComponents
            .SelectMany(layer => layer.Value)
            .ToArray();
        return new MonetaryAggregateRequest(
            "USD",
            AsOfUtc,
            components.Select((component, index) => new MonetaryComponentObservation(
                component,
                amounts[index],
                "USD",
                $"source-{index % 3}",
                AsOfUtc.AddMinutes(-5))).ToArray());
    }

    private static MonetaryAggregateRequest Replace(
        MonetaryAggregateRequest request,
        int index,
        MonetaryComponentObservation replacement)
    {
        var observations = request.Observations.ToArray();
        observations[index] = replacement;
        return request with { Observations = observations };
    }
}
