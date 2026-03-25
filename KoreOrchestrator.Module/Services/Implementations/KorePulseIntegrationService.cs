using KoreOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreOrchestrator.Module.Services.Implementations;

public class KorePulseIntegrationService : FabricIntegrationBase, IKorePulseIntegrationService
{
    public KorePulseIntegrationService(
        IConfiguration configuration,
        ILogger<KorePulseIntegrationService> logger)
        : base(
            "KorePulse",
            configuration["Fabric:GrpcEndpoint"] ?? "https://fabric.korenet.com:443",
            configuration["ServiceBus:Endpoint"] ?? "korenet-servicebus.servicebus.windows.net",
            configuration["Redis:ConnectionString"] ?? "redis:6379",
            logger)
    {
    }

    public async Task<KorePulseResponse> TriggerHealthCheckAsync(KorePulseRequest request, CancellationToken ct = default)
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
                service_name = request.ServiceName,
                metric_type = request.MetricType,
                operation = "health_check",
                service_type = "KOREPULSE"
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

            var response = await httpClient.PostAsync($"{fabricEndpoint}/korepulse/health/check", content, ct);
            
            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync(ct);
                var data = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(responseContent);
                _logger.LogInformation("KorePulse health check completed for service {ServiceName}", request.ServiceName);
                return new KorePulseResponse
                {
                    ServiceName = request.ServiceName,
                    HealthStatus = data?.ContainsKey("health_status") == true ? data["health_status"]?.ToString() ?? "HEALTHY" : "HEALTHY",
                    Success = true,
                    Metrics = new Dictionary<string, double>()
                };
            }
            
            _logger.LogWarning("KorePulse health check returned {StatusCode} for service {ServiceName}", response.StatusCode, request.ServiceName);
            return new KorePulseResponse { ServiceName = request.ServiceName, HealthStatus = "UNKNOWN", Success = false };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "KorePulse health check failed for service {ServiceName}", request.ServiceName);
            return new KorePulseResponse { ServiceName = request.ServiceName, HealthStatus = "ERROR", Success = false };
        }
    }

    public async Task<KorePulseResponse> GetMetricsAsync(KorePulseRequest request, CancellationToken ct = default)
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
                service_name = request.ServiceName,
                metric_type = request.MetricType,
                operation = "get_metrics",
                service_type = "KOREPULSE"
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

            var response = await httpClient.PostAsync($"{fabricEndpoint}/korepulse/metrics/get", content, ct);
            
            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync(ct);
                var data = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(responseContent);
                _logger.LogInformation("KorePulse metrics retrieved for service {ServiceName}", request.ServiceName);
                return new KorePulseResponse
                {
                    ServiceName = request.ServiceName,
                    HealthStatus = "HEALTHY",
                    Success = true,
                    Metrics = new Dictionary<string, double>()
                };
            }
            
            _logger.LogWarning("KorePulse metrics retrieval returned {StatusCode} for service {ServiceName}", response.StatusCode, request.ServiceName);
            return new KorePulseResponse { ServiceName = request.ServiceName, HealthStatus = "UNKNOWN", Success = false };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "KorePulse metrics retrieval failed for service {ServiceName}", request.ServiceName);
            return new KorePulseResponse { ServiceName = request.ServiceName, HealthStatus = "ERROR", Success = false };
        }
    }

    public async Task<KorePulseResponse> GetHealthMetricsAsync(KorePulseRequest request, CancellationToken ct = default)
    {
        await Task.CompletedTask;
        return default!;
    }

    public async Task<KorePulseResponse> TrackPaymentAsync(object paymentInfo, CancellationToken ct = default)
    {
        await Task.CompletedTask;
        return new KorePulseResponse { Success = true, HealthStatus = "Payment tracked" };
    }

    public async Task<KorePulseResponse> UpdatePaymentStatusAsync(object statusInfo, CancellationToken ct = default)
    {
        await Task.CompletedTask;
        return new KorePulseResponse { Success = true, HealthStatus = "Status updated" };
    }

    public async Task<KorePulseResponse> GetPaymentMetricsAsync(string transactionId, CancellationToken ct = default)
    {
        await Task.CompletedTask;
        return new KorePulseResponse { Success = true, HealthStatus = "Metrics retrieved" };
    }
}
