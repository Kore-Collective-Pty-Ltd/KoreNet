using System;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Messaging;
using Common.Fabric.Services;
using KoreNet.API.Hubs;
using Microsoft.AspNetCore.SignalR;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    /// <summary>
    /// Bridges the Azure messaging control plane to SignalR. Subscribes (via the
    /// Service Bus transport of <see cref="IMessageBus"/>) to the high-value
    /// approval/payment topics and pushes each event to the relevant SignalR groups.
    /// Also starts the vault.operations ConfigMap subscription at boot.
    /// </summary>
    public class NotificationBroadcaster : IHostedService
    {
        private static readonly string[] PaymentTopics =
        {
            "payment.approved",
            "payment.rejected",
            "payment.status.updated",
            "payment.stripe.succeeded",
            "payment.stripe.failed",
            "payment.stripe.canceled",
            "payment.stripe.charge.succeeded",
            "payment.stripe.invoice.succeeded"
        };

        private const string ApprovalTopic = "approval.notification";

        private readonly IServiceScopeFactory _scopeFactory;
        private readonly IHubContext<NotificationsHub> _hub;
        private readonly ILogger<NotificationBroadcaster> _logger;

        // The scope is held for the lifetime of the service so the scoped IMessageBus
        // (and its underlying Service Bus processors) stay alive.
        private IServiceScope? _scope;

        public NotificationBroadcaster(
            IServiceScopeFactory scopeFactory,
            IHubContext<NotificationsHub> hub,
            ILogger<NotificationBroadcaster> logger)
        {
            _scopeFactory = scopeFactory;
            _hub = hub;
            _logger = logger;
        }

        public async Task StartAsync(CancellationToken cancellationToken)
        {
            _scope = _scopeFactory.CreateScope();
            var messageBus = _scope.ServiceProvider.GetRequiredService<IMessageBus>();

            await SafeSubscribe(messageBus, ApprovalTopic,
                payload => Broadcast(ApprovalTopic, NotificationsHub.ApprovalsGroup, payload));

            foreach (var topic in PaymentTopics)
            {
                var captured = topic;
                await SafeSubscribe(messageBus, captured,
                    payload => Broadcast(captured, NotificationsHub.PaymentsGroup, payload));
            }

            // Start the vault.operations -> ConfigMap subscription (previously never invoked).
            try
            {
                var configMapUpdater = _scope.ServiceProvider.GetRequiredService<IConfigMapUpdateService>();
                await configMapUpdater.InitializeVaultStatusSubscriptionAsync();
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to initialize vault.operations subscription");
            }
        }

        private async Task SafeSubscribe(IMessageBus bus, string topic, Func<JsonElement, Task> handler)
        {
            try
            {
                await bus.SubscribeAsync<JsonElement>(topic, handler);
                _logger.LogInformation("SignalR bridge subscribed to {Topic}", topic);
            }
            catch (Exception ex)
            {
                // Topic/subscription may not be provisioned yet; don't block startup.
                _logger.LogWarning(ex, "SignalR bridge could not subscribe to {Topic}", topic);
            }
        }

        private async Task Broadcast(string topic, string categoryGroup, JsonElement payload)
        {
            var envelope = new
            {
                topic,
                payload,
                receivedAt = DateTime.UtcNow
            };

            try
            {
                await _hub.Clients.Group(categoryGroup).SendAsync("ReceiveNotification", envelope);

                if (TryGetString(payload, out var paymentId, "PaymentId", "paymentId", "PaymentIntentId", "RequestId"))
                {
                    await _hub.Clients.Group(NotificationsHub.PaymentGroup(paymentId))
                        .SendAsync("ReceiveNotification", envelope);
                }

                if (TryGetString(payload, out var vaultId, "VaultId", "vaultId"))
                {
                    await _hub.Clients.Group(NotificationsHub.VaultGroup(vaultId))
                        .SendAsync("ReceiveNotification", envelope);
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to broadcast {Topic} to SignalR", topic);
            }
        }

        private static bool TryGetString(JsonElement element, out string value, params string[] propertyNames)
        {
            value = string.Empty;
            if (element.ValueKind != JsonValueKind.Object)
                return false;

            foreach (var name in propertyNames)
            {
                if (element.TryGetProperty(name, out var prop) && prop.ValueKind == JsonValueKind.String)
                {
                    var s = prop.GetString();
                    if (!string.IsNullOrEmpty(s))
                    {
                        value = s;
                        return true;
                    }
                }
            }
            return false;
        }

        public Task StopAsync(CancellationToken cancellationToken)
        {
            _scope?.Dispose();
            _scope = null;
            return Task.CompletedTask;
        }
    }
}
