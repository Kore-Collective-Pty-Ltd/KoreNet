using Sentinel.Core.Models;

namespace Sentinel.Core.Services;

public interface IAuditLogService
{
    Task LogActivityAsync(ActivityLogEntry entry);
    Task LogVaultOperationAsync(string operation, string resourceId, string userId, bool success, string? details = null);
    Task LogPaymentApprovalAsync(string paymentId, string signerId, bool approved, string? notes = null);
    Task LogLICKKeyOperationAsync(string operation, string keyId, string userId, bool success);
    Task LogApiKeyOperationAsync(string operation, string keyId, string userId, bool success);
    Task<List<ActivityLogEntry>> GetAuditTrailAsync(DateTime fromDate, DateTime toDate, string? userId = null, string? resourceType = null);
    Task<List<ActivityLogEntry>> GetAuditLogsAsync(DateTime? startDate = null, DateTime? endDate = null, string? userId = null, string? component = null);
    Task<byte[]> ComputeBlockchainAnchorHashAsync(IEnumerable<ActivityLogEntry> entries);
    Task AnchorToBlockchainAsync(byte[] hash);
    Task<bool> ValidateAuditIntegrityAsync(IEnumerable<ActivityLogEntry> entries, byte[] expectedHash);
    Task<List<ActivityLogEntry>> GetCrossComponentAuditTrailAsync(DateTime fromDate, DateTime toDate);
    Task LogSystemEventAsync(string component, string eventType, string description, bool success);
    Task LogAsync(string eventType, string description, string userId);
}
