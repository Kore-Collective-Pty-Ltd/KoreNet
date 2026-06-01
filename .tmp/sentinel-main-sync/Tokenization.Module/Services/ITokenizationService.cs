namespace Tokenization.Module.Services;

public interface ITokenizationService
{
    // Health
    Task<HealthCheckResult> GetHealthAsync();
    
    // Asset Tokenization
    Task<TokenizeResult> TokenizeAssetAsync(TokenizeAssetRequest request);
    Task<TokenInfo> GetTokenAsync(string tokenId);
    Task<IEnumerable<TokenInfo>> ListTokensAsync(TokenQueryRequest query);
    Task<TokenInfo> UpdateTokenMetadataAsync(string tokenId, TokenMetadataUpdate update);
    Task<BurnResult> BurnTokenAsync(string tokenId, BurnRequest request);
    
    // Token Transfer
    Task<TransferResult> TransferTokenAsync(TransferRequest request);
    Task<TransferResult> TransferBatchAsync(BatchTransferRequest request);
    Task<IEnumerable<TransferRecord>> GetTransferHistoryAsync(string tokenId, int limit = 50);
    
    // Fractional Ownership
    Task<FractionResult> FractionalizeTokenAsync(FractionalizeRequest request);
    Task<FractionInfo> GetFractionInfoAsync(string tokenId);
    Task<RedeemResult> RedeemFractionsAsync(RedeemRequest request);
    
    // Token Compliance
    Task<ComplianceResult> CheckComplianceAsync(string tokenId, string walletAddress);
    Task<WhitelistResult> AddToWhitelistAsync(string tokenId, IEnumerable<string> addresses);
    Task<WhitelistResult> RemoveFromWhitelistAsync(string tokenId, IEnumerable<string> addresses);
    Task<IEnumerable<string>> GetWhitelistAsync(string tokenId);
    Task<bool> SetTransferRestrictionsAsync(string tokenId, TransferRestrictions restrictions);
    
    // Token Valuation
    Task<ValuationResult> GetValuationAsync(string tokenId);
    Task<ValuationResult> UpdateValuationAsync(string tokenId, ValuationUpdate update);
    Task<IEnumerable<ValuationHistory>> GetValuationHistoryAsync(string tokenId, DateTime? from = null, DateTime? to = null);
    
    // Token Custody
    Task<CustodyResult> AssignCustodianAsync(string tokenId, CustodyRequest request);
    Task<CustodyInfo> GetCustodyInfoAsync(string tokenId);
    Task<CustodyResult> TransferCustodyAsync(string tokenId, string newCustodian);
    
    // Smart Contract Integration
    Task<DeployResult> DeployTokenContractAsync(DeployContractRequest request);
    Task<ContractInfo> GetContractInfoAsync(string tokenId);
    Task<bool> VerifyContractAsync(string tokenId);
    
    // Reporting
    Task<TokenReport> GenerateTokenReportAsync(string tokenId, ReportOptions options);
    Task<OwnershipReport> GenerateOwnershipReportAsync(string tokenId);
}

// Asset Tokenization Types
public record TokenizeAssetRequest(string AssetType, string AssetId, string Name, string Symbol, decimal TotalSupply, string OwnerWallet, TokenMetadata Metadata, TokenizationOptions Options);
public record TokenMetadata(string Description, string Issuer, string Jurisdiction, DateTime IssuanceDate, Dictionary<string, object> CustomFields);
public record TokenizationOptions(bool Fractionalizable, bool Transferable, bool Burnable, string ComplianceStandard, string Chain);
public record TokenizeResult(bool Success, string? TokenId, string? ContractAddress, string? TxHash, string? ErrorMessage);
public record TokenInfo(string TokenId, string Name, string Symbol, string AssetType, decimal TotalSupply, decimal CirculatingSupply, string ContractAddress, string Chain, TokenMetadata Metadata, DateTime CreatedAt, string Status);
public record TokenQueryRequest(string? AssetType = null, string? Owner = null, string? Chain = null, string? Status = null, int Limit = 50, int Offset = 0);
public record TokenMetadataUpdate(string? Description = null, Dictionary<string, object>? CustomFields = null);
public record BurnRequest(decimal Amount, string Reason, string AuthorizationCode);
public record BurnResult(bool Success, string? TxHash, decimal AmountBurned, string? ErrorMessage);

// Transfer Types
public record TransferRequest(string TokenId, string FromWallet, string ToWallet, decimal Amount, string? Memo = null);
public record BatchTransferRequest(string TokenId, string FromWallet, IEnumerable<TransferDestination> Destinations);
public record TransferDestination(string ToWallet, decimal Amount, string? Memo = null);
public record TransferResult(bool Success, string? TxHash, decimal Amount, DateTime Timestamp, string? ErrorMessage);
public record TransferRecord(string TxHash, string FromWallet, string ToWallet, decimal Amount, DateTime Timestamp, string Status);

// Fractional Ownership Types
public record FractionalizeRequest(string TokenId, int TotalFractions, decimal MinFractionSize, string FractionSymbol);
public record FractionResult(bool Success, string? FractionTokenId, int TotalFractions, string? ErrorMessage);
public record FractionInfo(string TokenId, string FractionTokenId, int TotalFractions, int FractionsIssued, decimal MinFractionSize, IEnumerable<FractionHolder> Holders);
public record FractionHolder(string WalletAddress, int FractionsOwned, decimal PercentageOwnership);
public record RedeemRequest(string FractionTokenId, int FractionsToRedeem, string WalletAddress);
public record RedeemResult(bool Success, decimal ValueRedeemed, string? TxHash, string? ErrorMessage);

// Compliance Types
public record ComplianceResult(bool IsCompliant, IEnumerable<string> Issues, string ComplianceStandard, DateTime CheckedAt);
public record WhitelistResult(bool Success, int AddressesAffected, string? ErrorMessage);
public record TransferRestrictions(bool RequireWhitelist, decimal? MaxTransferAmount, int? CooldownPeriodHours, IEnumerable<string>? BlockedJurisdictions);

// Valuation Types
public record ValuationResult(string TokenId, decimal CurrentValue, string Currency, string ValuationMethod, DateTime ValuationDate, string Appraiser);
public record ValuationUpdate(decimal NewValue, string Currency, string ValuationMethod, string Appraiser, string? SupportingDocumentUrl = null);
public record ValuationHistory(DateTime Date, decimal Value, string Currency, string ValuationMethod, string Appraiser);

// Custody Types
public record CustodyRequest(string CustodianId, string CustodianName, string CustodyType, DateTime EffectiveDate);
public record CustodyResult(bool Success, string? CustodyId, string? ErrorMessage);
public record CustodyInfo(string TokenId, string CustodianId, string CustodianName, string CustodyType, DateTime EffectiveDate, string Status);

// Smart Contract Types
public record DeployContractRequest(string TokenId, string Chain, string ContractTemplate, Dictionary<string, object> Parameters);
public record DeployResult(bool Success, string? ContractAddress, string? TxHash, string? ErrorMessage);
public record ContractInfo(string TokenId, string ContractAddress, string Chain, string ContractType, bool IsVerified, DateTime DeployedAt);

// Reporting Types
public record ReportOptions(bool IncludeTransfers = true, bool IncludeValuations = true, bool IncludeCompliance = true, string Format = "pdf");
public record TokenReport(string TokenId, byte[] Content, string Format, DateTime GeneratedAt);
public record OwnershipReport(string TokenId, IEnumerable<OwnershipRecord> Owners, decimal TotalSupply, DateTime GeneratedAt);
public record OwnershipRecord(string WalletAddress, decimal Amount, decimal PercentageOwnership, DateTime AcquiredAt);

public record HealthCheckResult(bool IsHealthy, string Version, DateTime Timestamp, int TotalTokens, int ActiveContracts);
public record ServiceRequest(string Operation, Dictionary<string, object> Parameters);
public record ServiceResult(bool Success, string Message, Dictionary<string, object> Data);
