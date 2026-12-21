using System;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using Microsoft.Extensions.Logging;
using OmniView.Krpt.Models;

namespace OmniView.Krpt.Services;

/// <summary>
/// Production KoreLedger anchor implementation.
/// Anchors KRPT events to KoreLedger for permanent audit trail.
/// </summary>
public sealed class KoreLedgerAnchorService : IKrptLedgerAnchor
{
    private readonly ILogger<KoreLedgerAnchorService>? _logger;
    private readonly HttpClient _httpClient;
    private readonly string _ledgerUrl;
    private readonly bool _isConfigured;

    // KoreLedger configuration
    private const string DefaultLedgerUrl = "https://koreledger.korenet.cloud/api/v1/anchor";

    public KoreLedgerAnchorService(ILogger<KoreLedgerAnchorService>? logger = null, HttpClient? httpClient = null)
    {
        _logger = logger;
        _httpClient = httpClient ?? new HttpClient { Timeout = TimeSpan.FromSeconds(30) };

        try
        {
            _ledgerUrl = Environment.GetEnvironmentVariable("KORELEDGER_URL") ?? DefaultLedgerUrl;
            
            // Add authorization header if token is available
            var token = Environment.GetEnvironmentVariable("KORELEDGER_API_TOKEN");
            if (!string.IsNullOrEmpty(token))
            {
                _httpClient.DefaultRequestHeaders.Authorization = 
                    new System.Net.Http.Headers.AuthenticationHeaderValue("Bearer", token);
            }

            _isConfigured = true;
            _logger?.LogInformation("KoreLedgerAnchorService initialized with ledger {LedgerUrl}", _ledgerUrl);
        }
        catch (Exception ex)
        {
            _logger?.LogWarning(ex, "Failed to initialize KoreLedger anchor service");
            _isConfigured = false;
        }
    }

    /// <summary>
    /// Anchors a KRPT trigger to KoreLedger and returns the ledger reference ID.
    /// </summary>
    public async Task<string?> AnchorAsync(KrptTrigger trigger, CancellationToken ct = default)
    {
        if (!_isConfigured)
        {
            _logger?.LogWarning("KoreLedger anchor service is not configured - anchor skipped for trigger {TriggerName}", trigger.Name);
            return null;
        }

        try
        {
            // Create ledger anchor request
            var anchorRequest = new
            {
                triggerName = trigger.Name,
                severity = trigger.Severity,
                sourceSystem = trigger.SourceSystem,
                raisedAtUtc = trigger.RaisedAtUtc.ToString("O"),
                payload = trigger.PayloadJson,
                anchorType = "KRPT_AUDIT",
                timestamp = DateTime.UtcNow.ToString("O"),
                ledgerType = "ULL" // Universal Ledger Layer
            };

            var content = new StringContent(
                JsonSerializer.Serialize(anchorRequest),
                Encoding.UTF8,
                "application/json");

            var response = await _httpClient.PostAsync(_ledgerUrl, content, ct);

            if (response.IsSuccessStatusCode)
            {
                var responseBody = await response.Content.ReadAsStringAsync(ct);
                
                // Parse response to get ledger reference ID
                using var doc = JsonDocument.Parse(responseBody);
                var refId = doc.RootElement.TryGetProperty("refId", out var refIdElement) 
                    ? refIdElement.GetString() 
                    : doc.RootElement.TryGetProperty("ledgerRefId", out var ledgerRefElement)
                        ? ledgerRefElement.GetString()
                        : $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}"[..32];

                _logger?.LogInformation(
                    "Anchored KRPT trigger {TriggerName} to KoreLedger with refId {RefId}",
                    trigger.Name, refId);

                return refId;
            }
            else
            {
                _logger?.LogWarning(
                    "Failed to anchor KRPT trigger {TriggerName} to KoreLedger: {StatusCode} - {Reason}",
                    trigger.Name, response.StatusCode, response.ReasonPhrase);
                return null;
            }
        }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "Error anchoring KRPT trigger {TriggerName} to KoreLedger", trigger.Name);
            return null;
        }
    }
}
