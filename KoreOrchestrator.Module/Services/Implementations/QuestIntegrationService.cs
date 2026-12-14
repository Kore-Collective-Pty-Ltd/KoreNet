using KoreOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreOrchestrator.Module.Services.Implementations;

public class QuestIntegrationService : FabricIntegrationBase, IQuestIntegrationService
{
    public QuestIntegrationService(
        IConfiguration configuration,
        ILogger<QuestIntegrationService> logger)
        : base(
            "Quest",
            configuration["Fabric:GrpcEndpoint"] ?? "https://fabric.korenet.cloud:443",
            configuration["ServiceBus:Endpoint"] ?? "korenet-servicebus-premium.servicebus.windows.net",
            configuration["AzureRedis:ConnectionString"] ?? configuration["Redis:ConnectionString"],
            logger)
    {
    }

    public async Task<QuestResponse> InitiateQuestAsync(QuestRequest request, CancellationToken ct = default)
    {
        try
        {
            using var httpClient = new System.Net.Http.HttpClient();
            var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") 
                ?? "https://api.korenet.cloud/api/v1/fabric";

            var payload = new { correlation_id = request.CorrelationId, quest_id = request.QuestId, quest_type = request.QuestType, quest_data = request.QuestData, operation = "initiate_quest", service_type = "QUEST" };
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

            var response = await httpClient.PostAsync($"{fabricEndpoint}/quest/initiate", content, ct);
            if (response.IsSuccessStatusCode)
            {
                var data = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(await response.Content.ReadAsStringAsync(ct));
                _logger.LogInformation("Quest initiated for QuestId {QuestId}", request.QuestId);
                return new QuestResponse { QuestId = data?.ContainsKey("quest_id") == true ? data["quest_id"]?.ToString() ?? string.Empty : string.Empty, Status = "INITIATED", Results = new Dictionary<string, object>() };
            }
            _logger.LogWarning("Quest initiation returned {StatusCode}", response.StatusCode);
            return new QuestResponse { Status = "FAILED", Results = new Dictionary<string, object>() };
        }
        catch (Exception ex) { _logger.LogError(ex, "Quest initiation failed"); return new QuestResponse { Status = "ERROR", Results = new Dictionary<string, object>() }; }
    }

    public async Task<QuestResponse> CompleteQuestAsync(QuestRequest request, CancellationToken ct = default)
    {
        try
        {
            using var httpClient = new System.Net.Http.HttpClient();
            var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/fabric";
            var payload = new { correlation_id = request.CorrelationId, quest_id = request.QuestId, quest_type = request.QuestType, quest_data = request.QuestData, operation = "complete_quest", service_type = "QUEST" };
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
            var response = await httpClient.PostAsync($"{fabricEndpoint}/quest/complete", content, ct);
            if (response.IsSuccessStatusCode)
            {
                var data = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(await response.Content.ReadAsStringAsync(ct));
                _logger.LogInformation("Quest completed for QuestId {QuestId}", request.QuestId);
                return new QuestResponse { QuestId = data?.ContainsKey("quest_id") == true ? data["quest_id"]?.ToString() ?? string.Empty : string.Empty, Status = "COMPLETED", Results = new Dictionary<string, object>() };
            }
            _logger.LogWarning("Quest completion returned {StatusCode}", response.StatusCode);
            return new QuestResponse { Status = "FAILED", Results = new Dictionary<string, object>() };
        }
        catch (Exception ex) { _logger.LogError(ex, "Quest completion failed"); return new QuestResponse { Status = "ERROR", Results = new Dictionary<string, object>() }; }
    }

    public async Task<QuestResponse> GetQuestStatusAsync(QuestRequest request, CancellationToken ct = default)
    {
        try
        {
            using var httpClient = new System.Net.Http.HttpClient();
            var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/fabric";
            var payload = new { correlation_id = request.CorrelationId, quest_id = request.QuestId, operation = "get_status", service_type = "QUEST" };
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
            var response = await httpClient.PostAsync($"{fabricEndpoint}/quest/status", content, ct);
            if (response.IsSuccessStatusCode)
            {
                var data = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(await response.Content.ReadAsStringAsync(ct));
                _logger.LogInformation("Quest status retrieved for QuestId {QuestId}", request.QuestId);
                return new QuestResponse { QuestId = data?.ContainsKey("quest_id") == true ? data["quest_id"]?.ToString() ?? string.Empty : string.Empty, Status = data?.ContainsKey("status") == true ? data["status"]?.ToString() ?? "UNKNOWN" : "UNKNOWN", Results = new Dictionary<string, object>() };
            }
            _logger.LogWarning("Quest status retrieval returned {StatusCode}", response.StatusCode);
            return new QuestResponse { Status = "FAILED", Results = new Dictionary<string, object>() };
        }
        catch (Exception ex) { _logger.LogError(ex, "Quest status retrieval failed"); return new QuestResponse { Status = "ERROR", Results = new Dictionary<string, object>() }; }
    }
}
