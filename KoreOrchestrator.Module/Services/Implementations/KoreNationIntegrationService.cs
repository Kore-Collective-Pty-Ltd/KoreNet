using KoreOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreOrchestrator.Module.Services.Implementations;

public class KoreNationIntegrationService : FabricIntegrationBase, IKoreNationIntegrationService
{
    public KoreNationIntegrationService(
        IConfiguration configuration,
        ILogger<KoreNationIntegrationService> logger)
        : base(
            "KoreNation",
            configuration["Fabric:GrpcEndpoint"] ?? "https://fabric.korenet.cloud:443",
            configuration["ServiceBus:Endpoint"] ?? "korenet-servicebus.servicebus.windows.net",
            configuration["Redis:ConnectionString"] ?? "redis:6379",
            logger)
    {
    }

    public async Task<KoreNationResponse> ValidateCitizenshipAsync(KoreNationRequest request, CancellationToken ct = default)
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
                citizen_type = request.CitizenType,
                registration_type = request.RegistrationType,
                citizen_data = request.CitizenData,
                parameters = request.Parameters,
                operation = "validate_citizenship",
                service_type = "KORENATION"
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

            var response = await httpClient.PostAsync($"{fabricEndpoint}/korenation/citizenship/validate", content, ct);
            
            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync(ct);
                var data = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(responseContent);
                _logger.LogInformation("KoreNation citizenship validation completed for KoreId {KoreId}", request.KoreId);
                return new KoreNationResponse
                {
                    CitizenId = data?.ContainsKey("citizen_id") == true ? data["citizen_id"]?.ToString() ?? string.Empty : string.Empty,
                    Status = "VALIDATED",
                    IsValid = true
                };
            }
            
            _logger.LogWarning("KoreNation citizenship validation returned {StatusCode} for KoreId {KoreId}", response.StatusCode, request.KoreId);
            return new KoreNationResponse { Status = "FAILED", IsValid = false };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "KoreNation citizenship validation failed for KoreId {KoreId}", request.KoreId);
            return new KoreNationResponse { Status = "ERROR", IsValid = false };
        }
    }

    public async Task<KoreNationResponse> RegisterCitizenAsync(KoreNationRequest request, CancellationToken ct = default)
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
                citizen_type = request.CitizenType,
                registration_type = request.RegistrationType,
                citizen_data = request.CitizenData,
                parameters = request.Parameters,
                operation = "register_citizen",
                service_type = "KORENATION"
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

            var response = await httpClient.PostAsync($"{fabricEndpoint}/korenation/citizen/register", content, ct);
            
            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync(ct);
                var data = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(responseContent);
                _logger.LogInformation("KoreNation citizen registration completed for KoreId {KoreId}", request.KoreId);
                return new KoreNationResponse
                {
                    CitizenId = data?.ContainsKey("citizen_id") == true ? data["citizen_id"]?.ToString() ?? string.Empty : string.Empty,
                    Status = "REGISTERED",
                    IsValid = true
                };
            }
            
            _logger.LogWarning("KoreNation citizen registration returned {StatusCode} for KoreId {KoreId}", response.StatusCode, request.KoreId);
            return new KoreNationResponse { Status = "FAILED", IsValid = false };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "KoreNation citizen registration failed for KoreId {KoreId}", request.KoreId);
            return new KoreNationResponse { Status = "ERROR", IsValid = false };
        }
    }
}
