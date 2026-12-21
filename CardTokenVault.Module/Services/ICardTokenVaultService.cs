namespace CardTokenVault.Module.Services;

public interface ICardTokenVaultService
{
    // Health
    Task<HealthCheckResult> GetHealthAsync();
    
    // Token Management
    Task<TokenizeResult> TokenizeCardAsync(TokenizeCardRequest request);
    Task<TokenInfo> GetTokenInfoAsync(string token);
    Task<bool> DeleteTokenAsync(string token);
    Task<IEnumerable<TokenInfo>> GetTokensForCustomerAsync(string customerId);
    Task<TokenizeResult> UpdateTokenAsync(string token, TokenUpdateRequest request);
    
    // Token Validation
    Task<ValidationResult> ValidateTokenAsync(string token);
    Task<bool> IsTokenActiveAsync(string token);
    Task<TokenStatus> GetTokenStatusAsync(string token);
    
    // Card Data Retrieval. This vault stores a one-way hash of the PAN and never the PAN itself,
    // so GetCardPANAsync can only ever return a masked value. No PCI-DSS assessment is asserted here.
    Task<CardDetails> GetCardDetailsAsync(string token, string accessKey);
    Task<string> GetCardPANAsync(string token, string accessKey, string purpose);
    Task<CardMetadata> GetCardMetadataAsync(string token);
    
    // Token Lifecycle
    Task<bool> ActivateTokenAsync(string token);
    Task<bool> SuspendTokenAsync(string token, string reason);
    Task<bool> ReactivateTokenAsync(string token);
    Task<bool> ExpireTokenAsync(string token);
    
    // Network Tokenization
    Task<NetworkTokenResult> ProvisionNetworkTokenAsync(NetworkTokenRequest request);
    Task<NetworkTokenInfo> GetNetworkTokenAsync(string networkTokenId);
    Task<bool> UpdateNetworkTokenAsync(string networkTokenId, NetworkTokenUpdate update);
    Task<bool> DeleteNetworkTokenAsync(string networkTokenId);
    
    // Token Cryptogram
    Task<CryptogramResult> GenerateCryptogramAsync(string token, CryptogramRequest request);
    Task<bool> ValidateCryptogramAsync(string token, string cryptogram);
    
    // Bulk Operations
    Task<BulkTokenizeResult> BulkTokenizeAsync(IEnumerable<TokenizeCardRequest> requests);
    Task<BulkDeleteResult> BulkDeleteTokensAsync(IEnumerable<string> tokens);
    Task<BulkMigrationResult> MigrateTokensAsync(MigrationRequest request);
    
    // Audit & Compliance
    Task<IEnumerable<TokenAccessLog>> GetAccessLogsAsync(string token, DateTime? from = null, DateTime? to = null);
    Task<ComplianceReport> GenerateComplianceReportAsync(ComplianceReportRequest request);
    Task<bool> LogTokenAccessAsync(string token, TokenAccessEntry entry);
    
    // Key Management
    Task<KeyRotationResult> RotateEncryptionKeyAsync(string keyId);
    Task<IEnumerable<EncryptionKeyInfo>> GetActiveKeysAsync();
}

// Tokenization Types
public record TokenizeCardRequest(string CardNumber, string ExpiryMonth, string ExpiryYear, string? CVV = null, string? CardholderName = null, string? CustomerId = null, Dictionary<string, object>? Metadata = null);
public record TokenizeResult(bool Success, string? Token, string? Last4, string? CardBrand, DateTime? ExpiresAt, string? ErrorMessage);
public record TokenInfo(string Token, string Last4, string CardBrand, string? ExpiryMonth, string? ExpiryYear, string? CardholderName, string? CustomerId, string Status, DateTime CreatedAt, DateTime? ExpiresAt, Dictionary<string, object> Metadata);
public record TokenUpdateRequest(string? ExpiryMonth = null, string? ExpiryYear = null, string? CardholderName = null, Dictionary<string, object>? Metadata = null);

// Validation Types
public record ValidationResult(bool IsValid, string Token, string Status, DateTime? ExpiresAt, IEnumerable<string> ValidationErrors);
public record TokenStatus(string Token, string Status, bool IsActive, bool IsExpired, DateTime? LastUsed, int UsageCount);

// Card Details Types. Nullable members are those the vault does not persist and therefore cannot report.
public record CardDetails(string Token, string MaskedPAN, string Last4, string CardBrand, string? ExpiryMonth, string? ExpiryYear, string? CardholderName, string? IssuingBank, string? Country);
public record CardMetadata(string Token, string CardBrand, string? CardType, string? IssuingBank, string? Country, string? Funding, bool? IsDebit, bool? IsPrepaid);

// Network Token Types
public record NetworkTokenRequest(string Token, string Network, string? DeviceId = null, string? WalletProvider = null);
public record NetworkTokenResult(bool Success, string? NetworkTokenId, string? NetworkToken, string Network, DateTime? ExpiresAt, string? ErrorMessage);
public record NetworkTokenInfo(string NetworkTokenId, string Token, string NetworkToken, string Network, string Status, DateTime CreatedAt, DateTime? ExpiresAt);
public record NetworkTokenUpdate(string? Status = null, DateTime? ExpiresAt = null);

// Cryptogram Types
public record CryptogramRequest(string TransactionType, decimal Amount, string Currency, string? MerchantId = null);
public record CryptogramResult(bool Success, string? Cryptogram, string? ECI, DateTime ExpiresAt, string? ErrorMessage);

// Bulk Operations Types
public record BulkTokenizeResult(bool Success, int TotalRequests, int SuccessfulTokenizations, int FailedTokenizations, IEnumerable<TokenizeResult> Results);
public record BulkDeleteResult(bool Success, int TotalRequests, int SuccessfulDeletions, int FailedDeletions);
public record MigrationRequest(string SourceVaultId, IEnumerable<string> Tokens, string? TargetFormat = null);
public record BulkMigrationResult(bool Success, int TotalTokens, int MigratedTokens, int FailedTokens, IEnumerable<MigrationError> Errors);
public record MigrationError(string Token, string ErrorCode, string ErrorMessage);

// Audit Types
public record TokenAccessLog(string Token, string AccessType, string AccessedBy, string Purpose, DateTime Timestamp, string IpAddress, bool WasSuccessful);
public record TokenAccessEntry(string AccessType, string AccessedBy, string Purpose, string IpAddress);
public record ComplianceReportRequest(DateTime From, DateTime To, string? CustomerId = null, string Format = "pdf");
public record ComplianceReport(string ReportId, byte[] Content, string Format, DateTime GeneratedAt, int TotalTokens, int AccessEvents);

// Key Management Types
public record KeyRotationResult(bool Success, string? NewKeyId, DateTime RotatedAt, int TokensReEncrypted, string? ErrorMessage);
public record EncryptionKeyInfo(string KeyId, string Algorithm, string Status, DateTime CreatedAt, DateTime? ExpiresAt, int TokensEncrypted);

public record HealthCheckResult(bool IsHealthy, string Version, DateTime Timestamp, int TotalTokens, int ActiveTokens, string EncryptionStatus);
