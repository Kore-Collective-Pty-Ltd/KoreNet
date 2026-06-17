namespace KoreNet.Correspondent.Domain.Events;

public static class EventTypes
{
    public const string MirrorStatementSubmit = "mirror.statement.submit.v1";
    public const string MirrorStatementIngested = "mirror.statement.ingested.v1";
    public const string LedgerDeltaCalculated = "ledger.delta.calculated.v1";
    public const string CorridorInputs = "corridor.inputs.v1";
    public const string CorridorScored = "corridor.scored.v1";
    public const string CorridorTelemetry = "corridor.telemetry.v1";
    public const string CorridorTelemetryRolled = "corridor.telemetry.rolled.v1";
    public const string ConnectorEvaluate = "connector.evaluate.v1";
    public const string ConnectorEvaluated = "connector.evaluated.v1";
    public const string AlieRouteRequested = "alie.route.requested.v1";
    public const string AlieRouteSelected = "alie.route.selected.v1";
    public const string ExecutionRequest = "execution.request.v1";
    public const string ExecutionDecision = "execution.decision.v1";
    public const string ConnectorExecutionGateUpdated = "connector.execution.gate.updated.v1";
    public const string VisibilityStateChanged = "visibility.state.changed.v1";
    public const string SentinelExecutionDisabled = "sentinel.execution.disabled.v1";
    public const string SentinelEscalation = "sentinel.escalation.v1";
    public const string EvidencePackRequested = "evidence.pack.requested.v1";
    public const string EvidencePackGenerated = "evidence.pack.generated.v1";
}
