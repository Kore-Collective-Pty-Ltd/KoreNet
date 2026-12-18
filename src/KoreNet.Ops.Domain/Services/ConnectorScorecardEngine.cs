namespace KoreNet.Ops.Domain.Services;

using KoreNet.Ops.Domain.Configuration;
using KoreNet.Ops.Domain.Interfaces;
using KoreNet.Ops.Domain.Models;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

public sealed class ConnectorScorecardEngine : IConnectorScorecardEngine
{
    private readonly IConnectorTelemetryStore _telemetryStore;
    private readonly ScorecardWeights _weights;
    private readonly ConnectorTelemetryScoreOptions _telemetryOptions;
    private readonly ILogger<ConnectorScorecardEngine> _logger;

    public ConnectorScorecardEngine(
        IConnectorTelemetryStore telemetryStore,
        IOptions<ScorecardWeights> weights,
        IOptions<ConnectorTelemetryScoreOptions> telemetryOptions,
        ILogger<ConnectorScorecardEngine> logger)
    {
        _telemetryStore = telemetryStore;
        _weights = weights.Value;
        _telemetryOptions = telemetryOptions.Value;
        _logger = logger;
    }

    public async Task<ScorecardResult> ComputeAsync(string connectorId, CancellationToken ct = default)
    {
        var windowEnd = DateTimeOffset.UtcNow;
        var windowStart = windowEnd.AddMinutes(-_telemetryOptions.RollingWindowMinutes);

        var records = await _telemetryStore.GetRecordsInWindowAsync(connectorId, windowStart, windowEnd, ct);

        if (records.Count == 0)
        {
            _logger.LogWarning("No telemetry records for connector {ConnectorId} in scoring window", connectorId);
            return new ScorecardResult
            {
                ConnectorId = connectorId,
                EvaluatedAt = DateTimeOffset.UtcNow,
                OverallScore = 0,
                Factors = new ScorecardFactors
                {
                    EvidenceCompleteness = 0,
                    Latency = 0,
                    ErrorRate = 0,
                    RetryCorrectness = 0,
                    SlaAccuracy = 0,
                    ResponseDeterminism = 0
                }
            };
        }

        double evidenceCompleteness = ComputeEvidenceCompleteness(records);
        double latencyScore = ComputeLatencyScore(records);
        double errorRateScore = ComputeErrorRateScore(records);
        double retryCorrectness = ComputeRetryCorrectness(records);
        double slaAccuracy = ComputeSlaAccuracy(records);
        double responseDeterminism = ComputeResponseDeterminism(records);

        double overallScore = _weights.ComputeWeightedScore(
            evidenceCompleteness, latencyScore, errorRateScore,
            retryCorrectness, slaAccuracy, responseDeterminism);

        var result = new ScorecardResult
        {
            ConnectorId = connectorId,
            EvaluatedAt = DateTimeOffset.UtcNow,
            OverallScore = overallScore,
            Factors = new ScorecardFactors
            {
                EvidenceCompleteness = evidenceCompleteness,
                Latency = latencyScore,
                ErrorRate = errorRateScore,
                RetryCorrectness = retryCorrectness,
                SlaAccuracy = slaAccuracy,
                ResponseDeterminism = responseDeterminism
            }
        };

        _logger.LogInformation(
            "Scorecard for connector {ConnectorId}: overall={OverallScore:F1}",
            connectorId, overallScore);

        return result;
    }

    private static double ComputeEvidenceCompleteness(IReadOnlyList<ConnectorExecutionRecord> records)
    {
        return 100.0 * records.Count(r => r.EvidenceComplete) / records.Count;
    }

    private static double ComputeLatencyScore(IReadOnlyList<ConnectorExecutionRecord> records)
    {
        double avgLatency = records.Average(r => r.LatencyMs);
        if (avgLatency <= 200) return 100;
        if (avgLatency <= 500) return 90;
        if (avgLatency <= 1000) return 70;
        if (avgLatency <= 3000) return 50;
        if (avgLatency <= 5000) return 30;
        return 10;
    }

    private static double ComputeErrorRateScore(IReadOnlyList<ConnectorExecutionRecord> records)
    {
        double errorRate = (double)records.Count(r => !r.Success) / records.Count;
        return 100.0 * (1.0 - errorRate);
    }

    private static double ComputeRetryCorrectness(IReadOnlyList<ConnectorExecutionRecord> records)
    {
        return 100.0 * records.Count(r => r.RetryCorrect) / records.Count;
    }

    private static double ComputeSlaAccuracy(IReadOnlyList<ConnectorExecutionRecord> records)
    {
        var withSla = records.Where(r => r.SlaReported).ToList();
        if (withSla.Count == 0) return 0;
        return withSla.Average(r => r.SlaAccuracyPercent);
    }

    private static double ComputeResponseDeterminism(IReadOnlyList<ConnectorExecutionRecord> records)
    {
        return 100.0 * records.Count(r => r.ResponseDeterministic) / records.Count;
    }
}
