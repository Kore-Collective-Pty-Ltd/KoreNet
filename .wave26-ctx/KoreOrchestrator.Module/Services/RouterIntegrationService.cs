using Fabric.Data.Protos.Omniversal;
using Grpc.Net.Client;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using System.Text.Json;

namespace KoreOrchestrator.Module.Services;

/// <summary>
/// PRODUCTION Router Integration Service
/// All methods require real KoreRouter gRPC service integration - no local routing logic allowed
/// </summary>
public class RouterIntegrationService : IRouterIntegrationService
{
    private readonly IConfiguration _configuration;
    private readonly ILogger<RouterIntegrationService> _logger;
    private readonly IHttpClientFactory _httpClientFactory;

    public RouterIntegrationService(
        IConfiguration configuration, 
        ILogger<RouterIntegrationService> logger,
        IHttpClientFactory httpClientFactory)
    {
        _configuration = configuration;
        _logger = logger;
        _httpClientFactory = httpClientFactory;
    }

    public async Task<RouterDecisionResponse> GetOptimalRouteAsync(RouterDecisionRequest request, CancellationToken ct = default)
    {
        try
        {
            using var httpClient = new System.Net.Http.HttpClient();
            var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/fabric";
            var payload = new
            {
                correlation_id = request.CorrelationId,
                kore_id = request.KoreId,
                amount = request.Amount,
                source_currency = request.SourceCurrency,
                target_currency = request.TargetCurrency,
                priority = request.Priority,
                preferred_rails = request.PreferredRails,
                persona_type = request.PersonaType,
                metadata = request.Metadata,
                operation = "get_optimal_route",
                service_type = "ROUTER"
            };
            var json = System.Text.Json.JsonSerializer.Serialize(payload);
            var content = new System.Net.Http.StringContent(json, System.Text.Encoding.UTF8, "application/json");
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
            var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;
            if (!string.IsNullOrEmpty(lickKey))
            {
                using var hmac = new System.Security.Cryptography.HMACSHA256(System.Text.Encoding.UTF8.GetBytes(lickKey));
                var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(json + "\n" + timestamp));
                httpClient.DefaultRequestHeaders.Add("x-lick-ts", timestamp);
                httpClient.DefaultRequestHeaders.Add("x-lick-sig", BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant());
            }
            var response = await httpClient.PostAsync($"{fabricEndpoint}/router/route/optimal", content, ct);
            if (response.IsSuccessStatusCode)
            {
                var data = JsonSerializer.Deserialize<Dictionary<string, JsonElement>>(await response.Content.ReadAsStringAsync(ct));
                _logger.LogInformation("Optimal route retrieved for SourceCurrency {SourceCurrency} to TargetCurrency {TargetCurrency}", request.SourceCurrency, request.TargetCurrency);
                return new RouterDecisionResponse
                {
                    CorrelationId = request.CorrelationId,
                    SelectedRail = GetStringValue(data, "selected_route", "selected_rail"),
                    Provider = GetStringValue(data, "provider", "route_id"),
                    TotalCost = GetDoubleValue(data, "total_cost"),
                    EstimatedTimeSeconds = GetDoubleValue(data, "estimated_time_seconds"),
                    OptimizationReason = GetStringValue(data, "status", "optimization_reason")
                };
            }
            _logger.LogWarning("Router optimal route returned {StatusCode}", response.StatusCode);
            return new RouterDecisionResponse { CorrelationId = request.CorrelationId, OptimizationReason = "FAILED" };
        }
        catch (Exception ex) { _logger.LogError(ex, "Router optimal route failed"); return new RouterDecisionResponse { CorrelationId = request.CorrelationId, OptimizationReason = "ERROR" }; }
    }

    private static string GetStringValue(IReadOnlyDictionary<string, JsonElement>? data, params string[] keys)
    {
        if (data is null)
        {
            return string.Empty;
        }

        foreach (var key in keys)
        {
            if (data.TryGetValue(key, out var value))
            {
                return value.ValueKind == JsonValueKind.String ? value.GetString() ?? string.Empty : value.ToString();
            }
        }

        return string.Empty;
    }

    private static double GetDoubleValue(IReadOnlyDictionary<string, JsonElement>? data, string key)
    {
        if (data is null || !data.TryGetValue(key, out var value))
        {
            return 0d;
        }

        if (value.ValueKind == JsonValueKind.Number && value.TryGetDouble(out var number))
        {
            return number;
        }

        return double.TryParse(value.ToString(), out var parsed) ? parsed : 0d;
    }
}
