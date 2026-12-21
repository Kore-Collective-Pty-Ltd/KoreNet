namespace KoreNet.API.Services.Vault;

public interface IVaultEcosystemOrchestrationService
{
    Task<object> GetHealthAsync(string? correlationId, CancellationToken ct = default);
    Task<object> GetInventoryAsync(CancellationToken ct = default);
    Task<object> ValidateAsync(string? correlationId, string? vaultId, bool failClosed, CancellationToken ct = default);
    Task<object> CrossIntegrateAsync(string? correlationId, IReadOnlyList<string>? targets, CancellationToken ct = default);
    Task<object> OrchestrateAsync(string? correlationId, IReadOnlyList<string>? phases, IReadOnlyList<string>? vaultIds, CancellationToken ct = default);
    Task<object> MonitorAsync(string? correlationId, CancellationToken ct = default);
    Task<object> DeployManifestAsync(string? correlationId, CancellationToken ct = default);
    Task<object> SealVaultOperationAsync(string vaultId, string paymentId, string uetr, string documentType, CancellationToken ct = default);
}
