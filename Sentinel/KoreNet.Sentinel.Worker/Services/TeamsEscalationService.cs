using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.Extensions.Options;

namespace KoreNet.Sentinel.Worker.Services;

/// <summary>
/// Teams webhook escalation channel implementation.
/// Posts adaptive cards to configured Teams channels.
/// </summary>
public class TeamsEscalationService : ITeamsEscalationService
{
    private readonly HttpClient _httpClient;
    private readonly TeamsEscalationOptions _options;
    private readonly ILogger<TeamsEscalationService> _logger;

    public string ChannelName => "Teams";
    public bool IsConfigured => !string.IsNullOrEmpty(_options.OpsPaymentsWebhookUrl) || 
                                 !string.IsNullOrEmpty(_options.OpsEscalationsWebhookUrl);

    public TeamsEscalationService(
        HttpClient httpClient,
        IOptions<TeamsEscalationOptions> options,
        ILogger<TeamsEscalationService> logger)
    {
        _httpClient = httpClient;
        _options = options.Value;
        _logger = logger;
    }

    public async Task<ChannelResult> SendEscalationAsync(EscalationPayload payload)
    {
        var stopwatch = System.Diagnostics.Stopwatch.StartNew();
        var result = new ChannelResult { Channel = ChannelName };

        try
        {
            if (!IsConfigured)
            {
                _logger.LogWarning("Teams escalation not configured, skipping");
                result.Success = false;
                result.Error = "Teams webhook not configured";
                return result;
            }

            var card = BuildAdaptiveCard(payload);
            var webhookUrls = GetWebhookUrls(payload.EscalationLevel);

            var tasks = webhookUrls.Select(url => PostToWebhookAsync(url, card)).ToList();
            var results = await Task.WhenAll(tasks);

            var successCount = results.Count(r => r);
            result.Success = successCount > 0;
            result.ReferenceId = $"TEAMS-{payload.EscalationId}";

            if (successCount < results.Length)
            {
                result.Error = $"Posted to {successCount}/{results.Length} webhooks";
            }

            _logger.LogInformation("Teams escalation sent for KoreId {KoreId}, level {Level}, success: {Success}",
                payload.KoreId, payload.EscalationLevel, result.Success);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error sending Teams escalation for KoreId {KoreId}", payload.KoreId);
            result.Success = false;
            result.Error = ex.Message;
        }
        finally
        {
            stopwatch.Stop();
            result.DurationMs = (int)stopwatch.ElapsedMilliseconds;
        }

        return result;
    }

    private List<string> GetWebhookUrls(int escalationLevel)
    {
        var urls = new List<string>();

        if (!string.IsNullOrEmpty(_options.OpsPaymentsWebhookUrl))
        {
            urls.Add(_options.OpsPaymentsWebhookUrl);
        }

        if (escalationLevel >= 2 && !string.IsNullOrEmpty(_options.OpsEscalationsWebhookUrl))
        {
            urls.Add(_options.OpsEscalationsWebhookUrl);
        }

        if (escalationLevel >= 3 && !string.IsNullOrEmpty(_options.OpsCriticalWebhookUrl))
        {
            urls.Add(_options.OpsCriticalWebhookUrl);
        }

        return urls;
    }

    private async Task<bool> PostToWebhookAsync(string webhookUrl, object card)
    {
        try
        {
            var response = await _httpClient.PostAsJsonAsync(webhookUrl, card);
            return response.IsSuccessStatusCode;
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Failed to post to Teams webhook");
            return false;
        }
    }

    private object BuildAdaptiveCard(EscalationPayload payload)
    {
        var levelColor = payload.EscalationLevel switch
        {
            1 => "warning",
            2 => "warning",
            3 => "attention",
            4 => "attention",
            _ => "default"
        };

        var levelEmoji = payload.EscalationLevel switch
        {
            1 => "Warning",
            2 => "Warning",
            3 => "Attention",
            4 => "Attention",
            _ => "Default"
        };

        return new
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
                            new
                            {
                                type = "TextBlock",
                                text = $"Visibility Escalation - Level {payload.EscalationLevel}",
                                weight = "bolder",
                                size = "large",
                                color = levelColor
                            },
                            new
                            {
                                type = "FactSet",
                                facts = new[]
                                {
                                    new { title = "KoreId", value = payload.KoreId.ToString() },
                                    new { title = "Amount", value = $"{payload.Currency} {payload.Amount:N2}" },
                                    new { title = "Beneficiary", value = payload.BeneficiaryName ?? "N/A" },
                                    new { title = "Account", value = payload.BeneficiaryAccount ?? "N/A" },
                                    new { title = "Bank", value = payload.Bank },
                                    new { title = "Rail", value = payload.Rail },
                                    new { title = "Value Date", value = payload.ValueDate.ToString("yyyy-MM-dd") },
                                    new { title = "UETR", value = payload.Uetr ?? "N/A" },
                                    new { title = "Credit Confirmed", value = payload.FirstCreditConfirmedAt.ToString("yyyy-MM-dd HH:mm:ss UTC") },
                                    new { title = "Time Since Credit", value = FormatTimeSpan(payload.TimeSinceCreditConfirmed) }
                                }
                            },
                            new
                            {
                                type = "TextBlock",
                                text = "Beneficiary has not confirmed visibility of funds. Please investigate.",
                                wrap = true,
                                color = levelColor
                            }
                        },
                        actions = new[]
                        {
                            new
                            {
                                type = "Action.OpenUrl",
                                title = "View in Sentinel",
                                url = $"https://sentinel.korenet.cloud/visibility/{payload.KoreId}"
                            },
                            new
                            {
                                type = "Action.OpenUrl",
                                title = "Confirm Visibility",
                                url = $"https://sentinel.korenet.cloud/visibility/{payload.KoreId}/confirm"
                            }
                        }
                    }
                }
            }
        };
    }

    private static string FormatTimeSpan(TimeSpan ts)
    {
        if (ts.TotalDays >= 1)
            return $"{(int)ts.TotalDays}d {ts.Hours}h {ts.Minutes}m";
        if (ts.TotalHours >= 1)
            return $"{(int)ts.TotalHours}h {ts.Minutes}m";
        return $"{(int)ts.TotalMinutes}m";
    }
}

/// <summary>
/// Configuration options for Teams escalation.
/// </summary>
public class TeamsEscalationOptions
{
    /// <summary>
    /// Webhook URL for #ops-payments channel.
    /// </summary>
    public string? OpsPaymentsWebhookUrl { get; set; }

    /// <summary>
    /// Webhook URL for #ops-escalations channel.
    /// </summary>
    public string? OpsEscalationsWebhookUrl { get; set; }

    /// <summary>
    /// Webhook URL for #ops-critical channel.
    /// </summary>
    public string? OpsCriticalWebhookUrl { get; set; }
}
