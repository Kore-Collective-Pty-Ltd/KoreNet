namespace KoreNet.Ops.Domain.Services;

using KoreNet.Ops.Domain.Configuration;
using KoreNet.Ops.Domain.Enums;
using KoreNet.Ops.Domain.Interfaces;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

public sealed class RollingSlaEngine : IRollingSlaEngine
{
    private readonly IConnectorTelemetryStore _telemetryStore;
    private readonly ConnectorTelemetryScoreOptions _options;
    private readonly ILogger<RollingSlaEngine> _logger;

    private const double CriticalThreshold = 70.0;

    public RollingSlaEngine(
        IConnectorTelemetryStore telemetryStore,
        IOptions<ConnectorTelemetryScoreOptions> options,
        ILogger<RollingSlaEngine> logger)
    {
        _telemetryStore = telemetryStore;
        _options = options.Value;
        _logger = logger;
    }

    public async Task<RollingSlaResult> ComputeAsync(string connectorId, CancellationToken ct = default)
    {
        var windowEnd = DateTimeOffset.UtcNow;
        var windowStart = windowEnd.AddMinutes(-_options.RollingWindowMinutes);

        var records = await _telemetryStore.GetRecordsInWindowAsync(connectorId, windowStart, windowEnd, ct);

        double score = 0;
        if (records.Count > 0)
        {
            var withSla = records.Where(r => r.SlaReported).ToList();
            score = withSla.Count > 0 ? withSla.Average(r => r.SlaAccuracyPercent) : 0;
        }

        _logger.LogInformation(
            "Rolling SLA for connector {ConnectorId}: score={Score:F1}, samples={SampleCount}, window={WindowStart} to {WindowEnd}",
            connectorId, score, records.Count, windowStart, windowEnd);

        return new RollingSlaResult
        {
            ConnectorId = connectorId,
            Score = score,
            SampleCount = records.Count,
            WindowStart = windowStart,
            WindowEnd = windowEnd
        };
    }

    public Task<ConnectorMode> EvaluateDemotionAsync(string connectorId, double currentSlaScore, CancellationToken ct = default)
    {
        if (currentSlaScore < CriticalThreshold)
        {
            _logger.LogWarning(
                "Connector {ConnectorId} SLA score {Score:F1} below critical threshold {Critical}. Demoting to DISABLED.",
                connectorId, currentSlaScore, CriticalThreshold);
            return Task.FromResult(ConnectorMode.DISABLED);
        }

        if (currentSlaScore < _options.MinRollingSlaScoreToStayExecutionEnabled)
        {
            _logger.LogWarning(
                "Connector {ConnectorId} SLA score {Score:F1} below threshold {Threshold}. Demoting to MONITOR_ONLY.",
                connectorId, currentSlaScore, _options.MinRollingSlaScoreToStayExecutionEnabled);
            return Task.FromResult(ConnectorMode.MONITOR_ONLY);
        }

        return Task.FromResult(ConnectorMode.EXECUTION_ENABLED);
    }
}
