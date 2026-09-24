using System;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using Microsoft.Extensions.Logging;
using OmniView.Krpt.Models;

namespace OmniView.Krpt.Services;

/// <summary>
/// Production Sentinel HTTP notifier implementation.
/// Notifies Sentinel about KRPT triggers via HTTP webhook.
/// </summary>
public sealed class SentinelHttpNotifier : IKrptSentinelNotifier
{
    private readonly ILogger<SentinelHttpNotifier>? _logger;
    private readonly HttpClient _httpClient;
    private readonly string _sentinelUrl;
    private readonly bool _isConfigured;

    // Sentinel configuration
    private const string DefaultSentinelUrl = "https://sentinelapi.korenet.cloud/api/v1/krpt/notify";

    public SentinelHttpNotifier(ILogger<SentinelHttpNotifier>? logger = null, HttpClient? httpClient = null)
    {
        _logger = logger;
        _httpClient = httpClient ?? new HttpClient { Timeout = TimeSpan.FromSeconds(15) };

        try
        {
            _sentinelUrl = Environment.GetEnvironmentVariable("SENTINEL_WEBHOOK_URL") ?? DefaultSentinelUrl;
            
            // Add authorization header if token is available
            var token = Environment.GetEnvironmentVariable("SENTINEL_API_TOKEN");
            if (!string.IsNullOrEmpty(token))
            {
                _httpClient.DefaultRequestHeaders.Authorization = 
                    new System.Net.Http.Headers.AuthenticationHeaderValue("Bearer", token);
            }

            // Add LICK signature header if HMAC key is available
            var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY");
            if (!string.IsNullOrEmpty(lickKey))
            {
                _httpClient.DefaultRequestHeaders.Add("X-LICK-Key-Id", "sentinel-notifier");
            }

            _isConfigured = true;
            _logger?.LogInformation("SentinelHttpNotifier initialized with endpoint {SentinelUrl}", _sentinelUrl);
        }
        catch (Exception ex)
        {
            _logger?.LogWarning(ex, "Failed to initialize Sentinel HTTP notifier");
            _isConfigured = false;
        }
    }

    /// <summary>
    /// Notifies Sentinel about a KRPT trigger via HTTP webhook.
    /// This is best-effort - failures are logged but not thrown.
    /// </summary>
    public async Task NotifyAsync(KrptTrigger trigger, CancellationToken ct = default)
    {
        if (!_isConfigured)
        {
            _logger?.LogDebug("Sentinel notifier is not configured - notification skipped for trigger {TriggerName}", trigger.Name);
            return;
        }

        try
        {
            // Create notification payload
            var notification = new
            {
                triggerName = trigger.Name,
                severity = trigger.Severity,
                sourceSystem = trigger.SourceSystem,
                raisedAtUtc = trigger.RaisedAtUtc.ToString("O"),
                payload = trigger.PayloadJson,
                notificationType = "KRPT_EVENT",
                timestamp = DateTime.UtcNow.ToString("O")
            };

            var json = JsonSerializer.Serialize(notification);
            var content = new StringContent(json, Encoding.UTF8, "application/json");

            // Add LICK signature if key is available
            var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY");
            if (!string.IsNullOrEmpty(lickKey))
            {
                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
                var signature = ComputeHmacSignature(json + timestamp, lickKey);
                content.Headers.Add("X-LICK-Timestamp", timestamp);
                content.Headers.Add("X-LICK-Signature", signature);
            }

            var response = await _httpClient.PostAsync(_sentinelUrl, content, ct);

            if (response.IsSuccessStatusCode)
            {
                _logger?.LogDebug(
                    "Notified Sentinel about KRPT trigger {TriggerName} with severity {Severity}",
                    trigger.Name, trigger.Severity);
            }
            else
            {
                _logger?.LogWarning(
                    "Failed to notify Sentinel about KRPT trigger {TriggerName}: {StatusCode} - {Reason}",
                    trigger.Name, response.StatusCode, response.ReasonPhrase);
            }
        }
        catch (Exception ex)
        {
            // Best-effort - log but don't throw
            _logger?.LogWarning(ex, "Error notifying Sentinel about KRPT trigger {TriggerName}", trigger.Name);
        }
    }

    private static string ComputeHmacSignature(string data, string key)
    {
        using var hmac = new System.Security.Cryptography.HMACSHA256(Encoding.UTF8.GetBytes(key));
        var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(data));
        return Convert.ToHexString(hash).ToLowerInvariant();
    }
}
