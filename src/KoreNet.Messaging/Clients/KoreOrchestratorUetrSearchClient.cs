using System.Net.Http.Json;
using System.Text.Json;
using KoreNet.Messaging.Abstractions;
using KoreNet.Messaging.Models;
using Microsoft.Extensions.Logging;

namespace KoreNet.Messaging.Clients;

/// <summary>
/// Remote KoreOrchestrator UETR search client — lets any module resolve the optional
/// <see cref="IKoreOrchestratorUetrSearchService"/> cross-search dependency when running
/// in the sovereign-grade per-module deployment topology (no in-process composition).
/// Calls the KoreOrchestrator module over HTTP at KOREORCHESTRATOR_ENDPOINT
/// (default http://koreorchestrator.korenet.svc:80).
/// Fails closed to result-object failures (Success=false / UNREACHABLE) rather than
/// throwing, so a caller iterating several optional cross-search services is not
/// interrupted by one unreachable peer.
/// </summary>
public sealed class KoreOrchestratorUetrSearchClient : IKoreOrchestratorUetrSearchService
{
    private const string BasePath = "api/v1/koreorchestrator/uetr";
    private const string ServiceName = "KoreOrchestrator";

    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
        PropertyNameCaseInsensitive = true
    };

    private readonly HttpClient _httpClient;
    private readonly ILogger<KoreOrchestratorUetrSearchClient> _logger;

    public KoreOrchestratorUetrSearchClient(HttpClient httpClient, ILogger<KoreOrchestratorUetrSearchClient> logger)
    {
        _httpClient = httpClient;
        _logger = logger;
    }

    public async Task<UetrSearchResult> SearchByUetrAsync(string uetr, CancellationToken cancellationToken = default)
    {
        try
        {
            var result = await _httpClient.GetFromJsonAsync<UetrSearchResult>(
                $"{BasePath}/search/{Uri.EscapeDataString(uetr)}", JsonOptions, cancellationToken);
            return result ?? FailedResult(uetr);
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            _logger.LogWarning(ex, "KoreOrchestrator UETR search failed for {Uetr}", uetr);
            return FailedResult(uetr);
        }
    }

    public async Task<UetrSearchResult> SearchByKoreIdAsync(string koreId, CancellationToken cancellationToken = default)
    {
        try
        {
            var result = await _httpClient.GetFromJsonAsync<UetrSearchResult>(
                $"{BasePath}/search-by-kore-id/{Uri.EscapeDataString(koreId)}", JsonOptions, cancellationToken);
            return result ?? FailedResult(string.Empty, koreId);
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            _logger.LogWarning(ex, "KoreOrchestrator KoreID search failed for {KoreId}", koreId);
            return FailedResult(string.Empty, koreId);
        }
    }

    public async Task<IEnumerable<UetrSearchResult>> BatchSearchByUetrAsync(IEnumerable<string> uetrs, CancellationToken cancellationToken = default)
    {
        try
        {
            var response = await _httpClient.PostAsJsonAsync($"{BasePath}/batch-search", uetrs, JsonOptions, cancellationToken);
            response.EnsureSuccessStatusCode();
            var results = await response.Content.ReadFromJsonAsync<List<UetrSearchResult>>(JsonOptions, cancellationToken);
            return results ?? Enumerable.Empty<UetrSearchResult>();
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            _logger.LogWarning(ex, "KoreOrchestrator batch UETR search failed");
            return Enumerable.Empty<UetrSearchResult>();
        }
    }

    public async Task<UetrSyncStatus> GetUetrSyncStatusAsync(CancellationToken cancellationToken = default)
    {
        try
        {
            var result = await _httpClient.GetFromJsonAsync<UetrSyncStatus>($"{BasePath}/sync-status/uetr", JsonOptions, cancellationToken);
            return result ?? UnreachableUetrStatus();
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            _logger.LogWarning(ex, "KoreOrchestrator UETR sync status call failed");
            return UnreachableUetrStatus();
        }
    }

    public async Task<UvSyncStatus> GetUvSyncStatusAsync(CancellationToken cancellationToken = default)
    {
        try
        {
            var result = await _httpClient.GetFromJsonAsync<UvSyncStatus>($"{BasePath}/sync-status/uv", JsonOptions, cancellationToken);
            return result ?? new UvSyncStatus(ServiceName, false, DateTime.UtcNow, "UNREACHABLE", 0, "UNREACHABLE");
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            _logger.LogWarning(ex, "KoreOrchestrator UV sync status call failed");
            return new UvSyncStatus(ServiceName, false, DateTime.UtcNow, "UNREACHABLE", 0, "UNREACHABLE");
        }
    }

    public async Task<RailSyncStatus> GetRailSyncStatusAsync(CancellationToken cancellationToken = default)
    {
        try
        {
            var result = await _httpClient.GetFromJsonAsync<RailSyncStatus>($"{BasePath}/sync-status/rail", JsonOptions, cancellationToken);
            return result ?? new RailSyncStatus(ServiceName, false, DateTime.UtcNow, new Dictionary<string, bool>(), "UNREACHABLE");
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            _logger.LogWarning(ex, "KoreOrchestrator rail sync status call failed");
            return new RailSyncStatus(ServiceName, false, DateTime.UtcNow, new Dictionary<string, bool>(), "UNREACHABLE");
        }
    }

    public async Task<LedgerSyncStatus> GetLedgerSyncStatusAsync(CancellationToken cancellationToken = default)
    {
        try
        {
            var result = await _httpClient.GetFromJsonAsync<LedgerSyncStatus>($"{BasePath}/sync-status/ledger", JsonOptions, cancellationToken);
            return result ?? new LedgerSyncStatus(ServiceName, false, DateTime.UtcNow, 0m, 0, "UNREACHABLE");
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            _logger.LogWarning(ex, "KoreOrchestrator ledger sync status call failed");
            return new LedgerSyncStatus(ServiceName, false, DateTime.UtcNow, 0m, 0, "UNREACHABLE");
        }
    }

    public async Task<TopologySyncValidation> ValidateTopologySyncAsync(CancellationToken cancellationToken = default)
    {
        try
        {
            var result = await _httpClient.GetFromJsonAsync<TopologySyncValidation>($"{BasePath}/sync-status/topology", JsonOptions, cancellationToken);
            return result ?? UnreachableTopologyValidation();
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            _logger.LogWarning(ex, "KoreOrchestrator topology sync validation call failed");
            return UnreachableTopologyValidation();
        }
    }

    private static UetrSearchResult FailedResult(string uetr, string? koreId = null) =>
        new(false, uetr, koreId, null, null, null, null, null, null, null, null,
            ServiceName, DateTime.UtcNow, new Dictionary<string, object>());

    private static UetrSyncStatus UnreachableUetrStatus() =>
        new(ServiceName, false, DateTime.UtcNow, 0, 0, 0, "UNREACHABLE");

    private static TopologySyncValidation UnreachableTopologyValidation() =>
        new(ServiceName, false, false, false, false, false, DateTime.UtcNow,
            new Dictionary<string, string> { ["error"] = "koreorchestrator unreachable" });
}
