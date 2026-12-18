namespace KoreNet.Connectors.Certification.Tests;

using KoreNet.Ops.Domain.Configuration;
using KoreNet.Ops.Domain.Interfaces;
using KoreNet.Ops.Domain.Services;
using Microsoft.Extensions.Logging.Abstractions;
using Microsoft.Extensions.Options;
using Xunit;

public sealed class ConnectorScoringTests
{
    private readonly IConnectorTelemetryStore _store;
    private readonly IConnectorScorecardEngine _engine;

    public ConnectorScoringTests()
    {
        _store = new InMemoryConnectorTelemetryStore();
        var weights = Options.Create(new ScorecardWeights
        {
            EvidenceCompleteness = 0.25,
            Latency = 0.15,
            ErrorRate = 0.20,
            RetryCorrectness = 0.10,
            SlaAccuracy = 0.20,
            ResponseDeterminism = 0.10
        });
        var telemetryOptions = Options.Create(new ConnectorTelemetryScoreOptions
        {
            RollingWindowMinutes = 240,
            MinRollingSlaScoreToStayExecutionEnabled = 90
        });
        _engine = new ConnectorScorecardEngine(_store, weights, telemetryOptions, NullLogger<ConnectorScorecardEngine>.Instance);
    }

    [Fact]
    public async Task Perfect_Connector_Scores_Above_Minimum_Threshold()
    {
        var connectorId = "test-connector-perfect";

        for (int i = 0; i < 50; i++)
        {
            await _store.RecordExecutionAsync(new ConnectorExecutionRecord
            {
                ConnectorId = connectorId,
                TransactionId = $"txn-{i}",
                Timestamp = DateTimeOffset.UtcNow.AddMinutes(-i * 4),
                Success = true,
                LatencyMs = 100,
                EvidenceComplete = true,
                RetryCorrect = true,
                SlaReported = true,
                SlaAccuracyPercent = 99,
                ResponseDeterministic = true,
                ErrorCode = null
            });
        }

        var scorecard = await _engine.ComputeAsync(connectorId);

        Assert.True(scorecard.OverallScore >= 85, $"Expected >= 85, got {scorecard.OverallScore:F1}");
        Assert.Equal(100, scorecard.Factors.EvidenceCompleteness);
        Assert.Equal(100, scorecard.Factors.RetryCorrectness);
        Assert.Equal(100, scorecard.Factors.ResponseDeterminism);
    }

    [Fact]
    public async Task Poor_Connector_Scores_Below_Minimum_Threshold()
    {
        var connectorId = "test-connector-poor";

        for (int i = 0; i < 20; i++)
        {
            await _store.RecordExecutionAsync(new ConnectorExecutionRecord
            {
                ConnectorId = connectorId,
                TransactionId = $"txn-{i}",
                Timestamp = DateTimeOffset.UtcNow.AddMinutes(-i * 10),
                Success = i % 3 == 0,
                LatencyMs = 8000,
                EvidenceComplete = i % 2 == 0,
                RetryCorrect = false,
                SlaReported = i % 4 == 0,
                SlaAccuracyPercent = 40,
                ResponseDeterministic = false,
                ErrorCode = i % 3 != 0 ? "TIMEOUT" : null
            });
        }

        var scorecard = await _engine.ComputeAsync(connectorId);

        Assert.True(scorecard.OverallScore < 85, $"Expected < 85, got {scorecard.OverallScore:F1}");
    }

    [Fact]
    public async Task Empty_Telemetry_Returns_Zero_Score()
    {
        var connectorId = "test-connector-empty";

        var scorecard = await _engine.ComputeAsync(connectorId);

        Assert.Equal(0, scorecard.OverallScore);
    }

    [Fact]
    public async Task Score_Is_Clamped_Between_0_And_100()
    {
        var connectorId = "test-connector-clamp";

        for (int i = 0; i < 10; i++)
        {
            await _store.RecordExecutionAsync(new ConnectorExecutionRecord
            {
                ConnectorId = connectorId,
                TransactionId = $"txn-{i}",
                Timestamp = DateTimeOffset.UtcNow.AddMinutes(-i),
                Success = true,
                LatencyMs = 50,
                EvidenceComplete = true,
                RetryCorrect = true,
                SlaReported = true,
                SlaAccuracyPercent = 100,
                ResponseDeterministic = true,
                ErrorCode = null
            });
        }

        var scorecard = await _engine.ComputeAsync(connectorId);

        Assert.InRange(scorecard.OverallScore, 0, 100);
    }
}
