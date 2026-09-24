using KoreNet.WCF.Services;

namespace KoreNet.WCF.Infrastructure;

public interface IVaultOrchestrationService
{
    Task<VaultOperationResponse> ExecuteOperationAsync(VaultOperationRequest request);
    Task<VaultOperationResponse> CreateVaultAsync(string currency, decimal initialBalance);
    Task<VaultOperationResponse> TransferBetweenVaultsAsync(string fromVaultId, string toVaultId, decimal amount, string currency);
    Task<VaultOperationResponse> SyncVaultWithMasterAsync(string vaultId);
}
