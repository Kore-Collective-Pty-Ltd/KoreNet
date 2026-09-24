namespace KoreNet.Ops.Domain.Interfaces;

public interface IConnectorTelemetryStore
{
    Task RecordExecutionAsync(ConnectorExecutionRecord record, CancellationToken ct = default);
    Task<IReadOnlyList<ConnectorExecutionRecord>> GetRecordsInWindowAsync(
        string connectorId,
        DateTimeOffset windowStart,
        DateTimeOffset windowEnd,
        CancellationToken ct = default);
}

public sealed class ConnectorExecutionRecord
{
    public required string ConnectorId { get; init; }
    public required string TransactionId { get; init; }
    public required DateTimeOffset Timestamp { get; init; }
    public required bool Success { get; init; }
    public required double LatencyMs { get; init; }
    public required bool EvidenceComplete { get; init; }
    public required bool RetryCorrect { get; init; }
    public required bool SlaReported { get; init; }
    public required double SlaAccuracyPercent { get; init; }
    public required bool ResponseDeterministic { get; init; }
    public string? ErrorCode { get; init; }
}
