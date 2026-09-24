using Sentinel.Core.Models;

namespace Sentinel.Core.Services;

public interface IHSMVaultService
{
    Task<VaultOperationResult> GenerateFIPSCompliantLICKKeyAsync(GenerateLICKKeyRequest request);
    Task<VaultOperationResult> RotateLICKKeyAsync(string keyId, int newExpiryDays);
    Task<bool> ValidateMultiSignaturePaymentAsync(PaymentApprovalRequest request);
    Task<byte[]> ComputeBlockchainAnchorHashAsync(IEnumerable<ActivityLogEntry> entries);
    Task<VaultOperationResult> CreateCustomRBACRoleAsync(string roleName, List<string> permissions);
    Task<List<ActivityLogEntry>> GetAuditTrailAsync(DateTime fromDate, DateTime toDate);
}
