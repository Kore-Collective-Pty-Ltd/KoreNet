using System.Net.Http.Json;
using Microsoft.Extensions.Logging;
using OmniView.Krpt.Models;

namespace OmniView.Krpt.Services;

/// <summary>
/// HTTP implementation of IKrptSentinelNotifier.
/// Posts KRPT triggers to Sentinel KRPT API for ingestion.
/// </summary>
public sealed class HttpKrptSentinelNotifier : IKrptSentinelNotifier
{
    private readonly HttpClient _httpClient;
    private readonly ILogger<HttpKrptSentinelNotifier>? _logger;

    public HttpKrptSentinelNotifier(HttpClient httpClient, ILogger<HttpKrptSentinelNotifier>? logger = null)
    {
        _httpClient = httpClient;
        _logger = logger;
    }

    public async Task NotifyAsync(KrptTrigger trigger, CancellationToken ct = default)
    {
        try
        {
            var response = await _httpClient.PostAsJsonAsync("/api/krpt/ingest", trigger, ct);
            
            if (response.IsSuccessStatusCode)
            {
                _logger?.LogInformation(
                    "Successfully notified Sentinel KRPT API about trigger {TriggerName}",
                    trigger.Name);
            }
            else
            {
                _logger?.LogWarning(
                    "Sentinel KRPT API returned {StatusCode} for trigger {TriggerName}",
                    response.StatusCode, trigger.Name);
            }
        }
        catch (Exception ex)
        {
            _logger?.LogError(ex,
                "Failed to notify Sentinel KRPT API about trigger {TriggerName}",
                trigger.Name);
        }
    }
}
