using KoreOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreOrchestrator.Module.Services.Implementations;

public class KoreGuardIntegrationService : FabricIntegrationBase, IKoreGuardIntegrationService
{
    public KoreGuardIntegrationService(
        IConfiguration configuration,
        ILogger<KoreGuardIntegrationService> logger)
        : base(
            "KoreGuard",
            configuration["Fabric:GrpcEndpoint"] ?? "https://fabric.korenet.com:443",
            configuration["ServiceBus:Endpoint"] ?? "korenet-servicebus.servicebus.windows.net",
            configuration["Redis:ConnectionString"] ?? "redis:6379",
            logger)
    {
    }

    public async Task<KoreGuardResponse> ValidateSecurityAsync(KoreGuardRequest request, CancellationToken ct = default)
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
                security_check_type = request.SecurityCheckType,
                security_level = request.SecurityLevel,
                security_data = request.SecurityData,
                parameters = request.Parameters,
                operation = "validate_security",
                service_type = "KOREGUARD"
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

            var response = await httpClient.PostAsync($"{fabricEndpoint}/koreguard/security/validate", content, ct);
            
            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync(ct);
                var data = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(responseContent);
                _logger.LogInformation("KoreGuard security validation completed for KoreId {KoreId}", request.KoreId);
                return new KoreGuardResponse
                {
                    SecurityId = data?.ContainsKey("security_id") == true ? data["security_id"]?.ToString() ?? string.Empty : string.Empty,
                    Status = "VALIDATED",
                    Success = true,
                    IsSecure = true,
                    Threats = new List<string>()
                };
            }
            
            _logger.LogWarning("KoreGuard security validation returned {StatusCode} for KoreId {KoreId}", response.StatusCode, request.KoreId);
            return new KoreGuardResponse { Status = "FAILED", Success = false, IsSecure = false };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "KoreGuard security validation failed for KoreId {KoreId}", request.KoreId);
            return new KoreGuardResponse { Status = "ERROR", Success = false, IsSecure = false };
        }
    }

    public async Task<KoreGuardResponse> DetectThreatsAsync(KoreGuardRequest request, CancellationToken ct = default)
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
                security_check_type = request.SecurityCheckType,
                security_level = request.SecurityLevel,
                security_data = request.SecurityData,
                parameters = request.Parameters,
                operation = "detect_threats",
                service_type = "KOREGUARD"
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

            var response = await httpClient.PostAsync($"{fabricEndpoint}/koreguard/threats/detect", content, ct);
            
            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync(ct);
                var data = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(responseContent);
                _logger.LogInformation("KoreGuard threat detection completed for KoreId {KoreId}", request.KoreId);
                return new KoreGuardResponse
                {
                    SecurityId = data?.ContainsKey("security_id") == true ? data["security_id"]?.ToString() ?? string.Empty : string.Empty,
                    Status = "SCANNED",
                    Success = true,
                    IsSecure = true,
                    Threats = new List<string>()
                };
            }
            
            _logger.LogWarning("KoreGuard threat detection returned {StatusCode} for KoreId {KoreId}", response.StatusCode, request.KoreId);
            return new KoreGuardResponse { Status = "FAILED", Success = false, IsSecure = false };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "KoreGuard threat detection failed for KoreId {KoreId}", request.KoreId);
            return new KoreGuardResponse { Status = "ERROR", Success = false, IsSecure = false };
        }
    }

    public async Task<KoreGuardResponse> DetectThreatAsync(KoreGuardRequest request, CancellationToken ct = default)
    {
        await Task.CompletedTask;
        return default!;
    }

    public async Task<KoreGuardResponse> RegisterTransactionAsync(object transactionInfo, CancellationToken ct = default)
    {
        await Task.CompletedTask;
        return new KoreGuardResponse { Success = true, Status = "Registered" };
    }

    public async Task<KoreGuardResponse> UpdateTransactionStatusAsync(object statusInfo, CancellationToken ct = default)
    {
        await Task.CompletedTask;
        return new KoreGuardResponse { Success = true, Status = "Updated" };
    }

    public async Task<KoreGuardResponse> ReportSecurityIncidentAsync(object incident, CancellationToken ct = default)
    {
        await Task.CompletedTask;
        return new KoreGuardResponse { Success = true, Status = "Reported" };
    }

    public async Task<KoreGuardResponse> GetTransactionSecurityStatusAsync(string transactionId, CancellationToken ct = default)
    {
        await Task.CompletedTask;
        return new KoreGuardResponse { Success = true, Status = "Secure", IsSecure = true };
    }
}
