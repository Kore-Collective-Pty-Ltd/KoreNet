namespace KoreNet.Correspondent.Tests;

using KoreNet.Correspondent.Domain.Models;
using KoreNet.Correspondent.Infrastructure.Services;
using Xunit;

public sealed class CorridorScoringTests
{
    [Fact]
    public void Score_PerfectInputs_Returns100()
    {
        var inputs = new CorridorScoreInputs
        {
            CorridorId = Guid.NewGuid(),
            SlaPerformance = 100,
            RejectionRate = 0,
            LatencyMs = 0,
            RegulatoryVolatility = 0
        };

        var result = CorridorScoringService.Score(inputs);

        Assert.Equal(100.0, result.TotalScore);
    }

    [Fact]
    public void Score_WorstInputs_Returns0()
    {
        var inputs = new CorridorScoreInputs
        {
            CorridorId = Guid.NewGuid(),
            SlaPerformance = 0,
            RejectionRate = 100,
            LatencyMs = 2000,
            RegulatoryVolatility = 100
        };

        var result = CorridorScoringService.Score(inputs);

        Assert.Equal(0.0, result.TotalScore);
    }

    [Fact]
    public void Score_MixedInputs_CalculatesCorrectly()
    {
        var inputs = new CorridorScoreInputs
        {
            CorridorId = Guid.NewGuid(),
            SlaPerformance = 90,
            RejectionRate = 5,
            LatencyMs = 200,
            RegulatoryVolatility = 10
        };

        var result = CorridorScoringService.Score(inputs);

        var expectedSla = 90.0 * 0.40;
        var expectedRejection = (100.0 - 5.0) * 0.25;
        var latencyIndex = 100.0 - Math.Round(200.0 / 20.0);
        var expectedLatency = latencyIndex * 0.20;
        var expectedRegulatory = (100.0 - 10.0) * 0.15;
        var expected = expectedSla + expectedRejection + expectedLatency + expectedRegulatory;

        Assert.Equal(expected, result.TotalScore, 6);
    }

    [Fact]
    public void Score_HighLatency_ClampsLatencyIndexToZero()
    {
        var inputs = new CorridorScoreInputs
        {
            CorridorId = Guid.NewGuid(),
            SlaPerformance = 80,
            RejectionRate = 10,
            LatencyMs = 5000,
            RegulatoryVolatility = 20
        };

        var result = CorridorScoringService.Score(inputs);

        Assert.Equal(0.0, result.LatencyComponent);
    }

    [Fact]
    public void Score_IsDeterministic_SameInputsSameOutput()
    {
        var corridorId = Guid.NewGuid();
        var inputs = new CorridorScoreInputs
        {
            CorridorId = corridorId,
            SlaPerformance = 85,
            RejectionRate = 3,
            LatencyMs = 150,
            RegulatoryVolatility = 7
        };

        var result1 = CorridorScoringService.Score(inputs);
        var result2 = CorridorScoringService.Score(inputs);

        Assert.Equal(result1.TotalScore, result2.TotalScore);
        Assert.Equal(result1.SlaComponent, result2.SlaComponent);
        Assert.Equal(result1.RejectionComponent, result2.RejectionComponent);
        Assert.Equal(result1.LatencyComponent, result2.LatencyComponent);
        Assert.Equal(result1.RegulatoryComponent, result2.RegulatoryComponent);
    }

    [Fact]
    public void Score_ComponentWeightsSumToOne()
    {
        var inputs = new CorridorScoreInputs
        {
            CorridorId = Guid.NewGuid(),
            SlaPerformance = 100,
            RejectionRate = 0,
            LatencyMs = 0,
            RegulatoryVolatility = 0
        };

        var result = CorridorScoringService.Score(inputs);

        Assert.Equal(40.0, result.SlaComponent);
        Assert.Equal(25.0, result.RejectionComponent);
        Assert.Equal(20.0, result.LatencyComponent);
        Assert.Equal(15.0, result.RegulatoryComponent);
    }
}
