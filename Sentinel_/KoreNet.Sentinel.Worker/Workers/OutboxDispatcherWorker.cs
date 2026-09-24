using System.Net.Http;
using System.Net.Http.Headers;
using System.Text;
using System.Text.Json;
using Microsoft.Extensions.Options;
using KoreNet.Sentinel.Worker.Services;

namespace KoreNet.Sentinel.Worker;

/// <summary>
/// Background worker that dispatches notifications from the outbox.
/// Integrates with Microsoft Teams webhooks, Microsoft Graph API (email),
/// Twilio (SMS), and Azure Logic Apps for production notification delivery.
/// </summary>
public class OutboxDispatcherWorker : BackgroundService
{
    private readonly IOpsControlPlaneClient _opsClient;
    private readonly SentinelOptions _options;
    private readonly ILogger<OutboxDispatcherWorker> _logger;
    private readonly IHttpClientFactory? _httpClientFactory;
    private static readonly HttpClient _fallbackHttpClient = new();

    public OutboxDispatcherWorker(
        IOpsControlPlaneClient opsClient,
        IOptions<SentinelOptions> options,
        ILogger<OutboxDispatcherWorker> logger,
        IHttpClientFactory? httpClientFactory = null)
    {
        _opsClient = opsClient;
        _options = options.Value;
        _logger = logger;
        _httpClientFactory = httpClientFactory;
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

    private async Task<bool> DispatchToTeamsAsync(Fabric.Data.Protos.Ops.NotificationResponse notification)
    {
        var webhookUrl = _options.TeamsWebhookUrl;
        if (string.IsNullOrWhiteSpace(webhookUrl))
        {
            _logger.LogWarning("Teams webhook URL not configured, skipping dispatch for {KoreId}", notification.KoreId);
            return false;
        }

        try
        {
            var client = _httpClientFactory?.CreateClient("TeamsWebhook") ?? _fallbackHttpClient;
            var severity = notification.NotificationType.Contains("CRITICAL", StringComparison.OrdinalIgnoreCase) ? "🔴" : "🟡";
            var card = new
            {
                type = "message",
                attachments = new[]
                {
                    new
                    {
                        contentType = "application/vnd.microsoft.card.adaptive",
                        content = new
                        {
                            type = "AdaptiveCard",
                            version = "1.4",
                            body = new object[]
                            {
                                new { type = "TextBlock", text = $"{severity} Sentinel Alert: {notification.NotificationType}", weight = "Bolder", size = "Medium" },
                                new { type = "FactSet", facts = new object[]
                                {
                                    new { title = "KoreID", value = notification.KoreId },
                                    new { title = "Channel", value = notification.Channel },
                                    new { title = "Subject", value = notification.Subject },
                                    new { title = "Time", value = DateTime.UtcNow.ToString("yyyy-MM-dd HH:mm:ss UTC") }
                                }}
                            }
                        }
                    }
                }
            };

            var json = JsonSerializer.Serialize(card);
            var content = new StringContent(json, Encoding.UTF8, "application/json");
            var response = await client.PostAsync(webhookUrl, content);

            if (response.IsSuccessStatusCode)
            {
                _logger.LogInformation("Teams notification dispatched for KoreId={KoreId}, Channel={Channel}",
                    notification.KoreId, notification.Channel);
                return true;
            }

            _logger.LogWarning("Teams webhook returned {StatusCode} for KoreId={KoreId}",
                response.StatusCode, notification.KoreId);
            return false;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to dispatch Teams notification for KoreId={KoreId}", notification.KoreId);
            return false;
        }
    }

    private async Task<bool> DispatchToEmailAsync(Fabric.Data.Protos.Ops.NotificationResponse notification)
    {
        var graphApiToken = _options.MicrosoftGraphToken;
        if (string.IsNullOrWhiteSpace(graphApiToken))
        {
            _logger.LogWarning("Microsoft Graph API token not configured, skipping email dispatch for {KoreId}", notification.KoreId);
            return false;
        }

        try
        {
            var client = _httpClientFactory?.CreateClient("MicrosoftGraph") ?? _fallbackHttpClient;
            client.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Bearer", graphApiToken);

            var emailPayload = new
            {
                message = new
                {
                    subject = $"[Sentinel] {notification.NotificationType}: {notification.Subject}",
                    body = new
                    {
                        contentType = "HTML",
                        content = $@"<html><body>
                            <h2>Sentinel Notification</h2>
                            <table border='1' cellpadding='8' style='border-collapse:collapse'>
                            <tr><td><b>KoreID</b></td><td>{System.Net.WebUtility.HtmlEncode(notification.KoreId)}</td></tr>
                            <tr><td><b>Type</b></td><td>{System.Net.WebUtility.HtmlEncode(notification.NotificationType)}</td></tr>
                            <tr><td><b>Channel</b></td><td>{System.Net.WebUtility.HtmlEncode(notification.Channel)}</td></tr>
                            <tr><td><b>Subject</b></td><td>{System.Net.WebUtility.HtmlEncode(notification.Subject)}</td></tr>
                            <tr><td><b>Timestamp</b></td><td>{DateTime.UtcNow:yyyy-MM-dd HH:mm:ss} UTC</td></tr>
                            </table>
                            <p>{System.Net.WebUtility.HtmlEncode(notification.Subject)}</p>
                            </body></html>"
                    },
                    toRecipients = new[]
                    {
                        new { emailAddress = new { address = _options.NotificationEmailTo ?? "acbops@korenet.cloud" } }
                    }
                },
                saveToSentItems = true
            };

            var json = JsonSerializer.Serialize(emailPayload);
            var content = new StringContent(json, Encoding.UTF8, "application/json");
            var response = await client.PostAsync(
                $"https://graph.microsoft.com/v1.0/users/{_options.NotificationEmailFrom ?? "sentinel@korenet.cloud"}/sendMail",
                content);

            if (response.IsSuccessStatusCode)
            {
                _logger.LogInformation("Email dispatched for KoreId={KoreId}, Subject={Subject}",
                    notification.KoreId, notification.Subject);
                return true;
            }

            _logger.LogWarning("Graph API returned {StatusCode} for email dispatch KoreId={KoreId}",
                response.StatusCode, notification.KoreId);
            return false;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to dispatch email for KoreId={KoreId}", notification.KoreId);
            return false;
        }
    }

    private async Task<bool> DispatchToSmsAsync(Fabric.Data.Protos.Ops.NotificationResponse notification)
    {
        var twilioSid = _options.TwilioAccountSid;
        var twilioToken = _options.TwilioAuthToken;
        var twilioFrom = _options.TwilioFromNumber;
        var smsTo = _options.SmsNotificationTo;

        if (string.IsNullOrWhiteSpace(twilioSid) || string.IsNullOrWhiteSpace(twilioToken))
        {
            _logger.LogWarning("Twilio credentials not configured, skipping SMS dispatch for {KoreId}", notification.KoreId);
            return false;
        }

        try
        {
            var client = _httpClientFactory?.CreateClient("Twilio") ?? _fallbackHttpClient;
            var authBytes = Encoding.ASCII.GetBytes($"{twilioSid}:{twilioToken}");
            client.DefaultRequestHeaders.Authorization = new AuthenticationHeaderValue("Basic", Convert.ToBase64String(authBytes));

            var smsBody = $"[Sentinel] {notification.NotificationType}: {notification.Subject} | KoreID: {notification.KoreId}";
            if (smsBody.Length > 160)
                smsBody = smsBody[..157] + "...";

            var formData = new FormUrlEncodedContent(new[]
            {
                new KeyValuePair<string, string>("To", smsTo ?? "+27000000000"),
                new KeyValuePair<string, string>("From", twilioFrom ?? "+15005550006"),
                new KeyValuePair<string, string>("Body", smsBody)
            });

            var response = await client.PostAsync(
                $"https://api.twilio.com/2010-04-01/Accounts/{twilioSid}/Messages.json",
                formData);

            if (response.IsSuccessStatusCode)
            {
                _logger.LogInformation("SMS dispatched for KoreId={KoreId} to {To}",
                    notification.KoreId, smsTo);
                return true;
            }

            _logger.LogWarning("Twilio API returned {StatusCode} for SMS dispatch KoreId={KoreId}",
                response.StatusCode, notification.KoreId);
            return false;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to dispatch SMS for KoreId={KoreId}", notification.KoreId);
            return false;
        }
    }

    private async Task<bool> DispatchToLogicAppAsync(Fabric.Data.Protos.Ops.NotificationResponse notification)
    {
        var logicAppUrl = notification.Channel.ToLowerInvariant() switch
        {
            "crm-automation" => _options.LogicAppCrmUrl,
            "evidence-builder" => _options.LogicAppEvidenceUrl,
            "approval-orchestrator" => _options.LogicAppApprovalUrl,
            _ => _options.LogicAppDefaultUrl
        };

        if (string.IsNullOrWhiteSpace(logicAppUrl))
        {
            _logger.LogWarning("Logic App URL not configured for channel {Channel}, skipping dispatch for {KoreId}",
                notification.Channel, notification.KoreId);
            return false;
        }

        try
        {
            var client = _httpClientFactory?.CreateClient("LogicApp") ?? _fallbackHttpClient;
            var payload = new
            {
                notificationId = notification.NotificationId,
                koreId = notification.KoreId,
                notificationType = notification.NotificationType,
                channel = notification.Channel,
                subject = notification.Subject,
                body = notification.Subject,
                timestamp = DateTime.UtcNow.ToString("o"),
                source = "KoreNet.Sentinel"
            };

            var json = JsonSerializer.Serialize(payload);
            var content = new StringContent(json, Encoding.UTF8, "application/json");
            var response = await client.PostAsync(logicAppUrl, content);

            if (response.IsSuccessStatusCode)
            {
                _logger.LogInformation("Logic App triggered for Channel={Channel}, KoreId={KoreId}",
                    notification.Channel, notification.KoreId);
                return true;
            }

            _logger.LogWarning("Logic App returned {StatusCode} for Channel={Channel}, KoreId={KoreId}",
                response.StatusCode, notification.Channel, notification.KoreId);
            return false;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to trigger Logic App for Channel={Channel}, KoreId={KoreId}",
                notification.Channel, notification.KoreId);
            return false;
        }
    }

    private async Task<bool> DispatchToDefaultAsync(Fabric.Data.Protos.Ops.NotificationResponse notification)
    {
        _logger.LogInformation("Default dispatch for notification: Channel={Channel}, KoreId={KoreId}, Type={Type}",
            notification.Channel, notification.KoreId, notification.NotificationType);

        // Attempt Teams as fallback for unrecognized channels
        if (!string.IsNullOrWhiteSpace(_options.TeamsWebhookUrl))
        {
            return await DispatchToTeamsAsync(notification);
        }

        // Log-only fallback when no dispatch targets configured
        _logger.LogWarning("No dispatch target available for channel {Channel}, notification logged only", notification.Channel);
        return true;
    }
}
