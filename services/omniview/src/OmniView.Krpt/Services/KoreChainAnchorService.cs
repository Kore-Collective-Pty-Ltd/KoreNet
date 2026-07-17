using System;
using System.Net.Http;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.Extensions.Logging;
using OmniView.Krpt.Models;

namespace OmniView.Krpt.Services;

/// <summary>
/// Production KoreChain anchor implementation.
/// Anchors KRPT events to KoreChain by hashing the payload and submitting to the gateway.
/// </summary>
public sealed class KoreChainAnchorService : IKrptKoreChainAnchor
{
    private readonly ILogger<KoreChainAnchorService>? _logger;
    private readonly HttpClient _httpClient;
    private readonly string _gatewayUrl;
    private readonly bool _isConfigured;

    // KoreChain gateway configuration
    private const string DefaultGatewayUrl = "https://korechain.korenet.cloud/api/v1/anchor";

    public KoreChainAnchorService(ILogger<KoreChainAnchorService>? logger = null, HttpClient? httpClient = null)
    {
        _logger = logger;
        _httpClient = httpClient ?? new HttpClient { Timeout = TimeSpan.FromSeconds(30) };

        try
        {
            _gatewayUrl = Environment.GetEnvironmentVariable("KORECHAIN_GATEWAY_URL") ?? DefaultGatewayUrl;
            
            // Add authorization header if token is available
            var token = Environment.GetEnvironmentVariable("KORECHAIN_API_TOKEN");
            if (!string.IsNullOrEmpty(token))
            {
                _httpClient.DefaultRequestHeaders.Authorization = 
                    new System.Net.Http.Headers.AuthenticationHeaderValue("Bearer", token);
            }

            _isConfigured = true;
            _logger?.LogInformation("KoreChainAnchorService initialized with gateway {GatewayUrl}", _gatewayUrl);
        }
        catch (Exception ex)
        {
            _logger?.LogWarning(ex, "Failed to initialize KoreChain anchor service");
            _isConfigured = false;
        }
    }

    /// <summary>
    /// Anchors a KRPT trigger to KoreChain by hashing the payload and submitting to the gateway.
    /// </summary>
    public async Task AnchorAsync(KrptTrigger trigger, string? ledgerRefId = null, CancellationToken ct = default)
    {
        if (!_isConfigured)
        {
            _logger?.LogWarning("KoreChain anchor service is not configured - anchor skipped for trigger {TriggerName}", trigger.Name);
            return;
        }

        try
        {
            // Create payload hash for anchoring
            var payloadJson = JsonSerializer.Serialize(trigger, new JsonSerializerOptions
            {
                PropertyNamingPolicy = JsonNamingPolicy.CamelCase
            });

            var payloadHash = ComputeSha256Hash(payloadJson);

            // Create anchor request
            var anchorRequest = new
            {
                triggerName = trigger.Name,
                severity = trigger.Severity,
                sourceSystem = trigger.SourceSystem,
                raisedAtUtc = trigger.RaisedAtUtc.ToString("O"),
                payloadHash = payloadHash,
                ledgerRefId = ledgerRefId,
                anchorType = "KRPT_EVENT",
                timestamp = DateTime.UtcNow.ToString("O")
            };

            var content = new StringContent(
                JsonSerializer.Serialize(anchorRequest),
                Encoding.UTF8,
                "application/json");

            var response = await _httpClient.PostAsync(_gatewayUrl, content, ct);

            if (response.IsSuccessStatusCode)
            {
                var responseBody = await response.Content.ReadAsStringAsync(ct);
                _logger?.LogInformation(
                    "Anchored KRPT trigger {TriggerName} to KoreChain with hash {Hash}, response: {Response}",
                    trigger.Name, payloadHash[..16] + "...", responseBody);
            }
            else
            {
                _logger?.LogWarning(
                    "Failed to anchor KRPT trigger {TriggerName} to KoreChain: {StatusCode} - {Reason}",
                    trigger.Name, response.StatusCode, response.ReasonPhrase);
            }
        }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "Error anchoring KRPT trigger {TriggerName} to KoreChain", trigger.Name);
            // Don't throw - anchoring is best-effort
        }
    }

    private static string ComputeSha256Hash(string input)
    {
        using var sha256 = SHA256.Create();
        var bytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(input));
        return Convert.ToHexString(bytes).ToLowerInvariant();
    }
}
