using KoreOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreOrchestrator.Module.Services.Implementations;

public class PortalIntegrationService : FabricIntegrationBase, IPortalIntegrationService
{
    public PortalIntegrationService(
        IConfiguration configuration,
        ILogger<PortalIntegrationService> logger)
        : base(
            "Portal",
            configuration["Fabric:GrpcEndpoint"] ?? "https://fabric.korenet.cloud:443",
            configuration["ServiceBus:Endpoint"] ?? "korenet-servicebus-premium.servicebus.windows.net",
            configuration["AzureRedis:ConnectionString"] ?? configuration["Redis:ConnectionString"],
            logger)
    {
    }

    public async Task<PortalResponse> UpdatePortalVisibilityAsync(PortalRequest request, CancellationToken ct = default)
    {
        try
        {
            using var httpClient = new System.Net.Http.HttpClient();
            var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/fabric";
            var payload = new { correlation_id = request.CorrelationId, portal_id = request.PortalId, visibility_type = request.VisibilityType, portal_data = request.PortalData, operation = "update_visibility", service_type = "PORTAL" };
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
            var response = await httpClient.PostAsync($"{fabricEndpoint}/portal/visibility/update", content, ct);
            if (response.IsSuccessStatusCode)
            {
                var data = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(await response.Content.ReadAsStringAsync(ct));
                _logger.LogInformation("Portal visibility updated for PortalId {PortalId}", request.PortalId);
                return new PortalResponse { PortalId = data?.ContainsKey("portal_id") == true ? data["portal_id"]?.ToString() ?? string.Empty : string.Empty, Status = "UPDATED", Results = new Dictionary<string, object>() };
            }
            _logger.LogWarning("Portal visibility update returned {StatusCode}", response.StatusCode);
            return new PortalResponse { Status = "FAILED", Results = new Dictionary<string, object>() };
        }
        catch (Exception ex) { _logger.LogError(ex, "Portal visibility update failed"); return new PortalResponse { Status = "ERROR", Results = new Dictionary<string, object>() }; }
    }

    public async Task<PortalResponse> GetPortalDataAsync(PortalRequest request, CancellationToken ct = default)
    {
        try
        {
            using var httpClient = new System.Net.Http.HttpClient();
            var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/fabric";
            var payload = new { correlation_id = request.CorrelationId, portal_id = request.PortalId, operation = "get_data", service_type = "PORTAL" };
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
            var response = await httpClient.PostAsync($"{fabricEndpoint}/portal/data/get", content, ct);
            if (response.IsSuccessStatusCode)
            {
                var data = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(await response.Content.ReadAsStringAsync(ct));
                _logger.LogInformation("Portal data retrieved for PortalId {PortalId}", request.PortalId);
                return new PortalResponse { PortalId = data?.ContainsKey("portal_id") == true ? data["portal_id"]?.ToString() ?? string.Empty : string.Empty, Status = "RETRIEVED", Results = new Dictionary<string, object>() };
            }
            _logger.LogWarning("Portal data retrieval returned {StatusCode}", response.StatusCode);
            return new PortalResponse { Status = "FAILED", Results = new Dictionary<string, object>() };
        }
        catch (Exception ex) { _logger.LogError(ex, "Portal data retrieval failed"); return new PortalResponse { Status = "ERROR", Results = new Dictionary<string, object>() }; }
    }

    public async Task<PortalResponse> SyncPortalDataAsync(PortalRequest request, CancellationToken ct = default)
    {
        await Task.CompletedTask;
        return default!;
    }
}
