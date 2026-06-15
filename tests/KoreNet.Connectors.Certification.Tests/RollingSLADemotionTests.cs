namespace KoreNet.Connectors.Certification.Tests;

using KoreNet.Ops.Domain.Configuration;
using KoreNet.Ops.Domain.Enums;
using KoreNet.Ops.Domain.Interfaces;
using KoreNet.Ops.Domain.Services;
using Microsoft.Extensions.Logging.Abstractions;
using Microsoft.Extensions.Options;
using Xunit;

public sealed class RollingSLADemotionTests
{
    private readonly IConnectorTelemetryStore _store;
    private readonly IRollingSlaEngine _engine;

    public RollingSLADemotionTests()
    {
        _store = new InMemoryConnectorTelemetryStore();
        var options = Options.Create(new ConnectorTelemetryScoreOptions
        {
            RollingWindowMinutes = 240,
            MinRollingSlaScoreToStayExecutionEnabled = 90
        });
        _engine = new RollingSlaEngine(_store, options, NullLogger<RollingSlaEngine>.Instance);
    }

    [Fact]
    public async Task SLA_Score_Below_Threshold_Demotes_To_Monitor_Only()
    {
        var connectorId = "test-connector-sla-low";

        for (int i = 0; i < 20; i++)
        {
            await _store.RecordExecutionAsync(new ConnectorExecutionRecord
            {
                ConnectorId = connectorId,
                TransactionId = $"txn-{i}",
                Timestamp = DateTimeOffset.UtcNow.AddMinutes(-i * 10),
                Success = true,
                LatencyMs = 300,
                EvidenceComplete = true,
                RetryCorrect = true,
                SlaReported = true,
                SlaAccuracyPercent = 80,
                ResponseDeterministic = true,
                ErrorCode = null
            });
        }

        var slaResult = await _engine.ComputeAsync(connectorId);
        Assert.True(slaResult.Score < 90);

        var demotedMode = await _engine.EvaluateDemotionAsync(connectorId, slaResult.Score);
        Assert.Equal(ConnectorMode.MONITOR_ONLY, demotedMode);
    }

    [Fact]
    public async Task SLA_Score_Below_Critical_Demotes_To_Disabled()
    {
        var connectorId = "test-connector-sla-critical";

        for (int i = 0; i < 20; i++)
        {
            await _store.RecordExecutionAsync(new ConnectorExecutionRecord
            {
                ConnectorId = connectorId,
                TransactionId = $"txn-{i}",
                Timestamp = DateTimeOffset.UtcNow.AddMinutes(-i * 10),
                Success = i % 3 == 0,
                LatencyMs = 5000,
                EvidenceComplete = false,
                RetryCorrect = false,
                SlaReported = true,
                SlaAccuracyPercent = 50,
                ResponseDeterministic = false,
                ErrorCode = i % 3 != 0 ? "TIMEOUT" : null
            });
        }

        var slaResult = await _engine.ComputeAsync(connectorId);
        Assert.True(slaResult.Score < 70);

        var demotedMode = await _engine.EvaluateDemotionAsync(connectorId, slaResult.Score);
        Assert.Equal(ConnectorMode.DISABLED, demotedMode);
    }

    [Fact]
    public async Task SLA_Score_Above_Threshold_Stays_Execution_Enabled()
    {
        var connectorId = "test-connector-sla-good";

        for (int i = 0; i < 20; i++)
        {
            await _store.RecordExecutionAsync(new ConnectorExecutionRecord
            {
                ConnectorId = connectorId,
                TransactionId = $"txn-{i}",
                Timestamp = DateTimeOffset.UtcNow.AddMinutes(-i * 10),
                Success = true,
                LatencyMs = 100,
                EvidenceComplete = true,
                RetryCorrect = true,
                SlaReported = true,
                SlaAccuracyPercent = 98,
                ResponseDeterministic = true,
                ErrorCode = null
            });
        }

        var slaResult = await _engine.ComputeAsync(connectorId);
        Assert.True(slaResult.Score >= 90);

        var mode = await _engine.EvaluateDemotionAsync(connectorId, slaResult.Score);
        Assert.Equal(ConnectorMode.EXECUTION_ENABLED, mode);
    }
}
