namespace LiquidityCard.Module.Services;

public interface ILiquidityCardService
{
    // Health
    Task<HealthCheckResult> GetHealthAsync();
    
    // Liquidity Card Management
    Task<CardResult> IssueCardAsync(IssueCardRequest request);
    Task<CardInfo> GetCardAsync(string cardId);
    Task<IEnumerable<CardInfo>> GetCardsForUserAsync(string userId);
    Task<bool> ActivateCardAsync(string cardId);
    Task<bool> SuspendCardAsync(string cardId, string reason);
    Task<bool> CloseCardAsync(string cardId, string reason);
    
    // Balance & Funding
    Task<BalanceInfo> GetBalanceAsync(string cardId);
    Task<FundingResult> FundCardAsync(FundCardRequest request);
    Task<FundingResult> AutoFundAsync(string cardId, AutoFundRequest request);
    Task<WithdrawResult> WithdrawFromCardAsync(WithdrawRequest request);
    Task<IEnumerable<FundingHistory>> GetFundingHistoryAsync(string cardId, int limit = 50);
    
    // Liquidity Pool Integration
    Task<PoolLinkResult> LinkToLiquidityPoolAsync(string cardId, string poolId);
    Task<bool> UnlinkFromLiquidityPoolAsync(string cardId);
    Task<PoolInfo> GetLinkedPoolAsync(string cardId);
    Task<IEnumerable<AvailablePool>> GetAvailablePoolsAsync(string currency);
    
    // Spending Controls
    Task<bool> SetSpendingLimitsAsync(string cardId, SpendingLimits limits);
    Task<SpendingLimits> GetSpendingLimitsAsync(string cardId);
    Task<bool> SetMerchantRestrictionsAsync(string cardId, MerchantRestrictions restrictions);
    Task<MerchantRestrictions> GetMerchantRestrictionsAsync(string cardId);
    
    // Transaction Management
    Task<TransactionResult> ProcessTransactionAsync(TransactionRequest request);
    Task<TransactionInfo> GetTransactionAsync(string transactionId);
    Task<IEnumerable<TransactionInfo>> GetTransactionsAsync(string cardId, TransactionQueryRequest query);
    Task<RefundResult> RefundTransactionAsync(string transactionId, decimal? amount = null);
    
    // Rewards & Cashback
    Task<RewardsInfo> GetRewardsBalanceAsync(string cardId);
    Task<RedeemResult> RedeemRewardsAsync(string cardId, RedeemRequest request);
    Task<IEnumerable<RewardsHistory>> GetRewardsHistoryAsync(string cardId, int limit = 50);
    
    // Virtual Card Operations
    Task<VirtualCardResult> CreateVirtualCardAsync(string cardId, VirtualCardRequest request);
    Task<VirtualCardInfo> GetVirtualCardAsync(string virtualCardId);
    Task<bool> DeleteVirtualCardAsync(string virtualCardId);
    Task<IEnumerable<VirtualCardInfo>> GetVirtualCardsAsync(string cardId);
    
    // Notifications
    Task<bool> SetNotificationPreferencesAsync(string cardId, NotificationPreferences preferences);
    Task<NotificationPreferences> GetNotificationPreferencesAsync(string cardId);
}

// Card Types
public record IssueCardRequest(string UserId, string CardType, string Currency, string? PoolId = null, Dictionary<string, object>? Metadata = null);
public record CardResult(bool Success, string? CardId, string? CardNumber, string? CVV, string? ExpiryDate, string? ErrorMessage);
public record CardInfo(string CardId, string UserId, string CardType, string CardNumberMasked, string Currency, string Status, DateTime IssuedAt, DateTime? ExpiresAt, string? LinkedPoolId);

// Balance Types
public record BalanceInfo(string CardId, decimal Available, decimal Pending, decimal Reserved, decimal Total, string Currency, DateTime AsOf);
public record FundCardRequest(string CardId, decimal Amount, string SourceType, string SourceId, string? Reference = null);
public record FundingResult(bool Success, string? FundingId, decimal Amount, string Status, DateTime? CompletedAt, string? ErrorMessage);
public record AutoFundRequest(decimal Threshold, decimal FundAmount, string SourceId, bool IsEnabled);
public record WithdrawRequest(string CardId, decimal Amount, string DestinationType, string DestinationId);
public record WithdrawResult(bool Success, string? WithdrawalId, decimal Amount, string Status, string? ErrorMessage);
public record FundingHistory(string FundingId, string Type, decimal Amount, string SourceType, string Status, DateTime Timestamp);

// Pool Types
public record PoolLinkResult(bool Success, string? LinkId, string PoolId, string? ErrorMessage);
public record PoolInfo(string PoolId, string Name, string Currency, decimal TotalLiquidity, decimal AvailableLiquidity, decimal APY, string Status);
public record AvailablePool(string PoolId, string Name, string Currency, decimal MinDeposit, decimal APY, string RiskLevel);

// Spending Control Types
public record SpendingLimits(decimal DailyLimit, decimal WeeklyLimit, decimal MonthlyLimit, decimal PerTransactionLimit, decimal? AtmWithdrawalLimit = null);
public record MerchantRestrictions(IEnumerable<string>? AllowedMCCs = null, IEnumerable<string>? BlockedMCCs = null, IEnumerable<string>? AllowedCountries = null, IEnumerable<string>? BlockedCountries = null);

// Transaction Types
public record TransactionRequest(string CardId, decimal Amount, string Currency, string MerchantId, string MerchantName, string MCC);
public record TransactionResult(bool Success, string? TransactionId, string Status, decimal? AuthorizedAmount, string? ErrorCode, string? ErrorMessage);
public record TransactionInfo(string TransactionId, string CardId, decimal Amount, string Currency, string MerchantName, string MCC, string Status, DateTime Timestamp, decimal? RewardsEarned);
public record TransactionQueryRequest(DateTime? From = null, DateTime? To = null, string? Status = null, decimal? MinAmount = null, decimal? MaxAmount = null, int Limit = 50);
public record RefundResult(bool Success, string? RefundId, decimal RefundedAmount, string? ErrorMessage);

// Rewards Types
public record RewardsInfo(string CardId, decimal AvailablePoints, decimal PendingPoints, decimal LifetimePoints, decimal CashbackRate);
public record RedeemRequest(decimal Points, string RedemptionType, string? DestinationId = null);
public record RedeemResult(bool Success, string? RedemptionId, decimal PointsRedeemed, decimal? CashValue, string? ErrorMessage);
public record RewardsHistory(string RewardId, string Type, decimal Points, string Description, DateTime Timestamp);

// Virtual Card Types
public record VirtualCardRequest(string Purpose, decimal? SpendingLimit = null, DateTime? ExpiresAt = null, MerchantRestrictions? Restrictions = null);
public record VirtualCardResult(bool Success, string? VirtualCardId, string? CardNumber, string? CVV, string? ExpiryDate, string? ErrorMessage);
public record VirtualCardInfo(string VirtualCardId, string ParentCardId, string CardNumberMasked, string Purpose, decimal? SpendingLimit, string Status, DateTime CreatedAt, DateTime? ExpiresAt);

// Notification Types
public record NotificationPreferences(bool TransactionAlerts, bool LowBalanceAlerts, decimal? LowBalanceThreshold, bool FundingAlerts, bool SecurityAlerts, IEnumerable<string> NotificationChannels);

public record HealthCheckResult(bool IsHealthy, string Version, DateTime Timestamp, int ActiveCards, int LinkedPools);
