using System;
using System.Collections.Generic;
using System.Threading.Tasks;

namespace CardCorrespondence.Module.Services;

public interface ICardCorrespondenceService
{
    Task<CorrespondenceResult> SendCardStatementAsync(StatementRequest request);
    Task<CorrespondenceResult> SendTransactionAlertAsync(TransactionAlertRequest request);
    Task<CorrespondenceResult> SendCardActivationNoticeAsync(ActivationNoticeRequest request);
    Task<CorrespondenceResult> SendPinReminderAsync(PinReminderRequest request);
    Task<CorrespondenceResult> SendFraudAlertAsync(FraudAlertRequest request);
    Task<CorrespondenceResult> SendLimitChangeNotificationAsync(LimitChangeRequest request);
    Task<CorrespondenceResult> SendCardExpiryReminderAsync(ExpiryReminderRequest request);
    Task<CorrespondenceResult> SendReplacementCardNoticeAsync(ReplacementNoticeRequest request);
    Task<CorrespondenceResult> SendDisputeUpdateAsync(DisputeUpdateRequest request);
    Task<CorrespondenceResult> SendRewardsSummaryAsync(RewardsSummaryRequest request);
    Task<IEnumerable<CorrespondenceHistory>> GetCorrespondenceHistoryAsync(string cardId);
    Task<CorrespondenceTemplate> GetTemplateAsync(string templateId);
    Task<IEnumerable<CorrespondenceTemplate>> ListTemplatesAsync();
    Task<CorrespondenceHealth> GetHealthAsync();
}

public record StatementRequest(
    string CardId,
    string CardholderEmail,
    DateTime StatementPeriodStart,
    DateTime StatementPeriodEnd,
    decimal OpeningBalance,
    decimal ClosingBalance,
    decimal TotalDebits,
    decimal TotalCredits,
    decimal MinimumPayment,
    DateTime PaymentDueDate,
    IEnumerable<StatementTransaction> Transactions);

public record StatementTransaction(
    DateTime Date,
    string Description,
    string MerchantName,
    decimal Amount,
    string Currency,
    string Category);

public record TransactionAlertRequest(
    string CardId,
    string CardholderEmail,
    string CardholderPhone,
    string TransactionId,
    decimal Amount,
    string Currency,
    string MerchantName,
    string MerchantLocation,
    DateTime TransactionTime,
    string AlertType);

public record ActivationNoticeRequest(
    string CardId,
    string CardholderEmail,
    string CardholderName,
    string CardLast4,
    string CardType,
    DateTime ActivationDate);

public record PinReminderRequest(
    string CardId,
    string CardholderEmail,
    string CardholderName,
    string DeliveryMethod);

public record FraudAlertRequest(
    string CardId,
    string CardholderEmail,
    string CardholderPhone,
    string TransactionId,
    decimal Amount,
    string MerchantName,
    string FraudType,
    string ActionRequired);

public record LimitChangeRequest(
    string CardId,
    string CardholderEmail,
    string LimitType,
    decimal OldLimit,
    decimal NewLimit,
    string Currency,
    DateTime EffectiveDate);

public record ExpiryReminderRequest(
    string CardId,
    string CardholderEmail,
    string CardholderName,
    string CardLast4,
    DateTime ExpiryDate,
    int DaysUntilExpiry);

public record ReplacementNoticeRequest(
    string CardId,
    string CardholderEmail,
    string CardholderName,
    string OldCardLast4,
    string NewCardLast4,
    string ReplacementReason,
    string TrackingNumber,
    DateTime EstimatedDelivery);

public record DisputeUpdateRequest(
    string CardId,
    string CardholderEmail,
    string DisputeId,
    string DisputeStatus,
    string UpdateMessage,
    decimal DisputedAmount,
    DateTime UpdateDate);

public record RewardsSummaryRequest(
    string CardId,
    string CardholderEmail,
    int PointsEarned,
    int PointsRedeemed,
    int PointsBalance,
    decimal CashbackEarned,
    DateTime PeriodStart,
    DateTime PeriodEnd);

public record CorrespondenceResult(
    bool Success,
    string CorrespondenceId,
    string DeliveryMethod,
    string Message,
    DateTime SentAt);

public record CorrespondenceHistory(
    string Id,
    string CardId,
    string Type,
    string Subject,
    string DeliveryMethod,
    string Status,
    DateTime SentAt,
    DateTime? DeliveredAt);

public record CorrespondenceTemplate(
    string Id,
    string Name,
    string Type,
    string Subject,
    string BodyTemplate,
    IEnumerable<string> RequiredFields,
    bool IsActive);

public record CorrespondenceHealth(
    bool IsHealthy,
    int TemplatesLoaded,
    long EmailsSentToday,
    long SmsSentToday,
    decimal DeliverySuccessRate);
