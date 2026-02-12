namespace KoreVirtualCardManager.Module.Services;

public interface IVirtualCardService
{
    // Health
    Task<HealthCheckResult> GetHealthAsync();
    
    // Card Management
    Task<VirtualCard> CreateCardAsync(CreateCardRequest request);
    Task<VirtualCard> GetCardAsync(string cardId);
    Task<IEnumerable<VirtualCard>> ListCardsAsync(CardQuery query);
    Task<bool> UpdateCardAsync(string cardId, CardUpdate update);
    Task<bool> ActivateCardAsync(string cardId);
    Task<bool> DeactivateCardAsync(string cardId);
    Task<bool> FreezeCardAsync(string cardId, string reason);
    Task<bool> UnfreezeCardAsync(string cardId);
    Task<bool> CancelCardAsync(string cardId, string reason);
    
    // Card Details
    Task<CardDetails> GetCardDetailsAsync(string cardId);
    Task<bool> RegenerateCardNumberAsync(string cardId);
    Task<bool> UpdateExpirationAsync(string cardId, DateTime newExpiration);
    Task<bool> UpdateCVVAsync(string cardId);
    
    // Spending Controls
    Task<SpendingLimits> GetSpendingLimitsAsync(string cardId);
    Task<bool> SetSpendingLimitsAsync(string cardId, SpendingLimits limits);
    Task<bool> SetMerchantRestrictionsAsync(string cardId, MerchantRestrictions restrictions);
    Task<MerchantRestrictions> GetMerchantRestrictionsAsync(string cardId);
    Task<bool> SetGeographicRestrictionsAsync(string cardId, GeographicRestrictions restrictions);
    Task<GeographicRestrictions> GetGeographicRestrictionsAsync(string cardId);
    
    // Transactions
    Task<CardTransaction> GetTransactionAsync(string transactionId);
    Task<IEnumerable<CardTransaction>> GetCardTransactionsAsync(string cardId, TransactionQuery query);
    Task<TransactionAuthorization> AuthorizeTransactionAsync(AuthorizationRequest request);
    Task<bool> CaptureTransactionAsync(string authorizationId, decimal amount);
    Task<bool> VoidTransactionAsync(string transactionId, string reason);
    Task<RefundResult> RefundTransactionAsync(string transactionId, RefundRequest request);
    
    // Balance & Funding
    Task<CardBalance> GetBalanceAsync(string cardId);
    Task<bool> LoadFundsAsync(string cardId, LoadFundsRequest request);
    Task<bool> UnloadFundsAsync(string cardId, UnloadFundsRequest request);
    Task<IEnumerable<FundingTransaction>> GetFundingHistoryAsync(string cardId, FundingQuery query);
    
    // Notifications & Alerts
    Task<bool> ConfigureAlertsAsync(string cardId, AlertConfiguration config);
    Task<AlertConfiguration> GetAlertConfigurationAsync(string cardId);
    Task<IEnumerable<CardAlert>> GetCardAlertsAsync(string cardId, AlertQuery query);
    Task<bool> AcknowledgeAlertAsync(string alertId);
    
    // Fraud Detection
    Task<FraudAnalysis> AnalyzeTransactionAsync(string transactionId);
    Task<IEnumerable<FraudAlert>> GetFraudAlertsAsync(string cardId);
    Task<bool> ReportFraudAsync(string cardId, FraudReport report);
    Task<bool> ResolveFraudAlertAsync(string alertId, FraudResolution resolution);
    
    // Reporting
    Task<CardStatement> GenerateStatementAsync(string cardId, DateTime from, DateTime to);
    Task<SpendingReport> GenerateSpendingReportAsync(string cardId, DateTime from, DateTime to);
}

// Card Types
public record CreateCardRequest(string UserId, string CardName, CardType Type, string Currency, SpendingLimits? Limits = null);
public record VirtualCard(string CardId, string UserId, string CardName, CardType Type, string Currency, CardStatus Status, DateTime CreatedAt, DateTime? ExpiresAt);
public record CardQuery(string? UserId = null, CardType? Type = null, CardStatus? Status = null, int Limit = 100);
public record CardUpdate(string? CardName = null, SpendingLimits? Limits = null);
public record CardDetails(string CardId, string CardNumber, string ExpirationMonth, string ExpirationYear, string CVV, string CardholderName);
public enum CardType { SingleUse, MultiUse, Subscription, Corporate, Travel }
public enum CardStatus { Active, Inactive, Frozen, Cancelled, Expired }

// Spending Control Types
public record SpendingLimits(decimal? DailyLimit, decimal? WeeklyLimit, decimal? MonthlyLimit, decimal? TransactionLimit, int? DailyTransactionCount);
public record MerchantRestrictions(IEnumerable<string>? AllowedMCCs = null, IEnumerable<string>? BlockedMCCs = null, IEnumerable<string>? AllowedMerchants = null, IEnumerable<string>? BlockedMerchants = null);
public record GeographicRestrictions(IEnumerable<string>? AllowedCountries = null, IEnumerable<string>? BlockedCountries = null, bool AllowOnlineTransactions = true, bool AllowInternational = true);

// Transaction Types
public record CardTransaction(string TransactionId, string CardId, decimal Amount, string Currency, string MerchantName, string MerchantCategory, TransactionStatus Status, DateTime Timestamp);
public record TransactionQuery(TransactionStatus? Status = null, DateTime? From = null, DateTime? To = null, decimal? MinAmount = null, decimal? MaxAmount = null, int Limit = 100);
public record AuthorizationRequest(string CardId, decimal Amount, string Currency, string MerchantId, string MerchantName, string MerchantCategory);
public record TransactionAuthorization(string AuthorizationId, string CardId, decimal Amount, bool Approved, string? DeclineReason, DateTime AuthorizedAt);
public record RefundRequest(decimal Amount, string Reason);
public record RefundResult(string RefundId, string TransactionId, decimal Amount, RefundStatus Status, DateTime ProcessedAt);
public enum TransactionStatus { Pending, Authorized, Captured, Voided, Refunded, Declined }
public enum RefundStatus { Pending, Processed, Failed }

// Balance Types
public record CardBalance(string CardId, decimal Available, decimal Pending, decimal Total, string Currency, DateTime AsOf);
public record LoadFundsRequest(decimal Amount, string SourceAccountId, string? Reference = null);
public record UnloadFundsRequest(decimal Amount, string DestinationAccountId, string? Reference = null);
public record FundingTransaction(string TransactionId, string CardId, FundingType Type, decimal Amount, string Currency, DateTime Timestamp, string? Reference);
public record FundingQuery(FundingType? Type = null, DateTime? From = null, DateTime? To = null, int Limit = 100);
public enum FundingType { Load, Unload, Adjustment }

// Alert Types
public record AlertConfiguration(bool TransactionAlerts, bool LowBalanceAlerts, decimal? LowBalanceThreshold, bool FraudAlerts, bool SpendingLimitAlerts);
public record CardAlert(string AlertId, string CardId, string AlertType, string Message, AlertSeverity Severity, DateTime CreatedAt, bool IsAcknowledged);
public record AlertQuery(string? AlertType = null, bool? IsAcknowledged = null, DateTime? From = null, DateTime? To = null, int Limit = 100);
public enum AlertSeverity { Info, Warning, Critical }

// Fraud Types
public record FraudAnalysis(string TransactionId, decimal RiskScore, IEnumerable<RiskFactor> RiskFactors, bool IsSuspicious, string? Recommendation);
public record RiskFactor(string Factor, decimal Score, string Description);
public record FraudAlert(string AlertId, string CardId, string TransactionId, string AlertType, decimal RiskScore, DateTime DetectedAt, FraudAlertStatus Status);
public record FraudReport(string TransactionId, string Description, DateTime IncidentDate);
public record FraudResolution(string ResolvedBy, string Resolution, bool IsConfirmedFraud);
public enum FraudAlertStatus { Open, Investigating, Resolved, FalsePositive }

// Reporting Types
public record CardStatement(string CardId, DateTime From, DateTime To, decimal OpeningBalance, decimal ClosingBalance, IEnumerable<StatementTransaction> Transactions, DateTime GeneratedAt);
public record StatementTransaction(DateTime Date, string Description, decimal Amount, decimal Balance);
public record SpendingReport(string CardId, DateTime From, DateTime To, decimal TotalSpent, IEnumerable<CategorySpending> ByCategory, IEnumerable<MerchantSpending> TopMerchants);
public record CategorySpending(string Category, decimal Amount, int TransactionCount, decimal Percentage);
public record MerchantSpending(string MerchantName, decimal Amount, int TransactionCount);

public record HealthCheckResult(bool IsHealthy, string Version, DateTime Timestamp, int ActiveCards, int TotalTransactions);
