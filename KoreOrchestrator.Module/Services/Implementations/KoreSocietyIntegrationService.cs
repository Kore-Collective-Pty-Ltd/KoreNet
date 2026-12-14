using KoreOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreOrchestrator.Module.Services.Implementations;

public class KoreSocietyIntegrationService : FabricIntegrationBase, IKoreSocietyIntegrationService
{
    public KoreSocietyIntegrationService(
        IConfiguration configuration,
        ILogger<KoreSocietyIntegrationService> logger)
        : base(
            "KoreSociety",
            configuration["Fabric:GrpcEndpoint"] ?? "https://fabric.korenet.cloud:443",
            configuration["ServiceBus:Endpoint"] ?? "korenet-servicebus-premium.servicebus.windows.net",
            configuration["AzureRedis:ConnectionString"] ?? configuration["Redis:ConnectionString"],
            logger)
    {
    }

    public async Task<KoreSocietyResponse> ValidateMembershipAsync(KoreSocietyRequest request, CancellationToken ct = default)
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
                membership_type = request.MembershipType,
                membership_data = request.MembershipData,
                operation = "validate_membership",
                service_type = "KORESOCIETY"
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

            var response = await httpClient.PostAsync($"{fabricEndpoint}/koresociety/membership/validate", content, ct);
            
            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync(ct);
                var data = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(responseContent);
                _logger.LogInformation("KoreSociety membership validation completed for KoreId {KoreId}", request.KoreId);
                return new KoreSocietyResponse
                {
                    MemberId = data?.ContainsKey("member_id") == true ? data["member_id"]?.ToString() ?? string.Empty : string.Empty,
                    Status = "VALIDATED",
                    IsValid = true
                };
            }
            
            _logger.LogWarning("KoreSociety membership validation returned {StatusCode} for KoreId {KoreId}", response.StatusCode, request.KoreId);
            return new KoreSocietyResponse { Status = "FAILED", IsValid = false };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "KoreSociety membership validation failed for KoreId {KoreId}", request.KoreId);
            return new KoreSocietyResponse { Status = "ERROR", IsValid = false };
        }
    }

    public async Task<KoreSocietyResponse> RegisterMemberAsync(KoreSocietyRequest request, CancellationToken ct = default)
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
                membership_type = request.MembershipType,
                membership_data = request.MembershipData,
                operation = "register_member",
                service_type = "KORESOCIETY"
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

            var response = await httpClient.PostAsync($"{fabricEndpoint}/koresociety/member/register", content, ct);
            
            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync(ct);
                var data = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(responseContent);
                _logger.LogInformation("KoreSociety member registration completed for KoreId {KoreId}", request.KoreId);
                return new KoreSocietyResponse
                {
                    MemberId = data?.ContainsKey("member_id") == true ? data["member_id"]?.ToString() ?? string.Empty : string.Empty,
                    Status = "REGISTERED",
                    IsValid = true
                };
            }
            
            _logger.LogWarning("KoreSociety member registration returned {StatusCode} for KoreId {KoreId}", response.StatusCode, request.KoreId);
            return new KoreSocietyResponse { Status = "FAILED", IsValid = false };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "KoreSociety member registration failed for KoreId {KoreId}", request.KoreId);
            return new KoreSocietyResponse { Status = "ERROR", IsValid = false };
        }
    }

    public async Task<KoreSocietyResponse> ProcessSocietyTransactionAsync(KoreSocietyRequest request, CancellationToken ct = default)
    {
        await Task.CompletedTask;
        return default!;
    }

    public async Task<KoreSocietyResponse> ValidateSocietyMembershipAsync(KoreSocietyRequest request, CancellationToken ct = default)
    {
        await Task.CompletedTask;
        return default!;
    }
}
