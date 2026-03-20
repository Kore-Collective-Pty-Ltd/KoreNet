using Fabric.Data.Protos.Omniversal;
using Grpc.Net.Client;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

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
            var payload = new { correlation_id = request.CorrelationId, source = request.Source, destination = request.Destination, transaction_type = request.TransactionType, amount = request.Amount, currency = request.Currency, operation = "get_optimal_route", service_type = "ROUTER" };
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
                var data = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(await response.Content.ReadAsStringAsync(ct));
                _logger.LogInformation("Optimal route retrieved for Source {Source} to Destination {Destination}", request.Source, request.Destination);
                return new RouterDecisionResponse { RouteId = data?.ContainsKey("route_id") == true ? data["route_id"]?.ToString() ?? string.Empty : string.Empty, Status = "ROUTED", SelectedRoute = data?.ContainsKey("selected_route") == true ? data["selected_route"]?.ToString() ?? string.Empty : string.Empty, EstimatedCost = 0m, EstimatedTime = TimeSpan.Zero .ToString().ToString()};
            }
            _logger.LogWarning("Router optimal route returned {StatusCode}", response.StatusCode);
            return new RouterDecisionResponse { Status = "FAILED" };
        }
        catch (Exception ex) { _logger.LogError(ex, "Router optimal route failed"); return new RouterDecisionResponse { Status = "ERROR" }; }
    }
}
