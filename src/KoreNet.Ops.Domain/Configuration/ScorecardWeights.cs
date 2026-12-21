namespace KoreNet.Ops.Domain.Configuration;

public sealed class ScorecardWeights
{
    public const string SectionName = "ScorecardWeights";

    public double EvidenceCompleteness { get; set; } = 0.25;
    public double Latency { get; set; } = 0.15;
    public double ErrorRate { get; set; } = 0.20;
    public double RetryCorrectness { get; set; } = 0.10;
    public double SlaAccuracy { get; set; } = 0.20;
    public double ResponseDeterminism { get; set; } = 0.10;

    public double ComputeWeightedScore(
        double evidenceCompleteness,
        double latency,
        double errorRate,
        double retryCorrectness,
        double slaAccuracy,
        double responseDeterminism)
    {
        double total = (evidenceCompleteness * EvidenceCompleteness)
            + (latency * Latency)
            + (errorRate * ErrorRate)
            + (retryCorrectness * RetryCorrectness)
            + (slaAccuracy * SlaAccuracy)
            + (responseDeterminism * ResponseDeterminism);

        return Math.Clamp(total, 0.0, 100.0);
    }
}
