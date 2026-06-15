using SentinelMobileApp.Models;

namespace SentinelMobileApp.Services;

public interface IKeyVaultService
{
    Task<byte[]> GetSignatureAsync();
    Task<Guid> GetSignerIdAsync();
    Task<string> GetSecretAsync(string secretName);
    Task StoreSecretAsync(string secretName, string secretValue);
    Task<List<ActivityLogEntry>> GetAuditLogsAsync(DateTime? startDate = null, DateTime? endDate = null, string? userId = null, string? component = null);
    Task<List<PaymentApproval>> GetPaymentApprovalsAsync();
    Task<bool> ValidateBuildKeyAsync(string buildKey);
    Task<string> GetBuildVariantAsync();
    Task StoreBuildKeyAsync(string buildKey, string variant);
}
