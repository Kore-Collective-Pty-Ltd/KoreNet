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
public record CreateCardRequest(string UserId, string CardName, CardType CardType, string Currency, SpendingLimits? Limits = null);
public record VirtualCard(string CardId, string UserId, string CardName, string CardType, string Status, string Currency, decimal SpendingLimit, DateTime CreatedAt, DateTime? LastUsed);
public record CardQuery(string? UserId = null, CardStatus? Status = null, CardType? CardType = null, int Limit = 100, int Offset = 0);
public record CardUpdate(string? CardName = null, decimal? SpendingLimit = null, string? Currency = null);
public record CardDetails(string CardId, string CardNumber, int ExpirationMonth, int ExpirationYear, string CVV, string CardholderName, string? BillingAddress = null);
public enum CardType { SingleUse, MultiUse, Subscription, Corporate, Travel }
public enum CardStatus { Active, Inactive, Frozen, Cancelled, Expired }

// Spending Control Types
public record SpendingLimits(decimal? DailyLimit, decimal? WeeklyLimit, decimal? MonthlyLimit, decimal? TransactionLimit, int? DailyTransactionCount);
public record MerchantRestrictions(IEnumerable<string>? AllowedCategories = null, IEnumerable<string>? BlockedCategories = null, IEnumerable<string>? AllowedMerchants = null, IEnumerable<string>? BlockedMerchants = null);
public record GeographicRestrictions(IEnumerable<string>? AllowedCountries = null, IEnumerable<string>? BlockedCountries = null, IEnumerable<string>? AllowedRegions = null);

// Transaction Types
public record CardTransaction(string TransactionId, string CardId, string Type, decimal Amount, string Currency, string? MerchantName, string Status, DateTime Timestamp);
public record TransactionQuery(TransactionStatus? Status = null, DateTime? From = null, DateTime? To = null, decimal? MinAmount = null, decimal? MaxAmount = null, int Limit = 100, int Offset = 0);
public record AuthorizationRequest(string CardId, decimal Amount, string Currency, string MerchantId, string MerchantName, string MerchantCategory, string? Description = null);
public record TransactionAuthorization(string AuthorizationId, string CardId, decimal Amount, bool Approved, string? DeclineReason, DateTime AuthorizedAt);
public record RefundRequest(decimal Amount, string Reason);
public record RefundResult(string RefundId, string TransactionId, decimal Amount, RefundStatus Status, DateTime ProcessedAt);
public enum TransactionStatus { Pending, Authorized, Captured, Voided, Refunded, Declined }
public enum RefundStatus { Pending, Processed, Failed }

// Balance Types
public record CardBalance(string CardId, decimal Available, decimal Pending, decimal Total, string Currency, DateTime AsOf);
public record LoadFundsRequest(decimal Amount, string Currency, string SourceAccountId, string? Reference = null);
public record UnloadFundsRequest(decimal Amount, string Currency, string DestinationAccountId, string? Reference = null);
public record FundingTransaction(string TransactionId, string Type, decimal Amount, string Currency, string Status, DateTime Timestamp);
public record FundingQuery(FundingType? Type = null, DateTime? From = null, DateTime? To = null, int Limit = 100);
public enum FundingType { Load, Unload, Adjustment }

// Alert Types
public record AlertConfiguration(bool TransactionAlerts, bool BalanceAlerts, bool FraudAlerts, decimal ThresholdAmount);
public record CardAlert(string AlertId, string AlertType, string Message, DateTime Timestamp, bool Acknowledged);
public record AlertQuery(string? Type = null, bool? Acknowledged = null, DateTime? From = null, DateTime? To = null, int Limit = 100);
public enum AlertSeverity { Info, Warning, Critical }

// Fraud Types
public record FraudAnalysis(string TransactionId, decimal RiskScore, string RiskLevel, bool Flagged, string[] Reasons);
public record FraudAlert(string AlertId, string TransactionId, decimal RiskScore, string Reason, string Status, DateTime Timestamp);
public record FraudReport(string TransactionId, string Description, string Category);
public record FraudResolution(string Decision, string Notes);
public enum FraudAlertStatus { Open, Investigating, Resolved, FalsePositive }

// Reporting Types
public record CardStatement(string StatementId, string CardId, DateTime From, DateTime To, decimal OpeningBalance, decimal ClosingBalance, decimal TotalDebits, decimal TotalCredits, int TransactionCount);
public record SpendingReport(string CardId, DateTime From, DateTime To, decimal TotalSpent, string Currency, int TransactionCount, string? TopCategory);

public record HealthCheckResult(bool IsHealthy, string Version, DateTime Timestamp, int ActiveCards, int TotalTransactions);
