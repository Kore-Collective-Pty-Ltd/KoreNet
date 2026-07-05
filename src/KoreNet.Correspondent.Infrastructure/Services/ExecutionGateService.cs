namespace KoreNet.Correspondent.Infrastructure.Services;

using KoreNet.Correspondent.Domain.Enums;
using KoreNet.Correspondent.Domain.Models;

public sealed class ExecutionGateService
{
    private readonly double _minCorridorScore;
    private readonly double _minConnectorScore;
    private readonly double _minRollingSla;

    public ExecutionGateService(double minCorridorScore = 70, double minConnectorScore = 80, double minRollingSla = 70)
    {
        _minCorridorScore = minCorridorScore;
        _minConnectorScore = minConnectorScore;
        _minRollingSla = minRollingSla;
    }

    public ConnectorExecutionState Evaluate(
        string connectorId,
        VisibilityState visibility,
        double corridorScore,
        double connectorScore,
        double rollingSla,
        bool amlPassing,
        bool sanctionsPassing,
        bool regulatoryLock)
    {
        var reasons = new List<string>();

        if (visibility < VisibilityState.AVAILABLE)
            reasons.Add($"VISIBILITY_INSUFFICIENT:{visibility}");

        if (double.IsNaN(corridorScore) || corridorScore < _minCorridorScore)
            reasons.Add($"CORRIDOR_SCORE_BELOW_MIN:{corridorScore}<{_minCorridorScore}");

        if (double.IsNaN(connectorScore) || connectorScore < _minConnectorScore)
            reasons.Add($"CONNECTOR_SCORE_BELOW_MIN:{connectorScore}<{_minConnectorScore}");

        if (double.IsNaN(rollingSla) || rollingSla < _minRollingSla)
            reasons.Add($"ROLLING_SLA_BELOW_MIN:{rollingSla}<{_minRollingSla}");

        if (!amlPassing)
            reasons.Add("AML_CHECK_FAILING");

        if (!sanctionsPassing)
            reasons.Add("SANCTIONS_CHECK_FAILING");

        if (regulatoryLock)
            reasons.Add("REGULATORY_LOCK_ACTIVE");

        var enabled = reasons.Count == 0;

        return new ConnectorExecutionState
        {
            ConnectorId = connectorId,
            ExecutionEnabled = enabled,
            CurrentVisibility = visibility,
            CorridorScore = corridorScore,
            ConnectorScore = connectorScore,
            RollingSla = rollingSla,
            AmlPassing = amlPassing,
            SanctionsPassing = sanctionsPassing,
            RegulatoryLock = regulatoryLock,
            DenialReason = enabled ? string.Empty : string.Join(";", reasons)
        };
    }
}
