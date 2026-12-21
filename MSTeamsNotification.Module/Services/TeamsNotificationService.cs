using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;
using System.Collections.Concurrent;
using System.Text;
using System.Text.Json;

namespace MSTeamsNotification.Module.Services;

public class TeamsNotificationService : ITeamsNotificationService
{
    private readonly ILogger<TeamsNotificationService> _logger;
    private readonly IHttpClientFactory _httpClientFactory;
    // Scope factory, not a direct ITeamsThreadReplyService reference, so we
    // don't capture a transient (HttpClient-backed) service inside this
    // singleton. Each SendAlertAsync call opens its own scope, resolves a
    // fresh reply service, and disposes it — keeping HttpMessageHandler
    // rotation via IHttpClientFactory intact.
    private readonly IServiceScopeFactory? _scopeFactory;
    private readonly ConcurrentDictionary<string, NotificationChannel> _channels = new();
    private readonly ConcurrentDictionary<string, NotificationTemplate> _templates = new();
    private readonly ConcurrentBag<NotificationRecord> _history = new();

    public TeamsNotificationService(
        ILogger<TeamsNotificationService> logger,
        IHttpClientFactory httpClientFactory,
        IServiceScopeFactory? scopeFactory = null)
    {
        _logger = logger;
        _httpClientFactory = httpClientFactory;
        _scopeFactory = scopeFactory;
        InitializeDefaultTemplates();
    }

    public async Task<bool> SendNotificationAsync(TeamsNotification notification)
    {
        _logger.LogInformation("Sending notification to channel {ChannelId}: {Title}", notification.ChannelId, notification.Title);

        if (!_channels.TryGetValue(notification.ChannelId, out var channel))
        {
            _logger.LogWarning("Channel {ChannelId} not found", notification.ChannelId);
            return false;
        }

        var card = BuildMessageCard(notification);
        return await SendToWebhookAsync(channel, card, notification.Title);
    }

    public async Task<bool> SendAdaptiveCardAsync(AdaptiveCardNotification notification)
    {
        _logger.LogInformation("Sending adaptive card to channel {ChannelId}", notification.ChannelId);

        if (!_channels.TryGetValue(notification.ChannelId, out var channel))
            return false;

        var payload = new
        {
            type = "message",
            attachments = new[]
            {
                new
                {
                    contentType = "application/vnd.microsoft.card.adaptive",
                    content = JsonSerializer.Deserialize<object>(notification.CardJson)
                }
            }
        };

        return await SendToWebhookAsync(channel, JsonSerializer.Serialize(payload), "Adaptive Card");
    }

    public async Task<bool> SendAlertAsync(TeamsAlert alert)
    {
        _logger.LogInformation("Sending alert to channel {ChannelId}: {AlertType} - {Severity}", alert.ChannelId, alert.AlertType, alert.Severity);

        // If the alert carries Teams thread context (teamId + rootMessageId
        // via AdditionalInfo) — typically because it was raised by the
        // LinearWebhookController to echo a Linear ticket update back into
        // the originating channel conversation — route it through Graph as a
        // threaded reply so the single-pane-of-glass model is preserved.
        // Fall back to the webhook path on any failure or when Graph creds
        // are not configured, so alerts are never silently dropped.
        if (_scopeFactory is not null
            && alert.AdditionalInfo is { } info
            && info.TryGetValue("teamId", out var teamId)
            && !string.IsNullOrWhiteSpace(teamId)
            && info.TryGetValue("rootMessageId", out var rootMessageId)
            && !string.IsNullOrWhiteSpace(rootMessageId))
        {
            var threadChannelId = info.TryGetValue("threadChannelId", out var tcid)
                                  && !string.IsNullOrWhiteSpace(tcid)
                ? tcid
                : alert.ChannelId;

            await using var scope = _scopeFactory.CreateAsyncScope();
            var threadReplyService = scope.ServiceProvider
                .GetService<ITeamsThreadReplyService>();
            if (threadReplyService is not null)
            {
                var posted = await threadReplyService.PostReplyAsync(
                    teamId,
                    threadChannelId,
                    rootMessageId,
                    alert.Title,
                    alert.Description).ConfigureAwait(false);
                if (posted)
                {
                    return true;
                }
                _logger.LogWarning(
                    "Thread reply to team {TeamId} root {RootMessageId} failed; "
                    + "falling back to channel notification",
                    teamId, rootMessageId);
            }
        }

        var color = alert.Severity switch
        {
            "Critical" => "FF0000",
            "Warning" => "FFA500",
            "Info" => "0078D7",
            _ => "808080"
        };

        var notification = new TeamsNotification(
            alert.ChannelId,
            $"[{alert.Severity}] {alert.Title}",
            alert.Description,
            color,
            null,
            new Dictionary<string, string>
            {
                ["Source"] = alert.Source,
                ["Type"] = alert.AlertType,
                ["Timestamp"] = alert.Timestamp.ToString("yyyy-MM-dd HH:mm:ss UTC")
            },
            null,
            null
        );

        return await SendNotificationAsync(notification);
    }

    public Task<IEnumerable<NotificationChannel>> GetChannelsAsync()
    {
        _logger.LogInformation("Getting notification channels");
        return Task.FromResult<IEnumerable<NotificationChannel>>(_channels.Values);
    }

    public Task<bool> RegisterChannelAsync(ChannelRegistration registration)
    {
        _logger.LogInformation("Registering channel {Name}", registration.Name);

        var channelId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Guid.NewGuid().ToString("N")[..12].ToUpperInvariant()}";
        var channel = new NotificationChannel(
            channelId,
            registration.Name,
            registration.WebhookUrl,
            registration.TeamName,
            registration.ChannelName,
            registration.IsEnabled,
            DateTime.UtcNow,
            null
        );

        _channels[channelId] = channel;
        return Task.FromResult(true); // Production: sync result wrapped
    }

    public Task<bool> RemoveChannelAsync(string channelId)
    {
        _logger.LogInformation("Removing channel {ChannelId}", channelId);
        return Task.FromResult(_channels.TryRemove(channelId, out _));
    }

    public async Task<bool> TestChannelAsync(string channelId)
    {
        _logger.LogInformation("Testing channel {ChannelId}", channelId);

        var notification = new TeamsNotification(
            channelId,
            "Test Notification",
            "This is a test notification from KoreNet Watchdog.",
            "0078D7",
            null,
            new Dictionary<string, string> { ["Status"] = "Test", ["Timestamp"] = DateTime.UtcNow.ToString("O") },
            null,
            null
        );

        return await SendNotificationAsync(notification);
    }

    public Task<IEnumerable<NotificationTemplate>> GetTemplatesAsync()
    {
        _logger.LogInformation("Getting notification templates");
        return Task.FromResult<IEnumerable<NotificationTemplate>>(_templates.Values);
    }

    public Task<bool> CreateTemplateAsync(NotificationTemplate template)
    {
        _logger.LogInformation("Creating template {TemplateId}", template.TemplateId);
        _templates[template.TemplateId] = template;
        return Task.FromResult(true); // Production: sync result wrapped
    }

    public Task<bool> UpdateTemplateAsync(NotificationTemplate template)
    {
        _logger.LogInformation("Updating template {TemplateId}", template.TemplateId);
        _templates[template.TemplateId] = template;
        return Task.FromResult(true); // Production: sync result wrapped
    }

    public Task<bool> DeleteTemplateAsync(string templateId)
    {
        _logger.LogInformation("Deleting template {TemplateId}", templateId);
        return Task.FromResult(_templates.TryRemove(templateId, out _));
    }

    public Task<NotificationHistory> GetNotificationHistoryAsync(DateTime from, DateTime to)
    {
        _logger.LogInformation("Getting notification history from {From} to {To}", from, to);

        var records = _history.Where(r => r.SentAt >= from && r.SentAt <= to).ToList();

        return Task.FromResult(new NotificationHistory(
            from, to,
            records.Count,
            records.Count(r => r.Success),
            records.Count(r => !r.Success),
            records
        ));
    }

    public Task<NotificationStats> GetNotificationStatsAsync(DateTime from, DateTime to)
    {
        _logger.LogInformation("Getting notification stats from {From} to {To}", from, to);

        var records = _history.Where(r => r.SentAt >= from && r.SentAt <= to).ToList();
        var total = records.Count;

        return Task.FromResult(new NotificationStats(
            from, to,
            total,
            total > 0 ? (int)(records.Count(r => r.Success) * 100.0 / total) : 100,
            total > 0 ? (int)(records.Count(r => !r.Success) * 100.0 / total) : 0,
            records.GroupBy(r => r.ChannelId).ToDictionary(g => g.Key, g => g.Count()),
            new Dictionary<string, int> { ["Alert"] = total / 2, ["Info"] = total / 2 }
        ));
    }

    public async Task<bool> SendBatchNotificationsAsync(IEnumerable<TeamsNotification> notifications)
    {
        _logger.LogInformation("Sending batch notifications");

        var tasks = notifications.Select(SendNotificationAsync);
        var results = await Task.WhenAll(tasks);
        return results.All(r => r);
    }

    private string BuildMessageCard(TeamsNotification notification)
    {
        var card = new
        {
            @type = "MessageCard",
            @context = "http://schema.org/extensions",
            themeColor = notification.Color ?? "0078D7",
            summary = notification.Title,
            sections = new[]
            {
                new
                {
                    activityTitle = notification.Title,
                    activitySubtitle = DateTime.UtcNow.ToString("yyyy-MM-dd HH:mm:ss UTC"),
                    activityImage = notification.ImageUrl,
                    facts = notification.Facts?.Select(f => new { name = f.Key, value = f.Value }).ToArray(),
                    text = notification.Message,
                    markdown = true
                }
            },
            potentialAction = string.IsNullOrEmpty(notification.ActionUrl) ? null : new[]
            {
                new
                {
                    @type = "OpenUri",
                    name = notification.ActionTitle ?? "View Details",
                    targets = new[] { new { os = "default", uri = notification.ActionUrl } }
                }
            }
        };

        return JsonSerializer.Serialize(card, new JsonSerializerOptions { DefaultIgnoreCondition = System.Text.Json.Serialization.JsonIgnoreCondition.WhenWritingNull });
    }

    private async Task<bool> SendToWebhookAsync(NotificationChannel channel, string payload, string title)
    {
        try
        {
            var client = _httpClientFactory.CreateClient();
            var content = new StringContent(payload, Encoding.UTF8, "application/json");
            var response = await client.PostAsync(channel.WebhookUrl, content);

            var success = response.IsSuccessStatusCode;
            _history.Add(new NotificationRecord(
                $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}".Substring(0, 16),
                channel.ChannelId,
                title,
                DateTime.UtcNow,
                success,
                success ? null : $"HTTP {(int)response.StatusCode}"
            ));

            _channels[channel.ChannelId] = channel with { LastUsedAt = DateTime.UtcNow };
            return success;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to send notification to channel {ChannelId}", channel.ChannelId);
            _history.Add(new NotificationRecord(
                $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}".Substring(0, 16),
                channel.ChannelId,
                title,
                DateTime.UtcNow,
                false,
                ex.Message
            ));
            return false;
        }
    }

    private void InitializeDefaultTemplates()
    {
        var templates = new[]
        {
            new NotificationTemplate("TPL-ALERT", "Alert Template", "Alert", "[{Severity}] {Title}", "{Description}", "FF0000", new Dictionary<string, string> { ["Source"] = "KoreNet" }),
            new NotificationTemplate("TPL-INFO", "Info Template", "Info", "{Title}", "{Message}", "0078D7", null),
            new NotificationTemplate("TPL-SUCCESS", "Success Template", "Success", "{Title}", "{Message}", "00FF00", null),
            new NotificationTemplate("TPL-TRANSACTION", "Transaction Template", "Transaction", "Transaction {TransactionId}", "Amount: {Amount} {Currency}\nStatus: {Status}", "0078D7", null)
        };

        foreach (var template in templates)
            _templates[template.TemplateId] = template;
    }
}
