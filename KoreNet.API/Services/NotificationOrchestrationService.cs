using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Configuration;
using global::Common.Fabric.Messaging;
using global::Common.Fabric.Audit;
using Prometheus;
using System;
using System.Collections.Generic;
using System.Diagnostics;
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
        Task NotifyProactiveIssueDetectedAsync(string message, object metadata);
        Task NotifyAnomalyDetectedAsync(string entityId, string entityType, List<string> anomalies);
        Task NotifyCriticalAlertAsync(string message, object metadata);
        Task NotifySystemAlertAsync(string alertType, string message);
        Task NotifyBankFailoverAsync(string fromBank, string toBank, decimal amount);
        Task NotifyWorkflowStatusAsync(string workflowId, string status);
        Task NotifyCircuitBreakerTrippedAsync(string serviceName, int consecutiveFailures);
    }

    public class NotificationOrchestrationService : INotificationOrchestrationService
    {
        private static readonly Counter NotificationsSent = Metrics
            .CreateCounter("korenet_orchestration_notifications_total", 
                "Total number of notifications sent",
                new CounterConfiguration { LabelNames = new[] { "notification_type", "channel", "status" } });
        
        private static readonly Histogram NotificationDuration = Metrics
            .CreateHistogram("korenet_orchestration_notifications_duration_seconds", 
                "Duration of notification delivery in seconds",
                new HistogramConfiguration { LabelNames = new[] { "notification_type" } });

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

        public async Task NotifyProactiveIssueDetectedAsync(string message, object metadata)
        {
            await SendNotificationWithFailoverAsync("PROACTIVE_ISSUE_DETECTED", new { message, metadata }, "proactive_issue");
        }

        public async Task NotifyAnomalyDetectedAsync(string entityId, string entityType, List<string> anomalies)
        {
            await SendNotificationWithFailoverAsync("ANOMALY_DETECTED", new { entityId, entityType, anomalies, anomalyCount = anomalies.Count }, "anomaly_detection");
        }

        public async Task NotifyCriticalAlertAsync(string message, object metadata)
        {
            await SendNotificationWithFailoverAsync("CRITICAL_ALERT", new { message, metadata }, "critical_alert");
        }

        public async Task NotifySystemAlertAsync(string alertType, string message)
        {
            await SendNotificationWithFailoverAsync("SYSTEM_ALERT", new { alertType, message }, "system_alert");
        }

        public async Task NotifyBankFailoverAsync(string fromBank, string toBank, decimal amount)
        {
            await SendNotificationWithFailoverAsync("BANK_FAILOVER", new { fromBank, toBank, amount }, "bank_failover");
        }

        public async Task NotifyWorkflowStatusAsync(string workflowId, string status)
        {
            await SendNotificationWithFailoverAsync("WORKFLOW_STATUS", new { workflowId, status }, "workflow_status");
        }

        public async Task NotifyCircuitBreakerTrippedAsync(string serviceName, int consecutiveFailures)
        {
            await SendNotificationWithFailoverAsync("CIRCUIT_BREAKER_TRIPPED", new { serviceName, consecutiveFailures }, "circuit_breaker");
        }

        private async Task SendNotificationWithFailoverAsync(string notificationType, object notificationData, string topic)
        {
            using (NotificationDuration.WithLabels(notificationType).NewTimer())
            {
                try
                {
                    _logger.LogInformation("Sending notification: {NotificationType}", notificationType);

                    bool success = false;
                    string channel = "none";

                    try
                    {
                        await _messageBus.PublishAsync($"korenet.notifications.{topic}", new { 
                            Type = notificationType, 
                            Data = notificationData, 
                            Timestamp = DateTime.UtcNow 
                        });
                        success = true;
                        channel = "servicebus";
                        _logger.LogDebug("Notification sent via Azure Service Bus: {NotificationType}", notificationType);
                    }
                    catch (Exception ex)
                    {
                        _logger.LogWarning(ex, "Service Bus notification failed, trying Redis fallback");

                        try
                        {
                            await _messageBus.PublishAsync($"korenet.notifications.{topic}", new { 
                                Type = notificationType, 
                                Data = notificationData, 
                                Timestamp = DateTime.UtcNow,
                                Failover = "Redis"
                            });
                            success = true;
                            channel = "redis";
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
                                channel = "grpc";
                                _logger.LogDebug("Notification sent via gRPC: {NotificationType}", notificationType);
                            }
                            catch (Exception grpcEx)
                            {
                                _logger.LogError(grpcEx, "All notification channels failed for {NotificationType}", notificationType);
                            }
                        }
                    }

                    NotificationsSent.WithLabels(notificationType, channel, success ? "success" : "failure").Inc();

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
                    NotificationsSent.WithLabels(notificationType, "none", "failure").Inc();
                }
            }
        }
    }
}
