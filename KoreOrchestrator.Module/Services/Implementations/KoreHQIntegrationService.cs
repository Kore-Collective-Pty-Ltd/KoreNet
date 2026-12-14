using KoreOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreOrchestrator.Module.Services.Implementations;

public class KoreHQIntegrationService : FabricIntegrationBase, IKoreHQIntegrationService
{
    public KoreHQIntegrationService(
        IConfiguration configuration,
        ILogger<KoreHQIntegrationService> logger)
        : base(
            "KoreHQ",
            configuration["Fabric:GrpcEndpoint"] ?? "https://fabric.korenet.cloud:443",
            configuration["ServiceBus:Endpoint"] ?? "korenet-servicebus-premium.servicebus.windows.net",
            configuration["AzureRedis:ConnectionString"] ?? configuration["Redis:ConnectionString"],
            logger)
    {
    }

    public async Task<KoreHQResponse> ExecuteKoreHQCommandAsync(KoreHQRequest request, CancellationToken ct = default)
    {
        try
        {
            using var httpClient = new System.Net.Http.HttpClient();
            var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") 
                ?? "https://api.korenet.cloud/api/v1/fabric";

            var payload = new
            {
                correlation_id = request.CorrelationId,
                kore_id = request.KoreId,
                command_type = request.CommandType,
                command_data = request.CommandData,
                operation = "execute_command",
                service_type = "KOREHQ"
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

            var response = await httpClient.PostAsync($"{fabricEndpoint}/korehq/command/execute", content, ct);
            
            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync(ct);
                var data = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(responseContent);
                _logger.LogInformation("KoreHQ command executed for KoreId {KoreId}", request.KoreId);
                return new KoreHQResponse
                {
                    CommandId = data?.ContainsKey("command_id") == true ? data["command_id"]?.ToString() ?? string.Empty : string.Empty,
                    Status = "EXECUTED",
                    Results = new Dictionary<string, object>()
                };
            }
            
            _logger.LogWarning("KoreHQ command execution returned {StatusCode} for KoreId {KoreId}", response.StatusCode, request.KoreId);
            return new KoreHQResponse { Status = "FAILED", Results = new Dictionary<string, object>() };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "KoreHQ command execution failed for KoreId {KoreId}", request.KoreId);
            return new KoreHQResponse { Status = "ERROR", Results = new Dictionary<string, object>() };
        }
    }

    public async Task<KoreHQResponse> GetKoreHQStatusAsync(KoreHQRequest request, CancellationToken ct = default)
    {
        try
        {
            using var httpClient = new System.Net.Http.HttpClient();
            var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") 
                ?? "https://api.korenet.cloud/api/v1/fabric";

            var payload = new
            {
                correlation_id = request.CorrelationId,
                kore_id = request.KoreId,
                operation = "get_status",
                service_type = "KOREHQ"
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

            var response = await httpClient.PostAsync($"{fabricEndpoint}/korehq/status/get", content, ct);
            
            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync(ct);
                var data = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(responseContent);
                _logger.LogInformation("KoreHQ status retrieved for KoreId {KoreId}", request.KoreId);
                return new KoreHQResponse
                {
                    CommandId = data?.ContainsKey("command_id") == true ? data["command_id"]?.ToString() ?? string.Empty : string.Empty,
                    Status = data?.ContainsKey("status") == true ? data["status"]?.ToString() ?? "ACTIVE" : "ACTIVE",
                    Results = new Dictionary<string, object>()
                };
            }
            
            _logger.LogWarning("KoreHQ status retrieval returned {StatusCode} for KoreId {KoreId}", response.StatusCode, request.KoreId);
            return new KoreHQResponse { Status = "UNKNOWN", Results = new Dictionary<string, object>() };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "KoreHQ status retrieval failed for KoreId {KoreId}", request.KoreId);
            return new KoreHQResponse { Status = "ERROR", Results = new Dictionary<string, object>() };
        }
    }

    public async Task<KoreHQResponse> ExecuteCommandAsync(KoreHQRequest request, CancellationToken ct = default)
    {
        await Task.CompletedTask;
        return default!;
    }

    public async Task<KoreHQResponse> GetSystemStatusAsync(KoreHQRequest request, CancellationToken ct = default)
    {
        await Task.CompletedTask;
        return default!;
    }
}
