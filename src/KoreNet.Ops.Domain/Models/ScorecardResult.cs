namespace KoreNet.Ops.Domain.Models;

public sealed class ScorecardResult
{
    public required string ConnectorId { get; init; }
    public required DateTimeOffset EvaluatedAt { get; init; }
    public required double OverallScore { get; init; }
    public required ScorecardFactors Factors { get; init; }

    public bool MeetsThreshold(double globalMinimum, double corridorMinimum, double rollingSlaThreshold, double currentRollingSla)
    {
        return OverallScore >= globalMinimum
            && OverallScore >= corridorMinimum
            && currentRollingSla >= rollingSlaThreshold;
    }
}

public sealed class ScorecardFactors
{
    public required double EvidenceCompleteness { get; init; }
    public required double Latency { get; init; }
    public required double ErrorRate { get; init; }
    public required double RetryCorrectness { get; init; }
    public required double SlaAccuracy { get; init; }
    public required double ResponseDeterminism { get; init; }
}
