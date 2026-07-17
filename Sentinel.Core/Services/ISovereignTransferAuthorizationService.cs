namespace Sentinel.Core.Services;

public interface ISovereignTransferAuthorizationService
{
    Task<SovereignTransferAuthorizationResult> AuthorizeSovereignTransferAsync(
        string userId,
        string vaultId,
        decimal amount,
        string targetAccount,
        string transferType);
    
    Task<bool> ValidateMultiSignatureAuthorizationAsync(
        string transferId,
        string[] requiredSigners,
        int threshold);
    
    Task<bool> HasSovereignTransferPrivilegesAsync(string userId);
    
    Task<SovereignTransferAuditRecord> RecordSovereignTransferAsync(
        string transferId,
        string userId,
        string vaultId,
        decimal amount,
        string targetAccount,
        string authorizationMethod);
}

public class SovereignTransferAuthorizationResult
{
    public bool IsAuthorized { get; set; }
    public string AuthorizationId { get; set; } = string.Empty;
    public string AuthorizationMethod { get; set; } = string.Empty;
    public string[] AuthorizedSigners { get; set; } = Array.Empty<string>();
    public DateTime AuthorizedAt { get; set; }
    public string DenialReason { get; set; } = string.Empty;
}

public class SovereignTransferAuditRecord
{
    public string RecordId { get; set; } = string.Empty;
    public string TransferId { get; set; } = string.Empty;
    public string UserId { get; set; } = string.Empty;
    public string VaultId { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string TargetAccount { get; set; } = string.Empty;
    public string AuthorizationMethod { get; set; } = string.Empty;
    public DateTime RecordedAt { get; set; }
    public string BlockchainAnchor { get; set; } = string.Empty;
}
