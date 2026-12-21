using System.Net.Http.Json;
using System.Text.Json;
using Microsoft.Extensions.Logging;
using OmniView.Krpt.Models;

namespace OmniView.Krpt.Services;

/// <summary>
/// Configuration options for HTTP-based Sentinel forwarding.
/// </summary>
public class KrptSentinelForwarderOptions
{
    /// <summary>
    /// Sentinel KRPT ingestion endpoint URL.
    /// Read from SENTINEL_KRPT_ENDPOINT env var.
    /// Example: https://sentinel-omniview.korenet.cloud/api/krpt/ingest
    /// </summary>
    public string? Endpoint { get; set; }

    /// <summary>
    /// Optional API key for authenticating with Sentinel.
    /// Read from SENTINEL_KRPT_INGEST_KEY env var.
    /// If set, will be sent as X-KRPT-INGEST-KEY header.
    /// </summary>
    public string? IngestKey { get; set; }

    /// <summary>
    /// Whether forwarding is enabled (endpoint is configured).
    /// </summary>
    public bool Enabled => !string.IsNullOrWhiteSpace(Endpoint);
}

/// <summary>
/// HTTP-based implementation of IKrptSentinelForwarder.
/// Forwards KRPT triggers to Sentinel via HTTP POST.
/// </summary>
public sealed class HttpKrptSentinelForwarder : IKrptSentinelForwarder
{
    private readonly HttpClient _httpClient;
    private readonly KrptSentinelForwarderOptions _options;
    private readonly ILogger<HttpKrptSentinelForwarder>? _logger;

    public HttpKrptSentinelForwarder(
        HttpClient httpClient,
        KrptSentinelForwarderOptions options,
        ILogger<HttpKrptSentinelForwarder>? logger = null)
    {
        _httpClient = httpClient;
        _options = options;
        _logger = logger;
    }

    public async Task<bool> ForwardAsync(KrptTrigger trigger, CancellationToken ct = default)
    {
        if (!_options.Enabled)
        {
            _logger?.LogDebug("Sentinel forwarding disabled (no endpoint configured)");
            return true;
        }

        try
        {
            using var request = new HttpRequestMessage(HttpMethod.Post, _options.Endpoint);

            if (!string.IsNullOrWhiteSpace(_options.IngestKey))
            {
                request.Headers.Add("X-KRPT-INGEST-KEY", _options.IngestKey);
            }

            var payload = new
            {
                name = trigger.Name,
                severity = trigger.Severity,
                raisedAtUtc = trigger.RaisedAtUtc,
                sourceSystem = trigger.SourceSystem,
                payloadJson = trigger.PayloadJson
            };

            request.Content = JsonContent.Create(payload, options: new JsonSerializerOptions
            {
                PropertyNamingPolicy = JsonNamingPolicy.CamelCase
            });

            var response = await _httpClient.SendAsync(request, ct);

            if (response.IsSuccessStatusCode)
            {
                _logger?.LogInformation(
                    "KRPT trigger {TriggerName} forwarded to Sentinel successfully",
                    trigger.Name);
                return true;
            }

            _logger?.LogWarning(
                "Failed to forward KRPT trigger {TriggerName} to Sentinel: {StatusCode}",
                trigger.Name, response.StatusCode);
            return false;
        }
        catch (Exception ex)
        {
            _logger?.LogError(ex,
                "Error forwarding KRPT trigger {TriggerName} to Sentinel",
                trigger.Name);
            return false;
        }
    }
}
