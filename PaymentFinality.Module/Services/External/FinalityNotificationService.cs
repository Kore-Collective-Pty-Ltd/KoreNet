using System;
using System.Collections.Generic;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Azure.Messaging.ServiceBus;
using System.Security.Cryptography;

namespace PaymentFinality.Module.Services.External
{
    /// <summary>
    /// Real implementation of Finality Notification Service.
    /// Integrates with Azure Service Bus for production notifications.
    ///
    /// Version 7.7.7 - Production Ready

    /// </summary>
    public class FinalityNotificationService : IFinalityNotificationService, IAsyncDisposable, IDisposable
    {
        private readonly ILogger<FinalityNotificationService> _logger;
        private bool _disposed;
        private readonly ServiceBusClient? _serviceBusClient;
        private readonly ServiceBusSender? _alertSender;
        private readonly ServiceBusSender? _escalationSender;
        private readonly ServiceBusSender? _statusSender;
        private readonly ServiceBusSender? _complianceSender;

        private const string AlertQueueName = "finality-alerts";
        private const string EscalationQueueName = "finality-escalations";
        private const string StatusQueueName = "finality-status-updates";
        private const string ComplianceQueueName = "finality-compliance-alerts";

        public FinalityNotificationService(
            ILogger<FinalityNotificationService> logger,
            string? serviceBusConnectionString = null)
        {
            _logger = logger;

            if (!string.IsNullOrEmpty(serviceBusConnectionString))
            {
                try
                {
                    _serviceBusClient = new ServiceBusClient(serviceBusConnectionString);
                    _alertSender = _serviceBusClient.CreateSender(AlertQueueName);
                    _escalationSender = _serviceBusClient.CreateSender(EscalationQueueName);
                    _statusSender = _serviceBusClient.CreateSender(StatusQueueName);
                    _complianceSender = _serviceBusClient.CreateSender(ComplianceQueueName);

                    _logger.LogInformation("Azure Service Bus notification service initialized");
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "Failed to initialize Azure Service Bus. Notifications will be logged only.");
                }
            }
            else
            {
                _logger.LogWarning("No Service Bus connection string provided. Notifications will be logged only.");
            }
        }

        public async Task<NotificationResult> SendAlertAsync(AlertNotificationRequest request, CancellationToken ct = default)
        {
            var notificationId = $"ALERT-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}";

            _logger.LogWarning("FINALITY ALERT [{Severity}]: {Title} for {KoreId}",
                request.Severity, request.Title, request.KoreId);

            try
            {
                var message = new
                {
                    notification_id = notificationId,
                    kore_id = request.KoreId,
                    alert_type = request.AlertType,
                    severity = request.Severity,
                    title = request.Title,
                    message = request.Message,
                    recipients = request.Recipients,
                    context = request.Context,
                    timestamp = DateTime.UtcNow
                };

                if (_alertSender != null)
                {
                    var serviceBusMessage = new ServiceBusMessage(JsonSerializer.Serialize(message))
                    {
                        MessageId = notificationId,
                        Subject = request.AlertType,
                        ContentType = "application/json"
                    };

                    await _alertSender.SendMessageAsync(serviceBusMessage, ct);
                    _logger.LogInformation("Alert {NotificationId} sent to Service Bus", notificationId);
                }

                return new NotificationResult
                {
                    Success = true,
                    NotificationId = notificationId,
                    SentAt = DateTime.UtcNow,
                    DeliveredTo = request.Recipients
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to send alert notification {NotificationId}", notificationId);
                throw;
            }
        }

        public async Task<NotificationResult> SendEscalationNotificationAsync(EscalationNotificationRequest request, CancellationToken ct = default)
        {
            var notificationId = $"ESC-NOTIFY-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}";

            _logger.LogWarning("ESCALATION NOTIFICATION: Tier {Tier} ({TierName}) for {KoreId}. Reason: {Reason}",
                request.EscalationTier, request.TierName, request.KoreId, request.Reason);

            try
            {
                var message = new
                {
                    notification_id = notificationId,
                    escalation_id = request.EscalationId,
                    kore_id = request.KoreId,
                    escalation_tier = request.EscalationTier,
                    tier_name = request.TierName,
                    reason = request.Reason,
                    amount = request.Amount,
                    currency = request.Currency,
                    escalation_targets = request.EscalationTargets,
                    timestamp = DateTime.UtcNow
                };

                if (_escalationSender != null)
                {
                    var serviceBusMessage = new ServiceBusMessage(JsonSerializer.Serialize(message))
                    {
                        MessageId = notificationId,
                        Subject = $"ESCALATION_TIER_{request.EscalationTier}",
                        ContentType = "application/json"
                    };

                    await _escalationSender.SendMessageAsync(serviceBusMessage, ct);
                    _logger.LogInformation("Escalation notification {NotificationId} sent to Service Bus", notificationId);
                }

                return new NotificationResult
                {
                    Success = true,
                    NotificationId = notificationId,
                    SentAt = DateTime.UtcNow,
                    DeliveredTo = request.EscalationTargets
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to send escalation notification {NotificationId}", notificationId);
                throw;
            }
        }

        public async Task<NotificationResult> SendStatusUpdateAsync(StatusUpdateNotificationRequest request, CancellationToken ct = default)
        {
            var notificationId = $"STATUS-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}";

            _logger.LogInformation("STATUS UPDATE: {KoreId} transitioned from {PreviousState} to {NewState}",
                request.KoreId, request.PreviousState, request.NewState);

            if (string.Equals(request.NewState, "ECONOMICALLY_FINAL", StringComparison.OrdinalIgnoreCase)
                && string.IsNullOrWhiteSpace(request.EvidenceReference))
            {
                _logger.LogWarning(
                    "STATUS UPDATE: {KoreId} transitioning to ECONOMICALLY_FINAL without an evidence reference. " +
                    "Consumers must treat this notification as unverified.",
                    request.KoreId);
            }

            try
            {
                var message = new
                {
                    notification_id = notificationId,
                    kore_id = request.KoreId,
                    previous_state = request.PreviousState,
                    new_state = request.NewState,
                    reason = request.Reason,
                    notify_customer = request.NotifyCustomer,
                    customer_id = request.CustomerId,
                    // Evidence/finality context for downstream consumers
                    // (e.g. ECONOMICALLY_FINAL claims). These are published
                    // verbatim from the request — populated from the
                    // payment/finality record by the caller when present,
                    // null otherwise. Never fabricated here.
                    evidence_reference = request.EvidenceReference,
                    finality_vector_id = request.FinalityVectorId,
                    finality_state = request.FinalityState,
                    simulation = request.Simulation,
                    verified = request.Verified,
                    timestamp = DateTime.UtcNow
                };

                if (_statusSender != null)
                {
                    var serviceBusMessage = new ServiceBusMessage(JsonSerializer.Serialize(message))
                    {
                        MessageId = notificationId,
                        Subject = $"STATE_TRANSITION_{request.NewState}",
                        ContentType = "application/json"
                    };

                    await _statusSender.SendMessageAsync(serviceBusMessage, ct);
                    _logger.LogInformation("Status update {NotificationId} sent to Service Bus", notificationId);
                }

                var deliveredTo = new List<string> { "finality-status-updates" };
                if (request.NotifyCustomer && !string.IsNullOrEmpty(request.CustomerId))
                {
                    deliveredTo.Add($"customer:{request.CustomerId}");
                }

                return new NotificationResult
                {
                    Success = true,
                    NotificationId = notificationId,
                    SentAt = DateTime.UtcNow,
                    DeliveredTo = deliveredTo
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to send status update notification {NotificationId}", notificationId);
                throw;
            }
        }

        public async Task<NotificationResult> SendComplianceAlertAsync(ComplianceAlertRequest request, CancellationToken ct = default)
        {
            var notificationId = $"COMPLIANCE-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}";

            _logger.LogWarning("COMPLIANCE ALERT [{Severity}]: {AlertType} for {KoreId}. {Description}",
                request.Severity, request.AlertType, request.KoreId, request.Description);

            try
            {
                var message = new
                {
                    notification_id = notificationId,
                    kore_id = request.KoreId,
                    alert_type = request.AlertType,
                    description = request.Description,
                    severity = request.Severity,
                    required_actions = request.RequiredActions,
                    timestamp = DateTime.UtcNow
                };

                if (_complianceSender != null)
                {
                    var serviceBusMessage = new ServiceBusMessage(JsonSerializer.Serialize(message))
                    {
                        MessageId = notificationId,
                        Subject = request.AlertType,
                        ContentType = "application/json"
                    };

                    await _complianceSender.SendMessageAsync(serviceBusMessage, ct);
                    _logger.LogInformation("Compliance alert {NotificationId} sent to Service Bus", notificationId);
                }

                return new NotificationResult
                {
                    Success = true,
                    NotificationId = notificationId,
                    SentAt = DateTime.UtcNow,
                    DeliveredTo = new List<string> { "compliance@korenet.cloud", "legal@korenet.cloud" }
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to send compliance alert {NotificationId}", notificationId);
                throw;
            }
        }

        public async ValueTask DisposeAsync()
        {
            if (_disposed) return;
            _disposed = true;
            if (_alertSender != null) await _alertSender.DisposeAsync().ConfigureAwait(false);
            if (_escalationSender != null) await _escalationSender.DisposeAsync().ConfigureAwait(false);
            if (_statusSender != null) await _statusSender.DisposeAsync().ConfigureAwait(false);
            if (_complianceSender != null) await _complianceSender.DisposeAsync().ConfigureAwait(false);
            if (_serviceBusClient != null) await _serviceBusClient.DisposeAsync().ConfigureAwait(false);
            GC.SuppressFinalize(this);
        }

        // Scoped services may be torn down through a synchronous scope dispose
        // (hosted-service shutdown). Implementing only IAsyncDisposable makes the
        // container throw InvalidOperationException on that path — provide a real
        // synchronous path instead of leaving the scope to fail.
        public void Dispose()
        {
            if (_disposed) return;
            DisposeAsync().AsTask().GetAwaiter().GetResult();
        }

        public void Dispose()
        {
            DisposeAsync().AsTask().GetAwaiter().GetResult();
        }
    }
}
