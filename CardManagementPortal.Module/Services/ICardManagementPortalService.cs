using System;
using System.Collections.Generic;
using System.Threading.Tasks;

namespace CardManagementPortal.Module.Services;

public interface ICardManagementPortalService
{
    Task<DashboardData> GetDashboardDataAsync(string userId);
    Task<CardDetails> GetCardDetailsAsync(string cardId);
    Task<IEnumerable<CardSummary>> GetUserCardsAsync(string userId);
    Task<TransactionHistory> GetTransactionHistoryAsync(string cardId, DateTime startDate, DateTime endDate, int page, int pageSize);
    Task<CardSettings> GetCardSettingsAsync(string cardId);
    Task<CardSettings> UpdateCardSettingsAsync(string cardId, CardSettingsUpdate update);
    Task<SpendingAnalytics> GetSpendingAnalyticsAsync(string cardId, DateTime startDate, DateTime endDate);
    Task<RewardsInfo> GetRewardsInfoAsync(string cardId);
    Task<RedemptionResult> RedeemRewardsAsync(string cardId, RedemptionRequest request);
    Task<DisputeResult> FileDisputeAsync(string cardId, DisputeRequest request);
    Task<IEnumerable<DisputeInfo>> GetDisputesAsync(string cardId);
    Task<NotificationPreferences> GetNotificationPreferencesAsync(string userId);
    Task<NotificationPreferences> UpdateNotificationPreferencesAsync(string userId, NotificationPreferencesUpdate update);
    Task<PortalHealth> GetHealthAsync();
}

public record DashboardData(
    string UserId,
    int TotalCards,
    decimal TotalBalance,
    decimal TotalAvailableCredit,
    decimal TotalSpentThisMonth,
    int PendingTransactions,
    int UnreadNotifications,
    IEnumerable<CardSummary> Cards,
    IEnumerable<RecentTransaction> RecentTransactions);

public record CardSummary(
    string CardId,
    string CardType,
    string Last4,
    string Status,
    decimal Balance,
    decimal AvailableCredit,
    decimal CreditLimit,
    DateTime ExpiryDate);

public record CardDetails(
    string CardId,
    string CardType,
    string CardholderName,
    string Last4,
    string Status,
    decimal Balance,
    decimal AvailableCredit,
    decimal CreditLimit,
    DateTime ExpiryDate,
    DateTime IssuedDate,
    string BillingAddress,
    CardLimits Limits,
    CardFeatures Features);

public record CardLimits(
    decimal DailySpendLimit,
    decimal DailyAtmLimit,
    decimal SingleTransactionLimit,
    decimal OnlineTransactionLimit);

public record CardFeatures(
    bool ContactlessEnabled,
    bool OnlineTransactionsEnabled,
    bool InternationalEnabled,
    bool AtmWithdrawalsEnabled,
    bool RecurringPaymentsEnabled);

public record TransactionHistory(
    string CardId,
    int TotalCount,
    int Page,
    int PageSize,
    IEnumerable<TransactionDetail> Transactions);

public record TransactionDetail(
    string TransactionId,
    DateTime Date,
    string Description,
    string MerchantName,
    string MerchantCategory,
    decimal Amount,
    string Currency,
    string Status,
    string Type,
    int? RewardsEarned);

public record RecentTransaction(
    string TransactionId,
    DateTime Date,
    string MerchantName,
    decimal Amount,
    string Currency);

public record CardSettings(
    string CardId,
    CardLimits Limits,
    CardFeatures Features,
    string PreferredCurrency,
    bool AutoPayEnabled,
    decimal? AutoPayAmount,
    string StatementDelivery);

public record CardSettingsUpdate(
    CardLimits? Limits,
    CardFeatures? Features,
    string? PreferredCurrency,
    bool? AutoPayEnabled,
    decimal? AutoPayAmount,
    string? StatementDelivery);

public record SpendingAnalytics(
    string CardId,
    DateTime PeriodStart,
    DateTime PeriodEnd,
    decimal TotalSpent,
    Dictionary<string, decimal> SpendingByCategory,
    Dictionary<string, decimal> SpendingByMerchant,
    IEnumerable<DailySpending> DailySpending,
    decimal AverageTransactionAmount,
    int TransactionCount);

public record DailySpending(DateTime Date, decimal Amount);

public record RewardsInfo(
    string CardId,
    int PointsBalance,
    int PointsEarnedThisMonth,
    int PointsRedeemedThisMonth,
    decimal CashbackBalance,
    decimal CashbackEarnedThisMonth,
    int TierLevel,
    string TierName,
    int PointsToNextTier,
    IEnumerable<RewardOption> AvailableRedemptions);

public record RewardOption(
    string Id,
    string Name,
    string Description,
    int PointsCost,
    string Category);

public record RedemptionRequest(
    string RewardOptionId,
    int PointsToRedeem,
    string DeliveryMethod);

public record RedemptionResult(
    bool Success,
    string RedemptionId,
    int PointsRedeemed,
    int NewPointsBalance,
    string Message);

public record DisputeRequest(
    string TransactionId,
    string DisputeReason,
    string Description,
    decimal DisputedAmount,
    IEnumerable<string> SupportingDocuments);

public record DisputeResult(
    bool Success,
    string DisputeId,
    string Status,
    string Message,
    DateTime CreatedAt);

public record DisputeInfo(
    string DisputeId,
    string TransactionId,
    string Reason,
    decimal Amount,
    string Status,
    DateTime CreatedAt,
    DateTime? ResolvedAt,
    string Resolution);

public record NotificationPreferences(
    string UserId,
    bool EmailEnabled,
    bool SmsEnabled,
    bool PushEnabled,
    bool TransactionAlerts,
    bool FraudAlerts,
    bool StatementReady,
    bool PaymentReminders,
    bool PromotionalOffers,
    decimal? TransactionAlertThreshold);

public record NotificationPreferencesUpdate(
    bool? EmailEnabled,
    bool? SmsEnabled,
    bool? PushEnabled,
    bool? TransactionAlerts,
    bool? FraudAlerts,
    bool? StatementReady,
    bool? PaymentReminders,
    bool? PromotionalOffers,
    decimal? TransactionAlertThreshold);

public record PortalHealth(
    bool IsHealthy,
    int ActiveUsers,
    int CardsManaged,
    long TransactionsToday,
    decimal AverageResponseTimeMs);
