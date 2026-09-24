using System.Net.Http.Headers;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using OmniView.Krpt.Models;

namespace OmniView.Krpt.Services;

/// <summary>
/// KoreChain implementation of IKrptKoreChainAnchor.
/// Hashes KRPT trigger payloads and submits them to the KoreChain gateway
/// for on-chain anchoring as operational events.
/// </summary>
public sealed class KoreChainKrptAnchor : IKrptKoreChainAnchor
{
    private readonly HttpClient _httpClient;
    private readonly ILogger<KoreChainKrptAnchor>? _logger;
    private readonly string? _gatewayUrl;
    private readonly string? _gatewayToken;

    /// <summary>
    /// Creates a new KoreChainKrptAnchor.
    /// </summary>
    /// <param name="httpClient">HttpClient for making requests to the KoreChain gateway.</param>
    /// <param name="configuration">Configuration to read gateway settings from.</param>
    /// <param name="logger">Optional logger for diagnostics.</param>
    public KoreChainKrptAnchor(
        HttpClient httpClient,
        IConfiguration configuration,
        ILogger<KoreChainKrptAnchor>? logger = null)
    {
        _httpClient = httpClient;
        _logger = logger;

        _gatewayUrl = Environment.GetEnvironmentVariable("KORECHAIN_GATEWAY_URL")
            ?? configuration.GetValue<string>("KoreChain:GatewayUrl");

        _gatewayToken = Environment.GetEnvironmentVariable("KORECHAIN_GATEWAY_TOKEN")
            ?? configuration.GetValue<string>("KoreChain:GatewayToken");

        if (string.IsNullOrWhiteSpace(_gatewayUrl))
        {
            _logger?.LogWarning("KORECHAIN_GATEWAY_URL is not configured. KoreChain anchoring will be disabled.");
        }
        else
        {
            _logger?.LogInformation("KoreChainKrptAnchor initialized for gateway: {GatewayUrl}", _gatewayUrl);
        }
    }

    /// <summary>
    /// Anchors a KRPT trigger to KoreChain by computing SHA-256 hash of the payload
    /// and submitting to the KoreChain gateway.
    /// </summary>
    public async Task AnchorAsync(KrptTrigger trigger, string? ledgerRefId = null, CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(_gatewayUrl))
        {
            _logger?.LogWarning(
                "Cannot anchor KRPT trigger '{TriggerName}' to KoreChain - gateway URL not configured",
                trigger.Name);
            return;
        }

        try
        {
            var payloadHash = ComputeSha256Hash(trigger.PayloadJson);

            var anchorRequest = new KoreChainAnchorRequest
            {
                EventName = trigger.Name,
                Severity = trigger.Severity,
                RaisedAtUtc = trigger.RaisedAtUtc,
                SourceSystem = trigger.SourceSystem,
                PayloadHash = payloadHash,
                KoreLedgerRef = ledgerRefId
            };

            var jsonContent = JsonSerializer.Serialize(anchorRequest, new JsonSerializerOptions
            {
                PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
                WriteIndented = false
            });

            using var request = new HttpRequestMessage(HttpMethod.Post, $"{_gatewayUrl}/api/anchor/krpt-event")
            {
                Content = new StringContent(jsonContent, Encoding.UTF8, "application/json")
            };

            if (!string.IsNullOrWhiteSpace(_gatewayToken))
            {
                request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", _gatewayToken);
            }

            var response = await _httpClient.SendAsync(request, ct);

            if (response.IsSuccessStatusCode)
            {
                _logger?.LogInformation(
                    "Successfully anchored KRPT trigger '{TriggerName}' to KoreChain. PayloadHash: {PayloadHash}",
                    trigger.Name, payloadHash);
            }
            else
            {
                var responseBody = await response.Content.ReadAsStringAsync(ct);
                _logger?.LogWarning(
                    "Failed to anchor KRPT trigger '{TriggerName}' to KoreChain. Status: {StatusCode}, Response: {Response}",
                    trigger.Name, response.StatusCode, responseBody);
            }
        }
        catch (Exception ex)
        {
            _logger?.LogError(ex,
                "Error anchoring KRPT trigger '{TriggerName}' to KoreChain. Anchoring is best-effort and will not fail the API call.",
                trigger.Name);
        }
    }

    /// <summary>
    /// Computes SHA-256 hash of the input string and returns it as a hex string.
    /// </summary>
    private static string ComputeSha256Hash(string input)
    {
        var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(input));
        return Convert.ToHexString(bytes).ToLowerInvariant();
    }
}

/// <summary>
/// Request payload for KoreChain anchor endpoint.
/// </summary>
internal sealed class KoreChainAnchorRequest
{
    public string EventName { get; set; } = string.Empty;
    public string Severity { get; set; } = string.Empty;
    public DateTime RaisedAtUtc { get; set; }
    public string SourceSystem { get; set; } = string.Empty;
    public string PayloadHash { get; set; } = string.Empty;
    public string? KoreLedgerRef { get; set; }
}
