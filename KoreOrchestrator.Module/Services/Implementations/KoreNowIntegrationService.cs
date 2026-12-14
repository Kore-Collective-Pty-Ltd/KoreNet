using KoreOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreOrchestrator.Module.Services.Implementations;

public class KoreNowIntegrationService : FabricIntegrationBase, IKoreNowIntegrationService
{
    public KoreNowIntegrationService(
        IConfiguration configuration,
        ILogger<KoreNowIntegrationService> logger)
        : base(
            "KoreNow",
            configuration["Fabric:GrpcEndpoint"] ?? "https://fabric.korenet.cloud:443",
            configuration["ServiceBus:Endpoint"] ?? "korenet-servicebus-premium.servicebus.windows.net",
            configuration["AzureRedis:ConnectionString"] ?? configuration["Redis:ConnectionString"],
            logger)
    {
    }

    public async Task<KoreNowResponse> ProcessRealTimeTransactionAsync(KoreNowRequest request, CancellationToken ct = default)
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
                transaction_type = request.TransactionType,
                transaction_data = request.TransactionData,
                operation = "process_realtime",
                service_type = "KORENOW"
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

            var response = await httpClient.PostAsync($"{fabricEndpoint}/korenow/transaction/process", content, ct);
            
            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync(ct);
                var data = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(responseContent);
                _logger.LogInformation("KoreNow real-time transaction processed for KoreId {KoreId}", request.KoreId);
                return new KoreNowResponse
                {
                    TransactionId = data?.ContainsKey("transaction_id") == true ? data["transaction_id"]?.ToString() ?? string.Empty : string.Empty,
                    Status = "PROCESSED",
                    ProcessedAt = DateTime.UtcNow
                };
            }
            
            _logger.LogWarning("KoreNow transaction processing returned {StatusCode} for KoreId {KoreId}", response.StatusCode, request.KoreId);
            return new KoreNowResponse { Status = "FAILED", ProcessedAt = DateTime.UtcNow };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "KoreNow transaction processing failed for KoreId {KoreId}", request.KoreId);
            return new KoreNowResponse { Status = "ERROR", ProcessedAt = DateTime.UtcNow };
        }
    }

    public async Task<KoreNowResponse> GetRealTimeStatusAsync(KoreNowRequest request, CancellationToken ct = default)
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
                transaction_type = request.TransactionType,
                operation = "get_status",
                service_type = "KORENOW"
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

            var response = await httpClient.PostAsync($"{fabricEndpoint}/korenow/status/get", content, ct);
            
            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync(ct);
                var data = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(responseContent);
                _logger.LogInformation("KoreNow status retrieved for CorrelationId {CorrelationId}", request.CorrelationId);
                return new KoreNowResponse
                {
                    TransactionId = data?.ContainsKey("transaction_id") == true ? data["transaction_id"]?.ToString() ?? string.Empty : string.Empty,
                    Status = data?.ContainsKey("status") == true ? data["status"]?.ToString() ?? "ACTIVE" : "ACTIVE",
                    ProcessedAt = DateTime.UtcNow
                };
            }
            
            _logger.LogWarning("KoreNow status retrieval returned {StatusCode} for CorrelationId {CorrelationId}", response.StatusCode, request.CorrelationId);
            return new KoreNowResponse { Status = "UNKNOWN", ProcessedAt = DateTime.UtcNow };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "KoreNow status retrieval failed for CorrelationId {CorrelationId}", request.CorrelationId);
            return new KoreNowResponse { Status = "ERROR", ProcessedAt = DateTime.UtcNow };
        }
    }
}
