using KoreOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreOrchestrator.Module.Services.Implementations;

public class KoreDoctorIntegrationService : FabricIntegrationBase, IKoreDoctorIntegrationService
{
    public KoreDoctorIntegrationService(
        IConfiguration configuration,
        ILogger<KoreDoctorIntegrationService> logger)
        : base(
            "KoreDoctor",
            configuration["Fabric:GrpcEndpoint"] ?? "https://fabric.korenet.cloud:443",
            configuration["ServiceBus:Endpoint"] ?? "korenet-servicebus-premium.servicebus.windows.net",
            configuration["AzureRedis:ConnectionString"] ?? configuration["Redis:ConnectionString"],
            logger)
    {
    }

    public async Task<KoreDoctorResponse> DiagnoseSystemAsync(KoreDoctorRequest request, CancellationToken ct = default)
    {
        try
        {
            using var httpClient = new System.Net.Http.HttpClient();
            var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") 
                ?? "https://api.korenet.cloud/api/v1/fabric";

            var payload = new
            {
                correlation_id = request.CorrelationId,
                diagnostic_type = request.DiagnosticType,
                diagnostic_data = request.DiagnosticData,
                operation = "diagnose_system",
                service_type = "KOREDOCTOR"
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

            var response = await httpClient.PostAsync($"{fabricEndpoint}/koredoctor/system/diagnose", content, ct);
            
            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync(ct);
                var data = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(responseContent);
                _logger.LogInformation("KoreDoctor system diagnosis completed for DiagnosticType {DiagnosticType}", request.DiagnosticType);
                return new KoreDoctorResponse
                {
                    DiagnosticId = data?.ContainsKey("diagnostic_id") == true ? data["diagnostic_id"]?.ToString() ?? string.Empty : string.Empty,
                    Status = "DIAGNOSED",
                    Issues = new List<string>(),
                    Recommendations = new List<string>()
                };
            }
            
            _logger.LogWarning("KoreDoctor system diagnosis returned {StatusCode} for DiagnosticType {DiagnosticType}", response.StatusCode, request.DiagnosticType);
            return new KoreDoctorResponse { Status = "FAILED", Issues = new List<string>(), Recommendations = new List<string>() };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "KoreDoctor system diagnosis failed for DiagnosticType {DiagnosticType}", request.DiagnosticType);
            return new KoreDoctorResponse { Status = "ERROR", Issues = new List<string>(), Recommendations = new List<string>() };
        }
    }

    public async Task<KoreDoctorResponse> HealSystemAsync(KoreDoctorRequest request, CancellationToken ct = default)
    {
        try
        {
            using var httpClient = new System.Net.Http.HttpClient();
            var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") 
                ?? "https://api.korenet.cloud/api/v1/fabric";

            var payload = new
            {
                correlation_id = request.CorrelationId,
                diagnostic_type = request.DiagnosticType,
                diagnostic_data = request.DiagnosticData,
                operation = "heal_system",
                service_type = "KOREDOCTOR"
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

            var response = await httpClient.PostAsync($"{fabricEndpoint}/koredoctor/system/heal", content, ct);
            
            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync(ct);
                var data = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(responseContent);
                _logger.LogInformation("KoreDoctor system healing completed for CorrelationId {CorrelationId}", request.CorrelationId);
                return new KoreDoctorResponse
                {
                    DiagnosticId = data?.ContainsKey("diagnostic_id") == true ? data["diagnostic_id"]?.ToString() ?? string.Empty : string.Empty,
                    Status = "HEALED",
                    Issues = new List<string>(),
                    Recommendations = new List<string>()
                };
            }
            
            _logger.LogWarning("KoreDoctor system healing returned {StatusCode} for CorrelationId {CorrelationId}", response.StatusCode, request.CorrelationId);
            return new KoreDoctorResponse { Status = "FAILED", Issues = new List<string>(), Recommendations = new List<string>() };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "KoreDoctor system healing failed for CorrelationId {CorrelationId}", request.CorrelationId);
            return new KoreDoctorResponse { Status = "ERROR", Issues = new List<string>(), Recommendations = new List<string>() };
        }
    }
}
