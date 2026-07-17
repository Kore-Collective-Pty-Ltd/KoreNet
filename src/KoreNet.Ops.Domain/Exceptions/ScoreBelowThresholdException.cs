namespace KoreNet.Ops.Domain.Exceptions;

public sealed class ScoreBelowThresholdException : DomainException
{
    public string ConnectorId { get; }
    public double Score { get; }
    public double Threshold { get; }

    public ScoreBelowThresholdException(string connectorId, double score, double threshold)
        : base($"Connector '{connectorId}' score {score:F1} is below threshold {threshold:F1}.")
    {
        ConnectorId = connectorId;
        Score = score;
        Threshold = threshold;
    }
}
