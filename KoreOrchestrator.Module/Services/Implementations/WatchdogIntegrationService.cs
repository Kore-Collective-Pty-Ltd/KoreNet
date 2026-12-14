using KoreOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreOrchestrator.Module.Services.Implementations;

public class WatchdogIntegrationService : FabricIntegrationBase, IWatchdogIntegrationService
{
    public WatchdogIntegrationService(
        IConfiguration configuration,
        ILogger<WatchdogIntegrationService> logger)
        : base(
            "Watchdog",
            configuration["Fabric:GrpcEndpoint"] ?? "https://fabric.korenet.cloud:443",
            configuration["ServiceBus:Endpoint"] ?? "korenet-servicebus-premium.servicebus.windows.net",
            configuration["AzureRedis:ConnectionString"] ?? configuration["Redis:ConnectionString"],
            logger)
    {
    }

    public async Task<WatchdogResponse> MonitorSystemAsync(WatchdogRequest request, CancellationToken ct = default)
    {
        try
        {
            using var httpClient = new System.Net.Http.HttpClient();
            var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") 
                ?? "https://api.korenet.cloud/api/v1/fabric";

            var payload = new
            {
                correlation_id = request.CorrelationId,
                monitor_type = request.MonitorType,
                monitor_data = request.MonitorData,
                operation = "monitor_system",
                service_type = "WATCHDOG"
            };

            var json = System.Text.Json.JsonSerializer.Serialize(payload);
            var content = new System.Net.Http.StringContent(json, System.Text.Encoding.UTF8, "application/json");
            
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
            var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;
            
            if (!string.IsNullOrEmpty(lickKey))
            {
                var canonical = json + "\n" + timestamp;
                using var hmac = new System.Security.Cryptography.HMACSHA256(System.Text.Encoding.UTF8.GetBytes(lickKey));
                var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(canonical));
                var signature = BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant();
                
                httpClient.DefaultRequestHeaders.Add("x-lick-ts", timestamp);
                httpClient.DefaultRequestHeaders.Add("x-lick-sig", signature);
            }

            var response = await httpClient.PostAsync($"{fabricEndpoint}/watchdog/system/monitor", content, ct);
            
            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync(ct);
                var data = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(responseContent);
                _logger.LogInformation("Watchdog system monitoring completed for MonitorType {MonitorType}", request.MonitorType);
                return new WatchdogResponse
                {
                    MonitorId = data?.ContainsKey("monitor_id") == true ? data["monitor_id"]?.ToString() ?? string.Empty : string.Empty,
                    Status = "MONITORING",
                    Alerts = new List<string>()
                };
            }
            
            _logger.LogWarning("Watchdog system monitoring returned {StatusCode} for MonitorType {MonitorType}", response.StatusCode, request.MonitorType);
            return new WatchdogResponse { Status = "FAILED", Alerts = new List<string>() };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Watchdog system monitoring failed for MonitorType {MonitorType}", request.MonitorType);
            return new WatchdogResponse { Status = "ERROR", Alerts = new List<string>() };
        }
    }

    public async Task<WatchdogResponse> GetAlertsAsync(WatchdogRequest request, CancellationToken ct = default)
    {
        try
        {
            using var httpClient = new System.Net.Http.HttpClient();
            var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") 
                ?? "https://api.korenet.cloud/api/v1/fabric";

            var payload = new
            {
                correlation_id = request.CorrelationId,
                monitor_type = request.MonitorType,
                operation = "get_alerts",
                service_type = "WATCHDOG"
            };

            var json = System.Text.Json.JsonSerializer.Serialize(payload);
            var content = new System.Net.Http.StringContent(json, System.Text.Encoding.UTF8, "application/json");
            
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
            var lickKey = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? string.Empty;
            
            if (!string.IsNullOrEmpty(lickKey))
            {
                var canonical = json + "\n" + timestamp;
                using var hmac = new System.Security.Cryptography.HMACSHA256(System.Text.Encoding.UTF8.GetBytes(lickKey));
                var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(canonical));
                var signature = BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant();
                
                httpClient.DefaultRequestHeaders.Add("x-lick-ts", timestamp);
                httpClient.DefaultRequestHeaders.Add("x-lick-sig", signature);
            }

            var response = await httpClient.PostAsync($"{fabricEndpoint}/watchdog/alerts/get", content, ct);
            
            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync(ct);
                var data = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(responseContent);
                _logger.LogInformation("Watchdog alerts retrieved for CorrelationId {CorrelationId}", request.CorrelationId);
                return new WatchdogResponse
                {
                    MonitorId = data?.ContainsKey("monitor_id") == true ? data["monitor_id"]?.ToString() ?? string.Empty : string.Empty,
                    Status = "RETRIEVED",
                    Alerts = new List<string>()
                };
            }
            
            _logger.LogWarning("Watchdog alerts retrieval returned {StatusCode} for CorrelationId {CorrelationId}", response.StatusCode, request.CorrelationId);
            return new WatchdogResponse { Status = "FAILED", Alerts = new List<string>() };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Watchdog alerts retrieval failed for CorrelationId {CorrelationId}", request.CorrelationId);
            return new WatchdogResponse { Status = "ERROR", Alerts = new List<string>() };
        }
    }

    public async Task<WatchdogResponse> TriggerAlertAsync(WatchdogRequest request, CancellationToken ct = default)
    {
        await Task.CompletedTask;
        return default!;
    }
}
