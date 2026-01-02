using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;

namespace CardCorrespondence.Module.Services;

/// <summary>
/// PRODUCTION Card Correspondence Service
/// All methods require real email/SMS provider integration - no in-memory storage allowed
/// </summary>
public class CardCorrespondenceService : ICardCorrespondenceService
{
    private readonly ILogger<CardCorrespondenceService> _logger;
    private readonly IHttpClientFactory _httpClientFactory;

    // PRODUCTION: In-memory storage removed - all correspondence must be sent via real providers
    // ConcurrentDictionary storage patterns are NOT allowed in production

    public CardCorrespondenceService(ILogger<CardCorrespondenceService> logger, IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _httpClientFactory = httpClientFactory;
    }

    public Task<CorrespondenceResult> SendCardStatementAsync(StatementRequest request)
    {
        _logger.LogError("PRODUCTION: SendCardStatementAsync requires real email provider integration");
        throw new InvalidOperationException(
            "Card statement sending requires real email provider integration (SendGrid, SES, etc.). " +
            "No simulated correspondence allowed in production.");
    }

    public Task<CorrespondenceResult> SendTransactionAlertAsync(TransactionAlertRequest request)
    {
        _logger.LogError("PRODUCTION: SendTransactionAlertAsync requires real SMS/email provider integration");
        throw new InvalidOperationException(
            "Transaction alert sending requires real SMS/email provider integration (Twilio, SendGrid, etc.). " +
            "No simulated correspondence allowed in production.");
    }

    public Task<CorrespondenceResult> SendCardActivationNoticeAsync(ActivationNoticeRequest request)
    {
        _logger.LogError("PRODUCTION: SendCardActivationNoticeAsync requires real email provider integration");
        throw new InvalidOperationException(
            "Card activation notice requires real email provider integration. " +
            "No simulated correspondence allowed in production.");
    }

    public Task<CorrespondenceResult> SendPinReminderAsync(PinReminderRequest request)
    {
        _logger.LogError("PRODUCTION: SendPinReminderAsync requires real SMS/email provider integration");
        throw new InvalidOperationException(
            "PIN reminder sending requires real SMS/email provider integration. " +
            "No simulated correspondence allowed in production.");
    }

    public Task<CorrespondenceResult> SendFraudAlertAsync(FraudAlertRequest request)
    {
        _logger.LogError("PRODUCTION: SendFraudAlertAsync requires real SMS/email provider integration");
        throw new InvalidOperationException(
            "Fraud alert sending requires real SMS/email provider integration. " +
            "No simulated correspondence allowed in production.");
    }

    public Task<CorrespondenceResult> SendLimitChangeNotificationAsync(LimitChangeRequest request)
    {
        _logger.LogError("PRODUCTION: SendLimitChangeNotificationAsync requires real email provider integration");
        throw new InvalidOperationException(
            "Limit change notification requires real email provider integration. " +
            "No simulated correspondence allowed in production.");
    }

    public Task<CorrespondenceResult> SendCardExpiryReminderAsync(ExpiryReminderRequest request)
    {
        _logger.LogError("PRODUCTION: SendCardExpiryReminderAsync requires real email provider integration");
        throw new InvalidOperationException(
            "Card expiry reminder requires real email provider integration. " +
            "No simulated correspondence allowed in production.");
    }

    public Task<CorrespondenceResult> SendReplacementCardNoticeAsync(ReplacementNoticeRequest request)
    {
        _logger.LogError("PRODUCTION: SendReplacementCardNoticeAsync requires real email provider integration");
        throw new InvalidOperationException(
            "Replacement card notice requires real email provider integration. " +
            "No simulated correspondence allowed in production.");
    }

    public Task<CorrespondenceResult> SendDisputeUpdateAsync(DisputeUpdateRequest request)
    {
        _logger.LogError("PRODUCTION: SendDisputeUpdateAsync requires real email provider integration");
        throw new InvalidOperationException(
            "Dispute update sending requires real email provider integration. " +
            "No simulated correspondence allowed in production.");
    }

    public Task<CorrespondenceResult> SendRewardsSummaryAsync(RewardsSummaryRequest request)
    {
        _logger.LogError("PRODUCTION: SendRewardsSummaryAsync requires real email provider integration");
        throw new InvalidOperationException(
            "Rewards summary sending requires real email provider integration. " +
            "No simulated correspondence allowed in production.");
    }

    public Task<IEnumerable<CorrespondenceHistory>> GetCorrespondenceHistoryAsync(string cardId)
    {
        _logger.LogError("PRODUCTION: GetCorrespondenceHistoryAsync requires real Fabric.Data gRPC integration");
        throw new InvalidOperationException(
            "Correspondence history retrieval requires real Fabric.Data gRPC integration. " +
            "No in-memory correspondence storage allowed in production.");
    }

    public Task<CorrespondenceTemplate> GetTemplateAsync(string templateId)
    {
        _logger.LogError("PRODUCTION: GetTemplateAsync requires real Fabric.Data gRPC integration");
        throw new InvalidOperationException(
            "Template retrieval requires real Fabric.Data gRPC integration. " +
            "No in-memory template storage allowed in production.");
    }

    public Task<IEnumerable<CorrespondenceTemplate>> ListTemplatesAsync()
    {
        _logger.LogError("PRODUCTION: ListTemplatesAsync requires real Fabric.Data gRPC integration");
        throw new InvalidOperationException(
            "Template listing requires real Fabric.Data gRPC integration. " +
            "No in-memory template storage allowed in production.");
    }

    public Task<CorrespondenceHealth> GetHealthAsync()
    {
        _logger.LogError("PRODUCTION: GetHealthAsync requires real correspondence provider health check");
        throw new InvalidOperationException(
            "Correspondence health check requires real provider health verification. " +
            "No hardcoded health status allowed in production.");
    }
}
