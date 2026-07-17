namespace KoreNet.Ops.Domain.Models;

using KoreNet.Ops.Domain.Enums;

public sealed class ConnectorRegistration
{
    public required string ConnectorId { get; init; }
    public required string Name { get; init; }
    public required string CorridorCode { get; init; }
    public ConnectorMode Mode { get; private set; } = ConnectorMode.DISABLED;
    public CertificationResult? Certification { get; private set; }
    public ScorecardResult? LatestScorecard { get; private set; }
    public double RollingSlaScore { get; private set; }
    public DateTimeOffset RegisteredAt { get; init; } = DateTimeOffset.UtcNow;
    public DateTimeOffset? LastExecutionAt { get; private set; }

    public void ApplyCertification(CertificationResult result)
    {
        Certification = result;
        if (!result.Passed)
        {
            Mode = ConnectorMode.DISABLED;
        }
    }

    public void ApplyScorecard(ScorecardResult scorecard)
    {
        LatestScorecard = scorecard;
    }

    public void UpdateRollingSla(double slaScore)
    {
        RollingSlaScore = slaScore;
    }

    public void Enable()
    {
        if (Certification is null || !Certification.Passed)
        {
            throw new InvalidOperationException(
                $"Connector '{ConnectorId}' cannot be enabled: certification not passed.");
        }

        Mode = ConnectorMode.EXECUTION_ENABLED;
    }

    public void Demote(ConnectorMode targetMode)
    {
        if (targetMode == ConnectorMode.EXECUTION_ENABLED)
        {
            throw new InvalidOperationException("Cannot demote to EXECUTION_ENABLED.");
        }

        Mode = targetMode;
    }

    public void RecordExecution()
    {
        LastExecutionAt = DateTimeOffset.UtcNow;
    }
}
