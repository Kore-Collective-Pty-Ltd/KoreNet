using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Net.Http.Json;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services.Integration;

/// <summary>
/// Production HTTP client for KoreBridge.Module cross-chain orchestration (no synthetic IDs).
/// </summary>
public interface IKoreBridgeCrossChainClient
{
    Task<KoreBridgeOrchestrationResponse> ExecuteCrossChainTransferAsync(
        KoreBridgeTransferPayload payload,
        CancellationToken ct = default);

    Task<JsonElement?> CheckOmega777RiskGateAsync(decimal orderSizeUsd, decimal slippageBps, CancellationToken ct = default);

    Task<JsonElement?> GetOmega777NavAsync(CancellationToken ct = default);

    Task<JsonElement?> MonitorTransferAsync(string koreId, List<string> chains, CancellationToken ct = default);

    Task<JsonElement?> ValidateOnChainAsync(string transactionHash, string chain, CancellationToken ct = default);

    Task<bool> HealthAsync(CancellationToken ct = default);

    Task<JsonElement?> GetSovereignStackStatusAsync(CancellationToken ct = default);
}

public sealed class KoreBridgeTransferPayload
{
    public string KoreId { get; set; } = string.Empty;
    public string SourceChain { get; set; } = string.Empty;
    public string DestinationChain { get; set; } = string.Empty;
    public string FromAddress { get; set; } = string.Empty;
    public string ToAddress { get; set; } = string.Empty;
    public double Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public Dictionary<string, string>? Metadata { get; set; }
    public bool EnableEscrow { get; set; } = true;
    public bool EnableOracle { get; set; } = true;
    public bool EnableRouter { get; set; } = true;
    public bool EnableKoreNow { get; set; } = true;
    public bool EnableUniversalLick { get; set; } = true;
    public List<string>? PersonaIds { get; set; }
}

public sealed class KoreBridgeOrchestrationResponse
{
    public bool Success { get; set; }
    public string KoreId { get; set; } = string.Empty;
    public string TransactionHash { get; set; } = string.Empty;
    public string AnchorHash { get; set; } = string.Empty;
    public string? Error { get; set; }
    public JsonElement? Raw { get; set; }
}

public sealed class KoreBridgeCrossChainClient : IKoreBridgeCrossChainClient
{
    private readonly HttpClient _http;
    private readonly ILogger<KoreBridgeCrossChainClient> _logger;
    private readonly string _baseUrl;

    public KoreBridgeCrossChainClient(
        IHttpClientFactory httpClientFactory,
        IConfiguration configuration,
        ILogger<KoreBridgeCrossChainClient> logger)
    {
        _http = httpClientFactory.CreateClient("KoreBridge");
        _logger = logger;
        _baseUrl = (configuration["Integration:KoreBridge:InternalUrl"]
            ?? configuration["Integration:KoreBridge:Url"]
            ?? "http://korebridge.default.svc.cluster.local").TrimEnd('/');
    }

    public async Task<KoreBridgeOrchestrationResponse> ExecuteCrossChainTransferAsync(
        KoreBridgeTransferPayload payload,
        CancellationToken ct = default)
    {
        var url = $"{_baseUrl}/api/CrossChain/transfer";
        using var response = await _http.PostAsJsonAsync(url, payload, ct);
        var body = await response.Content.ReadAsStringAsync(ct);
        if (!response.IsSuccessStatusCode)
        {
            _logger.LogError("KoreBridge transfer failed HTTP {Status}: {Body}", response.StatusCode, body);
            return new KoreBridgeOrchestrationResponse { Success = false, Error = body };
        }

        using var doc = JsonDocument.Parse(body);
        var root = doc.RootElement;
        var success = root.TryGetProperty("success", out var s) && s.GetBoolean()
            || root.TryGetProperty("Success", out var s2) && s2.GetBoolean();
        var tx = root.TryGetProperty("transactionHash", out var th) ? th.GetString()
            : root.TryGetProperty("TransactionHash", out var th2) ? th2.GetString() : "";
        var koreId = root.TryGetProperty("koreId", out var ki) ? ki.GetString()
            : root.TryGetProperty("KoreId", out var ki2) ? ki2.GetString() : payload.KoreId;
        var anchor = root.TryGetProperty("anchorHash", out var ah) ? ah.GetString()
            : root.TryGetProperty("AnchorHash", out var ah2) ? ah2.GetString() : "";
        var error = root.TryGetProperty("error", out var er) ? er.GetString()
            : root.TryGetProperty("Error", out var er2) ? er2.GetString() : null;

        if (!success)
        {
            _logger.LogError("KoreBridge transfer reported success=false (tx={Tx}): {Error}", tx, error);
        }

        return new KoreBridgeOrchestrationResponse
        {
            Success = success,
            KoreId = koreId ?? payload.KoreId,
            TransactionHash = tx ?? string.Empty,
            AnchorHash = anchor ?? string.Empty,
            Error = error,
            Raw = root.Clone()
        };
    }

    public async Task<JsonElement?> CheckOmega777RiskGateAsync(decimal orderSizeUsd, decimal slippageBps, CancellationToken ct = default)
    {
        try
        {
            var url = $"{_baseUrl}/api/v1/omega777/risk-gate?orderSize={orderSizeUsd}&slippageBps={slippageBps}";
            using var response = await _http.GetAsync(url, ct);
            if (!response.IsSuccessStatusCode) return null;
            using var doc = await JsonDocument.ParseAsync(await response.Content.ReadAsStreamAsync(ct), cancellationToken: ct);
            return doc.RootElement.Clone();
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "Omega777 risk gate check failed against {BaseUrl}", _baseUrl);
            return null;
        }
    }

    public async Task<JsonElement?> GetOmega777NavAsync(CancellationToken ct = default)
    {
        var url = $"{_baseUrl}/api/v1/omega777/nav";
        using var response = await _http.GetAsync(url, ct);
        if (!response.IsSuccessStatusCode) return null;
        using var doc = await JsonDocument.ParseAsync(await response.Content.ReadAsStreamAsync(ct), cancellationToken: ct);
        return doc.RootElement.Clone();
    }

    public async Task<JsonElement?> MonitorTransferAsync(string koreId, List<string> chains, CancellationToken ct = default)
    {
        var url = $"{_baseUrl}/api/CrossChain/monitor";
        using var response = await _http.PostAsJsonAsync(url, new { koreId, chains }, ct);
        if (!response.IsSuccessStatusCode) return null;
        using var doc = await JsonDocument.ParseAsync(await response.Content.ReadAsStreamAsync(ct), cancellationToken: ct);
        return doc.RootElement.Clone();
    }

    public async Task<JsonElement?> ValidateOnChainAsync(string transactionHash, string chain, CancellationToken ct = default)
    {
        var url = $"{_baseUrl}/api/CrossChain/validate";
        using var response = await _http.PostAsJsonAsync(url, new { transactionHash, chain }, ct);
        if (!response.IsSuccessStatusCode) return null;
        using var doc = await JsonDocument.ParseAsync(await response.Content.ReadAsStreamAsync(ct), cancellationToken: ct);
        return doc.RootElement.Clone();
    }

    public async Task<bool> HealthAsync(CancellationToken ct = default)
    {
        try
        {
            using var response = await _http.GetAsync($"{_baseUrl}/api/CrossChain/health", ct);
            return response.IsSuccessStatusCode;
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "KoreBridge health check failed");
            return false;
        }
    }

    public async Task<JsonElement?> GetSovereignStackStatusAsync(CancellationToken ct = default)
    {
        var url = $"{_baseUrl}/api/v1/sovereign-stack/status";
        using var response = await _http.GetAsync(url, ct);
        if (!response.IsSuccessStatusCode) return null;
        using var doc = await JsonDocument.ParseAsync(await response.Content.ReadAsStreamAsync(ct), cancellationToken: ct);
        return doc.RootElement.Clone();
    }
}
