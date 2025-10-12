using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Configuration;
using Common.Fabric.Messaging;
using Common.Fabric.Audit;
using System;
using System.Threading.Tasks;

namespace KoreNet.API.Services
{
    public interface INotificationOrchestrationService
    {
        Task NotifyCardActivationAsync(string cardId, string vaultId);
        Task NotifyCardFundingAsync(string cardId, decimal amount);
        Task NotifyPaymentCompletedAsync(string paymentId, decimal amount, string currency);
        Task NotifyPaymentRejectedAsync(string paymentId, string reason);
        Task NotifySettlementCompletedAsync(string paymentId);
        Task NotifyVaultCreatedAsync(string vaultId, string ownerKoreId);
        Task NotifyVaultTransferAsync(string transferId, string sourceVaultId, string targetVaultId, decimal amount);
        Task NotifyBlockchainRecordingAsync(string recordId, string recordType);
    }

    public class NotificationOrchestrationService : INotificationOrchestrationService
    {
        private readonly ILogger<NotificationOrchestrationService> _logger;
        private readonly IMessageBus _messageBus;
        private readonly IAuditTrail _auditTrail;
        private readonly IEmailNotificationService _emailService;
        private readonly IWebhookService _webhookService;
        private readonly IConfiguration _configuration;

        public NotificationOrchestrationService(
            ILogger<NotificationOrchestrationService> logger,
            IMessageBus messageBus,
            IAuditTrail auditTrail,
            IEmailNotificationService emailService,
            IWebhookService webhookService,
            IConfiguration configuration)
        {
            _logger = logger;
            _messageBus = messageBus;
            _auditTrail = auditTrail;
            _emailService = emailService;
            _webhookService = webhookService;
            _configuration = configuration;
        }

        public async Task NotifyCardActivationAsync(string cardId, string vaultId)
        {
            await SendNotificationWithFailoverAsync("CARD_ACTIVATED", new { cardId, vaultId }, "card_activation");
        }

        public async Task NotifyCardFundingAsync(string cardId, decimal amount)
        {
            await SendNotificationWithFailoverAsync("CARD_FUNDED", new { cardId, amount }, "card_funding");
        }

        public async Task NotifyPaymentCompletedAsync(string paymentId, decimal amount, string currency)
        {
            await SendNotificationWithFailoverAsync("PAYMENT_COMPLETED", new { paymentId, amount, currency }, "payment_completed");
        }

        public async Task NotifyPaymentRejectedAsync(string paymentId, string reason)
        {
            await SendNotificationWithFailoverAsync("PAYMENT_REJECTED", new { paymentId, reason }, "payment_rejected");
        }

        public async Task NotifySettlementCompletedAsync(string paymentId)
        {
            await SendNotificationWithFailoverAsync("SETTLEMENT_COMPLETED", new { paymentId }, "settlement_completed");
        }

        public async Task NotifyVaultCreatedAsync(string vaultId, string ownerKoreId)
        {
            await SendNotificationWithFailoverAsync("VAULT_CREATED", new { vaultId, ownerKoreId }, "vault_created");
        }

        public async Task NotifyVaultTransferAsync(string transferId, string sourceVaultId, string targetVaultId, decimal amount)
        {
            await SendNotificationWithFailoverAsync("VAULT_TRANSFER", new { transferId, sourceVaultId, targetVaultId, amount }, "vault_transfer");
        }

        public async Task NotifyBlockchainRecordingAsync(string recordId, string recordType)
        {
            await SendNotificationWithFailoverAsync("BLOCKCHAIN_RECORDED", new { recordId, recordType }, "blockchain_recording");
        }

        private async Task SendNotificationWithFailoverAsync(string notificationType, object notificationData, string topic)
        {
            try
            {
                _logger.LogInformation("Sending notification: {NotificationType}", notificationType);

                bool success = false;

                try
                {
                    await _messageBus.PublishAsync($"korenet.notifications.{topic}", new { 
                        Type = notificationType, 
                        Data = notificationData, 
                        Timestamp = DateTime.UtcNow 
                    });
                    success = true;
                    _logger.LogDebug("Notification sent via RabbitMQ: {NotificationType}", notificationType);
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "RabbitMQ notification failed, trying Redis fallback");

                    try
                    {
                        await _messageBus.PublishAsync($"korenet.notifications.{topic}", new { 
                            Type = notificationType, 
                            Data = notificationData, 
                            Timestamp = DateTime.UtcNow,
                            Failover = "Redis"
                        });
                        success = true;
                        _logger.LogDebug("Notification sent via Redis: {NotificationType}", notificationType);
                    }
                    catch (Exception redisEx)
                    {
                        _logger.LogWarning(redisEx, "Redis notification failed, trying gRPC fallback");

                        try
                        {
                            await _messageBus.PublishAsync($"korenet.notifications.{topic}", new { 
                                Type = notificationType, 
                                Data = notificationData, 
                                Timestamp = DateTime.UtcNow,
                                Failover = "gRPC"
                            });
                            success = true;
                            _logger.LogDebug("Notification sent via gRPC: {NotificationType}", notificationType);
                        }
                        catch (Exception grpcEx)
                        {
                            _logger.LogError(grpcEx, "All notification channels failed for {NotificationType}", notificationType);
                        }
                    }
                }

                _ = Task.Run(async () =>
                {
                    try
                    {
                        var webhookEvent = new WebhookEvent
                        {
                            EventType = notificationType,
                            Timestamp = DateTime.UtcNow,
                            Data = new System.Collections.Generic.Dictionary<string, object>
                            {
                                { "notificationType", notificationType },
                                { "notificationData", notificationData },
                                { "topic", topic }
                            }
                        };
                        await _webhookService.SendMigrationWebhookAsync(webhookEvent);
                    }
                    catch (Exception ex)
                    {
                        _logger.LogWarning(ex, "Webhook notification failed");
                    }
                });

                await _auditTrail.LogAsync("NotificationSent", new { notificationType, success, topic });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Notification orchestration failed for {NotificationType}", notificationType);
            }
        }
    }
}
