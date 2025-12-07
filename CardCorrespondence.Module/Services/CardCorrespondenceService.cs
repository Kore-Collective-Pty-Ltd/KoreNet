using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;

namespace CardCorrespondence.Module.Services;

public class CardCorrespondenceService : ICardCorrespondenceService
{
    private readonly ILogger<CardCorrespondenceService> _logger;
    private readonly ConcurrentDictionary<string, CorrespondenceHistory> _history = new();
    private readonly ConcurrentDictionary<string, CorrespondenceTemplate> _templates = new();
    private long _emailsSentToday;
    private long _smsSentToday;

    public CardCorrespondenceService(ILogger<CardCorrespondenceService> logger)
    {
        _logger = logger;
        InitializeTemplates();
    }

    private void InitializeTemplates()
    {
        var templates = new[]
        {
            new CorrespondenceTemplate("stmt-001", "Monthly Statement", "statement", "Your Card Statement for {Period}", "Dear {Name}, please find your statement attached.", new[] { "Name", "Period" }, true),
            new CorrespondenceTemplate("txn-001", "Transaction Alert", "alert", "Transaction Alert: {Amount} at {Merchant}", "A transaction of {Amount} was made at {Merchant}.", new[] { "Amount", "Merchant" }, true),
            new CorrespondenceTemplate("act-001", "Card Activation", "activation", "Your Card Has Been Activated", "Dear {Name}, your card ending in {Last4} is now active.", new[] { "Name", "Last4" }, true),
            new CorrespondenceTemplate("fraud-001", "Fraud Alert", "fraud", "URGENT: Suspicious Activity Detected", "We detected suspicious activity on your card.", new[] { "Amount", "Merchant" }, true),
            new CorrespondenceTemplate("exp-001", "Expiry Reminder", "expiry", "Your Card Will Expire Soon", "Your card ending in {Last4} will expire on {ExpiryDate}.", new[] { "Last4", "ExpiryDate" }, true)
        };

        foreach (var template in templates)
        {
            _templates[template.Id] = template;
        }
    }

    public Task<CorrespondenceResult> SendCardStatementAsync(StatementRequest request)
    {
        _logger.LogInformation("Sending card statement for card {CardId} to {Email}", request.CardId, request.CardholderEmail);

        var correspondenceId = Guid.NewGuid().ToString();
        System.Threading.Interlocked.Increment(ref _emailsSentToday);

        RecordHistory(correspondenceId, request.CardId, "statement", "Monthly Statement", "email");

        return Task.FromResult(new CorrespondenceResult(
            true,
            correspondenceId,
            "email",
            "Statement sent successfully",
            DateTime.UtcNow));
    }

    public Task<CorrespondenceResult> SendTransactionAlertAsync(TransactionAlertRequest request)
    {
        _logger.LogInformation("Sending transaction alert for {Amount} {Currency} at {Merchant}",
            request.Amount, request.Currency, request.MerchantName);

        var correspondenceId = Guid.NewGuid().ToString();
        System.Threading.Interlocked.Increment(ref _smsSentToday);

        RecordHistory(correspondenceId, request.CardId, "alert", $"Transaction: {request.Amount} {request.Currency}", "sms");

        return Task.FromResult(new CorrespondenceResult(
            true,
            correspondenceId,
            "sms",
            "Transaction alert sent",
            DateTime.UtcNow));
    }

    public Task<CorrespondenceResult> SendCardActivationNoticeAsync(ActivationNoticeRequest request)
    {
        _logger.LogInformation("Sending activation notice for card {CardId}", request.CardId);

        var correspondenceId = Guid.NewGuid().ToString();
        System.Threading.Interlocked.Increment(ref _emailsSentToday);

        RecordHistory(correspondenceId, request.CardId, "activation", "Card Activated", "email");

        return Task.FromResult(new CorrespondenceResult(
            true,
            correspondenceId,
            "email",
            "Activation notice sent",
            DateTime.UtcNow));
    }

    public Task<CorrespondenceResult> SendPinReminderAsync(PinReminderRequest request)
    {
        _logger.LogInformation("Sending PIN reminder for card {CardId} via {Method}",
            request.CardId, request.DeliveryMethod);

        var correspondenceId = Guid.NewGuid().ToString();

        if (request.DeliveryMethod == "sms")
            System.Threading.Interlocked.Increment(ref _smsSentToday);
        else
            System.Threading.Interlocked.Increment(ref _emailsSentToday);

        RecordHistory(correspondenceId, request.CardId, "pin_reminder", "PIN Reminder", request.DeliveryMethod);

        return Task.FromResult(new CorrespondenceResult(
            true,
            correspondenceId,
            request.DeliveryMethod,
            "PIN reminder sent",
            DateTime.UtcNow));
    }

    public Task<CorrespondenceResult> SendFraudAlertAsync(FraudAlertRequest request)
    {
        _logger.LogInformation("Sending URGENT fraud alert for card {CardId}: {FraudType}",
            request.CardId, request.FraudType);

        var correspondenceId = Guid.NewGuid().ToString();
        System.Threading.Interlocked.Increment(ref _smsSentToday);
        System.Threading.Interlocked.Increment(ref _emailsSentToday);

        RecordHistory(correspondenceId, request.CardId, "fraud_alert", $"Fraud Alert: {request.FraudType}", "sms+email");

        return Task.FromResult(new CorrespondenceResult(
            true,
            correspondenceId,
            "sms+email",
            "Fraud alert sent via SMS and email",
            DateTime.UtcNow));
    }

    public Task<CorrespondenceResult> SendLimitChangeNotificationAsync(LimitChangeRequest request)
    {
        _logger.LogInformation("Sending limit change notification for card {CardId}: {LimitType} changed from {Old} to {New}",
            request.CardId, request.LimitType, request.OldLimit, request.NewLimit);

        var correspondenceId = Guid.NewGuid().ToString();
        System.Threading.Interlocked.Increment(ref _emailsSentToday);

        RecordHistory(correspondenceId, request.CardId, "limit_change", $"Limit Changed: {request.LimitType}", "email");

        return Task.FromResult(new CorrespondenceResult(
            true,
            correspondenceId,
            "email",
            "Limit change notification sent",
            DateTime.UtcNow));
    }

    public Task<CorrespondenceResult> SendCardExpiryReminderAsync(ExpiryReminderRequest request)
    {
        _logger.LogInformation("Sending expiry reminder for card {CardId}: expires in {Days} days",
            request.CardId, request.DaysUntilExpiry);

        var correspondenceId = Guid.NewGuid().ToString();
        System.Threading.Interlocked.Increment(ref _emailsSentToday);

        RecordHistory(correspondenceId, request.CardId, "expiry_reminder", $"Card Expires in {request.DaysUntilExpiry} Days", "email");

        return Task.FromResult(new CorrespondenceResult(
            true,
            correspondenceId,
            "email",
            "Expiry reminder sent",
            DateTime.UtcNow));
    }

    public Task<CorrespondenceResult> SendReplacementCardNoticeAsync(ReplacementNoticeRequest request)
    {
        _logger.LogInformation("Sending replacement card notice for card {CardId}: {Reason}",
            request.CardId, request.ReplacementReason);

        var correspondenceId = Guid.NewGuid().ToString();
        System.Threading.Interlocked.Increment(ref _emailsSentToday);

        RecordHistory(correspondenceId, request.CardId, "replacement", $"Replacement Card: {request.ReplacementReason}", "email");

        return Task.FromResult(new CorrespondenceResult(
            true,
            correspondenceId,
            "email",
            $"Replacement notice sent. Tracking: {request.TrackingNumber}",
            DateTime.UtcNow));
    }

    public Task<CorrespondenceResult> SendDisputeUpdateAsync(DisputeUpdateRequest request)
    {
        _logger.LogInformation("Sending dispute update for card {CardId}: dispute {DisputeId} is {Status}",
            request.CardId, request.DisputeId, request.DisputeStatus);

        var correspondenceId = Guid.NewGuid().ToString();
        System.Threading.Interlocked.Increment(ref _emailsSentToday);

        RecordHistory(correspondenceId, request.CardId, "dispute_update", $"Dispute {request.DisputeId}: {request.DisputeStatus}", "email");

        return Task.FromResult(new CorrespondenceResult(
            true,
            correspondenceId,
            "email",
            "Dispute update sent",
            DateTime.UtcNow));
    }

    public Task<CorrespondenceResult> SendRewardsSummaryAsync(RewardsSummaryRequest request)
    {
        _logger.LogInformation("Sending rewards summary for card {CardId}: {Points} points balance",
            request.CardId, request.PointsBalance);

        var correspondenceId = Guid.NewGuid().ToString();
        System.Threading.Interlocked.Increment(ref _emailsSentToday);

        RecordHistory(correspondenceId, request.CardId, "rewards_summary", $"Rewards Summary: {request.PointsBalance} Points", "email");

        return Task.FromResult(new CorrespondenceResult(
            true,
            correspondenceId,
            "email",
            "Rewards summary sent",
            DateTime.UtcNow));
    }

    public Task<IEnumerable<CorrespondenceHistory>> GetCorrespondenceHistoryAsync(string cardId)
    {
        var history = _history.Values
            .Where(h => h.CardId == cardId)
            .OrderByDescending(h => h.SentAt)
            .AsEnumerable();
        return Task.FromResult(history);
    }

    public Task<CorrespondenceTemplate> GetTemplateAsync(string templateId)
    {
        _templates.TryGetValue(templateId, out var template);
        return Task.FromResult(template!);
    }

    public Task<IEnumerable<CorrespondenceTemplate>> ListTemplatesAsync()
    {
        return Task.FromResult(_templates.Values.AsEnumerable());
    }

    public Task<CorrespondenceHealth> GetHealthAsync()
    {
        var totalSent = _emailsSentToday + _smsSentToday;
        return Task.FromResult(new CorrespondenceHealth(
            true,
            _templates.Count,
            _emailsSentToday,
            _smsSentToday,
            totalSent > 0 ? 0.98m : 1.0m));
    }

    private void RecordHistory(string id, string cardId, string type, string subject, string method)
    {
        _history[id] = new CorrespondenceHistory(
            id,
            cardId,
            type,
            subject,
            method,
            "delivered",
            DateTime.UtcNow,
            DateTime.UtcNow.AddSeconds(2));
    }
}
