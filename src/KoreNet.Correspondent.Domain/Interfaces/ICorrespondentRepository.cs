namespace KoreNet.Correspondent.Domain.Interfaces;

using KoreNet.Correspondent.Domain.Models;

public interface ICorrespondentRepository
{
    Task<MirrorStatement> SaveStatementAsync(MirrorStatement statement, CancellationToken ct = default);
    Task<DeltaLedger> SaveDeltaAsync(DeltaLedger delta, CancellationToken ct = default);
    Task<DeltaLedger?> GetLatestDeltaAsync(string gliId, CancellationToken ct = default);
    Task<CorridorScoreResult> SaveCorridorScoreAsync(CorridorScoreResult score, CancellationToken ct = default);
    Task<CorridorScoreResult?> GetLatestCorridorScoreAsync(Guid corridorId, CancellationToken ct = default);
    Task<CorridorTelemetry> SaveTelemetryAsync(CorridorTelemetry telemetry, CancellationToken ct = default);
    Task<List<CorridorTelemetry>> GetTelemetryWindowAsync(Guid corridorId, DateTimeOffset from, DateTimeOffset to, CancellationToken ct = default);
    Task<CorridorTelemetryRollup> SaveRollupAsync(CorridorTelemetryRollup rollup, CancellationToken ct = default);
    Task<ConnectorCertification> SaveCertificationAsync(ConnectorCertification cert, CancellationToken ct = default);
    Task<ConnectorCertification?> GetLatestCertificationAsync(string connectorId, CancellationToken ct = default);
    Task<ConnectorExecutionState> SaveExecutionStateAsync(ConnectorExecutionState state, CancellationToken ct = default);
    Task<ConnectorExecutionState?> GetExecutionStateAsync(string connectorId, CancellationToken ct = default);
    Task<AlieRouteResult> SaveRouteResultAsync(AlieRouteResult result, CancellationToken ct = default);
    Task<ExecutionDecision> SaveExecutionDecisionAsync(ExecutionDecision decision, CancellationToken ct = default);
    Task<EvidencePack> SaveEvidencePackAsync(EvidencePack pack, CancellationToken ct = default);
    Task<List<CanonicalTransaction>> GetRecentTransactionsAsync(string gliId, int limit, CancellationToken ct = default);
    Task<List<MirrorStatement>> GetStatementsAsync(string gliId, CancellationToken ct = default);
    Task<List<DeltaLedger>> GetDeltasAsync(string gliId, CancellationToken ct = default);
    Task<List<Corridor>> GetCorridorsAsync(string sourceCountry, string destinationCountry, CancellationToken ct = default);
    Task<CorridorTelemetryRollup?> GetLatestRollupAsync(Guid corridorId, CancellationToken ct = default);
}
