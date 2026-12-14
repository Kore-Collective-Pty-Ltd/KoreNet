using KoreOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreOrchestrator.Module.Services.Implementations;

public class OneKoreIntegrationService : FabricIntegrationBase, IOneKoreIntegrationService
{
    public OneKoreIntegrationService(
        IConfiguration configuration,
        ILogger<OneKoreIntegrationService> logger)
        : base(
            "OneKore",
            configuration["Fabric:GrpcEndpoint"] ?? "https://fabric.korenet.cloud:443",
            configuration["ServiceBus:Endpoint"] ?? "korenet-servicebus-premium.servicebus.windows.net",
            configuration["AzureRedis:ConnectionString"] ?? configuration["Redis:ConnectionString"],
            logger)
    {
    }

    public async Task<OneKoreResponse> ProcessOneKoreTransactionAsync(OneKoreRequest request, CancellationToken ct = default)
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
                account_ids = request.AccountIds,
                operation_type = request.OperationType,
                operation = "process_transaction",
                service_type = "ONEKORE"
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

            var response = await httpClient.PostAsync($"{fabricEndpoint}/onekore/transaction/process", content, ct);
            
            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync(ct);
                var data = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(responseContent);
                _logger.LogInformation("OneKore transaction processed for KoreId {KoreId}", request.KoreId);
                return new OneKoreResponse
                {
                    UnifiedAccountId = data?.ContainsKey("unified_account_id") == true ? data["unified_account_id"]?.ToString() ?? string.Empty : string.Empty,
                    Status = "PROCESSED",
                    LinkedAccounts = request.AccountIds
                };
            }
            
            _logger.LogWarning("OneKore transaction processing returned {StatusCode} for KoreId {KoreId}", response.StatusCode, request.KoreId);
            return new OneKoreResponse { Status = "FAILED", LinkedAccounts = new List<string>() };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "OneKore transaction processing failed for KoreId {KoreId}", request.KoreId);
            return new OneKoreResponse { Status = "ERROR", LinkedAccounts = new List<string>() };
        }
    }

    public async Task<OneKoreResponse> SyncOneKoreDataAsync(OneKoreRequest request, CancellationToken ct = default)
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
                account_ids = request.AccountIds,
                operation_type = request.OperationType,
                operation = "sync_data",
                service_type = "ONEKORE"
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

            var response = await httpClient.PostAsync($"{fabricEndpoint}/onekore/data/sync", content, ct);
            
            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync(ct);
                var data = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(responseContent);
                _logger.LogInformation("OneKore data sync completed for KoreId {KoreId}", request.KoreId);
                return new OneKoreResponse
                {
                    UnifiedAccountId = data?.ContainsKey("unified_account_id") == true ? data["unified_account_id"]?.ToString() ?? string.Empty : string.Empty,
                    Status = "SYNCED",
                    LinkedAccounts = request.AccountIds
                };
            }
            
            _logger.LogWarning("OneKore data sync returned {StatusCode} for KoreId {KoreId}", response.StatusCode, request.KoreId);
            return new OneKoreResponse { Status = "FAILED", LinkedAccounts = new List<string>() };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "OneKore data sync failed for KoreId {KoreId}", request.KoreId);
            return new OneKoreResponse { Status = "ERROR", LinkedAccounts = new List<string>() };
        }
    }

    public async Task<OneKoreResponse> UnifyAccountsAsync(OneKoreRequest request, CancellationToken ct = default)
    {
        await Task.CompletedTask;
        return default!;
    }

    public async Task<OneKoreResponse> SyncDataAsync(OneKoreRequest request, CancellationToken ct = default)
    {
        await Task.CompletedTask;
        return default!;
    }
}
