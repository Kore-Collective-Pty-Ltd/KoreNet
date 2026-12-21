using System;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Microsoft.Extensions.Logging;

namespace KoreNow.Module.Services;

public interface IV8GatewayRailsService
{
    /// <summary>
    /// Triggers the real escrow-release rail endpoint
    /// ({KORENET_API_URL}/api/escrow/release — the same endpoint the
    /// settlement engine invokes post-settlement). Fail-closed: an
    /// unreachable or rejected call returns Success=false, never assumed.
    /// </summary>
    Task<V8RailCallResult> EscrowReleaseAsync(string escrowRef, string useCase, string? correlationId, CancellationToken ct = default);

    /// <summary>
    /// Triggers the real ledger-sync rail endpoint
    /// ({KORENET_API_URL}/api/ledger/sync — the mirror-reconcile hook used by
    /// the settlement engine). Fail-closed on unreachable API.
    /// </summary>
    Task<V8RailCallResult> LedgerSyncAsync(string accountRef, string? correlationId, CancellationToken ct = default);
}

public sealed class V8GatewayRailsService : IV8GatewayRailsService
{
    private readonly HttpClient _http;
    private readonly IAuditTrail _audit;
    private readonly ILogger<V8GatewayRailsService> _logger;
    private readonly string _apiUrl;

    public V8GatewayRailsService(
        IHttpClientFactory httpClientFactory,
        IAuditTrail audit,
        ILogger<V8GatewayRailsService> logger)
    {
        _http = httpClientFactory.CreateClient("KoreNowSettlement");
        _audit = audit;
        _logger = logger;
        _apiUrl = Environment.GetEnvironmentVariable("KORENET_API_URL") ?? "https://api.korenet.cloud";
    }

    public Task<V8RailCallResult> EscrowReleaseAsync(
        string escrowRef, string useCase, string? correlationId, CancellationToken ct = default) =>
        CallAsync("/api/escrow/release", new { escrowRef, useCase, correlationId }, "V8EscrowRelease", correlationId, ct);

    public Task<V8RailCallResult> LedgerSyncAsync(
        string accountRef, string? correlationId, CancellationToken ct = default) =>
        CallAsync("/api/ledger/sync", new { accountRef, correlationId }, "V8NostroSync", correlationId, ct);

    private async Task<V8RailCallResult> CallAsync(
        string path, object payload, string auditEvent, string? correlationId, CancellationToken ct)
    {
        try
        {
            var node = JsonSerializer.SerializeToNode(payload)!.AsObject();
            node["timestamp"] = DateTime.UtcNow;
            var body = node.ToJsonString();
            var response = await _http.PostAsync(
                $"{_apiUrl}{path}",
                new StringContent(body, Encoding.UTF8, "application/json"), ct);

            var result = new V8RailCallResult
            {
                Success = response.IsSuccessStatusCode,
                Endpoint = path,
                HttpStatus = (int)response.StatusCode
            };
            if (!response.IsSuccessStatusCode)
                result.Error = $"rail endpoint returned HTTP {(int)response.StatusCode}";

            await _audit.LogAsync($"KoreNow.{auditEvent}", new
            {
                path,
                correlationId,
                httpStatus = (int)response.StatusCode,
                success = result.Success
            });
            return result;
        }
        catch (Exception ex)
        {
            _logger.LogWarning(ex, "v8 rail call failed: {Path}", path);
            await _audit.LogAsync($"KoreNow.{auditEvent}Failed", new
            {
                path,
                correlationId,
                error = ex.Message
            });
            return new V8RailCallResult
            {
                Success = false,
                Endpoint = path,
                Error = ex.Message
            };
        }
    }
}

public sealed class V8RailCallResult
{
    public bool Success { get; set; }
    public string Endpoint { get; set; } = string.Empty;
    public int? HttpStatus { get; set; }
    public string? Error { get; set; }
}
