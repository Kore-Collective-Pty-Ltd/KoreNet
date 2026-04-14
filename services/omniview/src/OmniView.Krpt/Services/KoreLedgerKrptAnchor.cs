using System.Net.Http.Headers;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using OmniView.Krpt.Models;

namespace OmniView.Krpt.Services;

/// <summary>
/// KoreLedger implementation of IKrptLedgerAnchor.
/// Submits KRPT triggers to the KoreLedger service for permanent ledger anchoring.
/// </summary>
public sealed class KoreLedgerKrptAnchor : IKrptLedgerAnchor
{
    private readonly HttpClient _httpClient;
    private readonly ILogger<KoreLedgerKrptAnchor>? _logger;
    private readonly string? _ledgerUrl;
    private readonly string? _ledgerToken;

    /// <summary>
    /// Creates a new KoreLedgerKrptAnchor.
    /// </summary>
    /// <param name="httpClient">HttpClient for making requests to the KoreLedger service.</param>
    /// <param name="configuration">Configuration to read ledger settings from.</param>
    /// <param name="logger">Optional logger for diagnostics.</param>
    public KoreLedgerKrptAnchor(
        HttpClient httpClient,
        IConfiguration configuration,
        ILogger<KoreLedgerKrptAnchor>? logger = null)
    {
        _httpClient = httpClient;
        _logger = logger;

        _ledgerUrl = Environment.GetEnvironmentVariable("KORELEDGER_URL")
            ?? configuration.GetValue<string>("KoreLedger:Url")
            ?? "https://api.korenet.cloud/api/v1/ledger";

        _ledgerToken = Environment.GetEnvironmentVariable("KORELEDGER_TOKEN")
            ?? configuration.GetValue<string>("KoreLedger:Token");

        if (string.IsNullOrWhiteSpace(_ledgerUrl))
        {
            _logger?.LogWarning("KORELEDGER_URL is not configured. KoreLedger anchoring will be disabled.");
        }
        else
        {
            _logger?.LogInformation("KoreLedgerKrptAnchor initialized for ledger: {LedgerUrl}", _ledgerUrl);
        }
    }

    /// <summary>
    /// Anchors a KRPT trigger to KoreLedger by computing a hash and submitting to the ledger service.
    /// </summary>
    /// <param name="trigger">The KRPT trigger to anchor.</param>
    /// <param name="ct">Cancellation token.</param>
    /// <returns>The ledger reference ID if successful, null otherwise.</returns>
    public async Task<string?> AnchorAsync(KrptTrigger trigger, CancellationToken ct = default)
    {
        if (string.IsNullOrWhiteSpace(_ledgerUrl))
        {
            _logger?.LogWarning(
                "Cannot anchor KRPT trigger '{TriggerName}' to KoreLedger - ledger URL not configured",
                trigger.Name);
            return null;
        }

        try
        {
            // Generate cryptographic ledger reference ID
            var idBytes = new byte[16];
            RandomNumberGenerator.Fill(idBytes);
            var ledgerRefId = $"KRPT-{Convert.ToHexString(idBytes).ToLowerInvariant()}";

            var payloadHash = ComputeSha256Hash(trigger.PayloadJson);

            var anchorRequest = new KoreLedgerAnchorRequest
            {
                LedgerRefId = ledgerRefId,
                EventName = trigger.Name,
                Severity = trigger.Severity,
                RaisedAtUtc = trigger.RaisedAtUtc,
                SourceSystem = trigger.SourceSystem,
                PayloadHash = payloadHash,
                PayloadJson = trigger.PayloadJson,
                AnchorType = "KRPT_TRIGGER"
            };

            var json = JsonSerializer.Serialize(anchorRequest);
            using var content = new StringContent(json, Encoding.UTF8, "application/json");

            if (!string.IsNullOrWhiteSpace(_ledgerToken))
            {
                _httpClient.DefaultRequestHeaders.Authorization =
                    new AuthenticationHeaderValue("Bearer", _ledgerToken);
            }

            using var response = await _httpClient.PostAsync($"{_ledgerUrl}/anchor", content, ct);
            response.EnsureSuccessStatusCode();

            var responseJson = await response.Content.ReadAsStringAsync(ct);
            var anchorResponse = JsonSerializer.Deserialize<KoreLedgerAnchorResponse>(responseJson);

            _logger?.LogInformation(
                "KRPT trigger '{TriggerName}' anchored to KoreLedger with ref {LedgerRefId}",
                trigger.Name, anchorResponse?.LedgerRefId ?? ledgerRefId);

            return anchorResponse?.LedgerRefId ?? ledgerRefId;
        }
        catch (Exception ex)
        {
            _logger?.LogError(ex,
                "Error anchoring KRPT trigger '{TriggerName}' to KoreLedger. Anchoring is best-effort and will not fail the API call.",
                trigger.Name);
            return null;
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
/// Request payload for KoreLedger anchor endpoint.
/// </summary>
internal sealed class KoreLedgerAnchorRequest
{
    public string LedgerRefId { get; set; } = string.Empty;
    public string EventName { get; set; } = string.Empty;
    public string Severity { get; set; } = string.Empty;
    public DateTime RaisedAtUtc { get; set; }
    public string SourceSystem { get; set; } = string.Empty;
    public string PayloadHash { get; set; } = string.Empty;
    public string PayloadJson { get; set; } = string.Empty;
    public string AnchorType { get; set; } = string.Empty;
}

/// <summary>
/// Response from KoreLedger anchor endpoint.
/// </summary>
internal sealed class KoreLedgerAnchorResponse
{
    public string? LedgerRefId { get; set; }
    public bool Success { get; set; }
    public string? Message { get; set; }
}
