using Sentinel.Core.Models;

namespace Sentinel.Core.Services;

public interface IVaultManagementService
{
    Task<List<VaultSecret>> GetSecretsAsync();
    Task<VaultOperationResult> CreateSecretAsync(string name, string value, string contentType, Dictionary<string, string>? tags = null);
    Task<VaultOperationResult> UpdateSecretAsync(string name, string value);
    Task<VaultOperationResult> DeleteSecretAsync(string name);

    Task<List<LICKKey>> GetLICKKeysAsync();
    Task<VaultOperationResult> GenerateLICKKeyAsync(GenerateLICKKeyRequest request);
    Task<VaultOperationResult> RotateLICKKeyAsync(string keyId, int newExpiryDays);

    Task<List<ApiKey>> GetApiKeysAsync();
    Task<VaultOperationResult> CreateApiKeyAsync(CreateApiKeyRequest request);
    Task<VaultOperationResult> RevokeApiKeyAsync(string keyId);

    Task<List<PaymentApproval>> GetPendingApprovalsAsync();
    Task<VaultOperationResult> ApprovePaymentAsync(string paymentId, byte[] lickSignature, string signerId, string? approvalNotes = null);

    Task<List<ActivityLogEntry>> GetActivityLogAsync(int limit);
    
    Task<string> ExecuteVaultOverrideAsync(string targetVault, string reason, string authority);
    Task<string> ExecuteEmergencyPaymentAsync(decimal amount, string destination, string emergencyCode);
    Task<List<VaultAccount>> GetUserVaultsAsync(string userId);
    Task<List<VaultAccount>> GetAllVaultsAsync();
    Task<bool> CanUserManageVault(string userId, Guid vaultId, bool isAdmin);
    Task<List<UnsynchronizedVault>> GetUnsynchronizedVaultsAsync();
    Task<VaultOperationResult> SyncVaultAsync(Guid vaultId);
    Task<VaultOperationResult> SyncAllVaultsAsync();
}
