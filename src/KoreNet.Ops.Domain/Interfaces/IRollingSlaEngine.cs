namespace KoreNet.Ops.Domain.Interfaces;

using KoreNet.Ops.Domain.Enums;

public interface IRollingSlaEngine
{
    Task<RollingSlaResult> ComputeAsync(string connectorId, CancellationToken ct = default);
    Task<ConnectorMode> EvaluateDemotionAsync(string connectorId, double currentSlaScore, CancellationToken ct = default);
}

public sealed class RollingSlaResult
{
    public required string ConnectorId { get; init; }
    public required double Score { get; init; }
    public required int SampleCount { get; init; }
    public required DateTimeOffset WindowStart { get; init; }
    public required DateTimeOffset WindowEnd { get; init; }
}
