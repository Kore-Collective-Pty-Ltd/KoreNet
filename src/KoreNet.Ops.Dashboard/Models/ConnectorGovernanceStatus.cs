namespace KoreNet.Ops.Dashboard.Models;

public sealed class ConnectorGovernanceStatus
{
    public required string ConnectorId { get; init; }
    public required bool CertificationPassed { get; init; }
    public required List<string> FailedChecks { get; init; }
    public required double OverallScore { get; init; }
    public required double MinimumScoreRequired { get; init; }
    public required double RollingSlaScore { get; init; }
    public required int SlaSampleCount { get; init; }
    public required DateTimeOffset EvaluatedAt { get; init; }
}
