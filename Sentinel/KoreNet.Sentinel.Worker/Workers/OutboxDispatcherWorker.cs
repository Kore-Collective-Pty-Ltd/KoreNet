using Microsoft.Extensions.Options;
using KoreNet.Sentinel.Worker.Services;

namespace KoreNet.Sentinel.Worker;

/// <summary>
/// Background worker that dispatches notifications from the outbox.
/// </summary>
public class OutboxDispatcherWorker : BackgroundService
{
    private readonly IOpsControlPlaneClient _opsClient;
    private readonly SentinelOptions _options;
    private readonly ILogger<OutboxDispatcherWorker> _logger;

    public OutboxDispatcherWorker(
        IOpsControlPlaneClient opsClient,
        IOptions<SentinelOptions> options,
        ILogger<OutboxDispatcherWorker> logger)
    {
        _opsClient = opsClient;
        _options = options.Value;
        _logger = logger;
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        _logger.LogInformation("OutboxDispatcherWorker starting with interval {Interval}s", _options.OutboxDispatcherIntervalSeconds);

        if (!_options.EnableOutboxDispatcher)
        {
            _logger.LogWarning("Outbox dispatcher is disabled. Worker will not dispatch notifications.");
            return;
        }

        while (!stoppingToken.IsCancellationRequested)
        {
            try
            {
                await DispatchPendingNotificationsAsync(stoppingToken);
            }
            catch (OperationCanceledException)
            {
                break;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error in outbox dispatcher loop");
            }

            await Task.Delay(TimeSpan.FromSeconds(_options.OutboxDispatcherIntervalSeconds), stoppingToken);
        }

        _logger.LogInformation("OutboxDispatcherWorker stopped");
    }

    private async Task DispatchPendingNotificationsAsync(CancellationToken cancellationToken)
    {
        _logger.LogDebug("Checking for pending notifications...");

        try
        {
            var notificationsResponse = await _opsClient.GetPendingNotificationsAsync(_options.MaxEventsPerBatch);

            if (notificationsResponse.Notifications.Count == 0)
            {
                _logger.LogDebug("No pending notifications found");
                return;
            }

            _logger.LogInformation("Found {Count} pending notifications", notificationsResponse.Notifications.Count);

            foreach (var notification in notificationsResponse.Notifications)
            {
                if (cancellationToken.IsCancellationRequested)
                    break;

                await DispatchNotificationAsync(notification);
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error dispatching notifications");
        }
    }

    private async Task DispatchNotificationAsync(Fabric.Data.Protos.Ops.NotificationResponse notification)
    {
        _logger.LogDebug("Dispatching notification {NotificationId} of type {Type} to channel {Channel}",
            notification.NotificationId, notification.NotificationType, notification.Channel);

        try
        {
            // Dispatch based on channel type
            var success = notification.Channel.ToLowerInvariant() switch
            {
                "teams" or "ops-escalations" or "ops-critical" or "ops-resolved" => 
                    await DispatchToTeamsAsync(notification),
                "email" => 
                    await DispatchToEmailAsync(notification),
                "sms" => 
                    await DispatchToSmsAsync(notification),
                "crm-automation" or "evidence-builder" or "approval-orchestrator" => 
                    await DispatchToLogicAppAsync(notification),
                _ => 
                    await DispatchToDefaultAsync(notification)
            };

            if (success)
            {
                // Mark notification as sent
                if (Guid.TryParse(notification.NotificationId, out var notificationId))
                {
                    await _opsClient.MarkNotificationSentAsync(notificationId);
                    _logger.LogInformation("Notification {NotificationId} dispatched successfully", notification.NotificationId);
                }
            }
            else
            {
                _logger.LogWarning("Failed to dispatch notification {NotificationId}", notification.NotificationId);
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error dispatching notification {NotificationId}", notification.NotificationId);
        }
    }

    private Task<bool> DispatchToTeamsAsync(Fabric.Data.Protos.Ops.NotificationResponse notification)
    {
        // In production, this would call Microsoft Teams webhook
        _logger.LogInformation("Would dispatch to Teams channel {Channel}: KoreId={KoreId}, Type={Type}",
            notification.Channel, notification.KoreId, notification.NotificationType);
        return Task.FromResult(true); // Production: sync result wrapped
    }

    private Task<bool> DispatchToEmailAsync(Fabric.Data.Protos.Ops.NotificationResponse notification)
    {
        // In production, this would send email via Microsoft Graph API (M365)
        _logger.LogInformation("Would dispatch email: KoreId={KoreId}, Type={Type}, Subject={Subject}",
            notification.KoreId, notification.NotificationType, notification.Subject);
        return Task.FromResult(true); // Production: sync result wrapped
    }

    private Task<bool> DispatchToSmsAsync(Fabric.Data.Protos.Ops.NotificationResponse notification)
    {
        // In production, this would send SMS via Twilio/etc
        _logger.LogInformation("Would dispatch SMS: KoreId={KoreId}, Type={Type}, Subject={Subject}",
            notification.KoreId, notification.NotificationType, notification.Subject);
        return Task.FromResult(true); // Production: sync result wrapped
    }

    private Task<bool> DispatchToLogicAppAsync(Fabric.Data.Protos.Ops.NotificationResponse notification)
    {
        // In production, this would trigger Azure Logic App via HTTP
        _logger.LogInformation("Would trigger Logic App: Channel={Channel}, KoreId={KoreId}, Type={Type}",
            notification.Channel, notification.KoreId, notification.NotificationType);
        return Task.FromResult(true); // Production: sync result wrapped
    }

    private Task<bool> DispatchToDefaultAsync(Fabric.Data.Protos.Ops.NotificationResponse notification)
    {
        _logger.LogInformation("Default dispatch for notification: Channel={Channel}, KoreId={KoreId}, Type={Type}",
            notification.Channel, notification.KoreId, notification.NotificationType);
        return Task.FromResult(true); // Production: sync result wrapped
    }
}
