namespace Stablecoin.Module.Services;

public interface IStablecoinService
{
    // Health
    Task<HealthCheckResult> GetHealthAsync();
    
    // Stablecoin Management
    Task<StablecoinInfo> GetStablecoinInfoAsync(string symbol);
    Task<IEnumerable<StablecoinInfo>> ListSupportedStablecoinsAsync();
    Task<StablecoinBalance> GetBalanceAsync(string walletId, string symbol);
    Task<IEnumerable<StablecoinBalance>> GetAllBalancesAsync(string walletId);
    
    // Transfer Operations
    Task<TransferResult> TransferAsync(TransferRequest request);
    Task<TransferResult> TransferBatchAsync(BatchTransferRequest request);
    Task<TransactionInfo> GetTransactionAsync(string txId);
    Task<IEnumerable<TransactionInfo>> GetTransactionHistoryAsync(string walletId, TransactionQueryRequest query);
    
    // Mint/Burn Operations
    Task<MintResult> MintAsync(MintRequest request);
    Task<BurnResult> BurnAsync(BurnRequest request);
    Task<IEnumerable<MintBurnRecord>> GetMintBurnHistoryAsync(string symbol, DateTime? from = null, DateTime? to = null);
    
    // Cross-Chain Operations
    Task<BridgeResult> BridgeAsync(BridgeRequest request);
    Task<BridgeStatus> GetBridgeStatusAsync(string bridgeId);
    Task<IEnumerable<BridgeInfo>> GetSupportedBridgesAsync(string symbol);
    
    // Swap Operations
    Task<SwapQuote> GetSwapQuoteAsync(SwapQuoteRequest request);
    Task<SwapResult> ExecuteSwapAsync(SwapRequest request);
    Task<IEnumerable<SwapInfo>> GetSwapHistoryAsync(string walletId, int limit = 50);
    
    // Compliance & Reserves
    Task<ReserveInfo> GetReserveInfoAsync(string symbol);
    Task<AttestationReport> GetLatestAttestationAsync(string symbol);
    Task<ComplianceStatus> CheckComplianceAsync(string walletId, string symbol);
    
    // Price & Market Data
    Task<PriceInfo> GetPriceAsync(string symbol, string quoteCurrency = "USD");
    Task<MarketData> GetMarketDataAsync(string symbol);
    
    // Fee Estimation
    Task<FeeEstimate> EstimateFeeAsync(FeeEstimateRequest request);
}

// Stablecoin Types
public record StablecoinInfo(string Symbol, string Name, string Issuer, string BackingType, IEnumerable<string> SupportedChains, decimal TotalSupply, decimal MarketCap, string ContractAddress, bool IsRegulated);
public record StablecoinBalance(string Symbol, string WalletId, decimal Available, decimal Locked, decimal Staked, decimal Total, string Chain);

// Transfer Types
public record TransferRequest(string FromWalletId, string ToAddress, string Symbol, decimal Amount, string Chain, string? Memo = null, bool Expedited = false);
public record BatchTransferRequest(string FromWalletId, string Symbol, string Chain, IEnumerable<TransferDestination> Destinations);
public record TransferDestination(string ToAddress, decimal Amount, string? Memo = null);
public record TransferResult(bool Success, string? TxId, string? TxHash, decimal? Fee, string Status, DateTime Timestamp, string? ErrorMessage);
public record TransactionInfo(string TxId, string TxHash, string FromAddress, string ToAddress, string Symbol, decimal Amount, decimal Fee, string Chain, string Status, int Confirmations, DateTime Timestamp);
public record TransactionQueryRequest(string? Symbol = null, string? Chain = null, DateTime? From = null, DateTime? To = null, string? Status = null, int Limit = 50, int Offset = 0);

// Mint/Burn Types
public record MintRequest(string Symbol, decimal Amount, string ToAddress, string Chain, string AuthorizationCode, string? Reference = null);
public record MintResult(bool Success, string? TxId, decimal Amount, string? ErrorMessage);
public record BurnRequest(string Symbol, decimal Amount, string FromWalletId, string Chain, string AuthorizationCode, string? Reference = null);
public record BurnResult(bool Success, string? TxId, decimal Amount, string? ErrorMessage);
public record MintBurnRecord(string TxId, string Type, string Symbol, decimal Amount, string Address, string Chain, DateTime Timestamp, string Reference);

// Bridge Types
public record BridgeRequest(string FromWalletId, string Symbol, decimal Amount, string SourceChain, string DestinationChain, string DestinationAddress);
public record BridgeResult(bool Success, string? BridgeId, string? SourceTxId, string Status, DateTime EstimatedCompletion, string? ErrorMessage);
public record BridgeStatus(string BridgeId, string Status, string? SourceTxId, string? DestinationTxId, decimal Amount, string SourceChain, string DestinationChain, DateTime InitiatedAt, DateTime? CompletedAt);
public record BridgeInfo(string BridgeId, string Name, string SourceChain, string DestinationChain, decimal MinAmount, decimal MaxAmount, decimal Fee, TimeSpan EstimatedTime);

// Swap Types
public record SwapQuoteRequest(string FromSymbol, string ToSymbol, decimal Amount, string Chain);
public record SwapQuote(string QuoteId, string FromSymbol, string ToSymbol, decimal FromAmount, decimal ToAmount, decimal Rate, decimal Fee, decimal Slippage, DateTime ExpiresAt);
public record SwapRequest(string WalletId, string QuoteId, decimal MaxSlippage = 0.5m);
public record SwapResult(bool Success, string? TxId, decimal FromAmount, decimal ToAmount, decimal ActualRate, decimal Fee, string? ErrorMessage);
public record SwapInfo(string TxId, string FromSymbol, string ToSymbol, decimal FromAmount, decimal ToAmount, decimal Rate, decimal Fee, DateTime Timestamp);

// Compliance Types
public record ReserveInfo(string Symbol, decimal TotalSupply, decimal TotalReserves, decimal ReserveRatio, IEnumerable<ReserveAsset> Assets, DateTime LastUpdated);
public record ReserveAsset(string AssetType, decimal Amount, decimal Percentage, string Custodian);
public record AttestationReport(string Symbol, string Auditor, DateTime Date, decimal TotalSupply, decimal TotalReserves, string Status, string ReportUrl);
public record ComplianceStatus(string WalletId, string Symbol, bool IsCompliant, IEnumerable<string> Issues, DateTime CheckedAt);

// Price Types
public record PriceInfo(string Symbol, string QuoteCurrency, decimal Price, decimal Change24h, decimal ChangePercent24h, DateTime Timestamp);
public record MarketData(string Symbol, decimal Price, decimal MarketCap, decimal Volume24h, decimal CirculatingSupply, decimal TotalSupply, int Rank);

// Fee Types
public record FeeEstimateRequest(string Symbol, string Chain, decimal Amount, string TransactionType = "transfer");
public record FeeEstimate(string Symbol, string Chain, decimal NetworkFee, decimal ServiceFee, decimal TotalFee, string FeeCurrency);

public record HealthCheckResult(bool IsHealthy, string Version, DateTime Timestamp, IEnumerable<string> SupportedStablecoins, int ActiveWallets);
