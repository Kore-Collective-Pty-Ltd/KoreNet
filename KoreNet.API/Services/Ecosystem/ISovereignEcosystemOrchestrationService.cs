namespace KoreNet.API.Services.Ecosystem;

public interface ISovereignEcosystemOrchestrationService
{
    Task<object> GetHealthAsync(string? correlationId, CancellationToken ct = default);
    Task<object> EnhanceAsync(string? correlationId, CancellationToken ct = default);
    Task<object> ValidateAsync(string? correlationId, bool failClosed, CancellationToken ct = default);
    Task<object> CrossIntegrateAsync(string? correlationId, IReadOnlyList<string>? targets, CancellationToken ct = default);
    Task<object> OrchestrateAsync(string? correlationId, IReadOnlyList<string>? phases, CancellationToken ct = default);
    Task<object> MonitorAsync(string? correlationId, CancellationToken ct = default);
    Task<object> DeployManifestAsync(string? correlationId, CancellationToken ct = default);
    Task<object> GetRegulatoryDashboardAsync(string? correlationId, CancellationToken ct = default);
    Task<object> ValidateRegulatoryAsync(string? correlationId, bool failClosed, CancellationToken ct = default);
    Task<object> GetLifeLadderAsync(string? correlationId, bool sealEvidence, CancellationToken ct = default);
    Task<object> GetLifeLadderDashboardAsync(string? correlationId, CancellationToken ct = default);
    Task<object> GetLifeRungAsync(string rung, string? correlationId, CancellationToken ct = default);
    Task<object> ValidateLifeLadderAsync(string? correlationId, bool failClosed, bool allowAmber, CancellationToken ct = default);
    Task<object> GetLifeCutoverGateAsync(string? correlationId, CancellationToken ct = default);
    Task<object> GetControlPlanesAsync(CancellationToken ct = default);
    Task<object> ApplyParallelAsync(string? correlationId, int parallel, int repeat, CancellationToken ct = default);
}
