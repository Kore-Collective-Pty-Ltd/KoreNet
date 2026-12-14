using KoreOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreOrchestrator.Module.Services.Implementations;

public class KESFIntegrationService : FabricIntegrationBase, IKESFIntegrationService
{
    public KESFIntegrationService(
        IConfiguration configuration,
        ILogger<KESFIntegrationService> logger)
        : base(
            "KESF",
            configuration["Fabric:GrpcEndpoint"] ?? "https://fabric.korenet.cloud:443",
            configuration["ServiceBus:Endpoint"] ?? "korenet-servicebus-premium.servicebus.windows.net",
            configuration["AzureRedis:ConnectionString"] ?? configuration["Redis:ConnectionString"],
            logger)
    {
    }

    public async Task<KESFResponse> ProcessKESFTransactionAsync(KESFRequest request, CancellationToken ct = default)
    {
        try
        {
            using var httpClient = new System.Net.Http.HttpClient();
            var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/fabric";
            var payload = new { correlation_id = request.CorrelationId, transaction_id = request.TransactionId, transaction_type = request.TransactionType, transaction_data = request.TransactionData, operation = "process_transaction", service_type = "KESF" };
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
            var response = await httpClient.PostAsync($"{fabricEndpoint}/kesf/transaction/process", content, ct);
            if (response.IsSuccessStatusCode)
            {
                var data = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(await response.Content.ReadAsStringAsync(ct));
                _logger.LogInformation("KESF transaction processed for TransactionId {TransactionId}", request.TransactionId);
                return new KESFResponse { TransactionId = data?.ContainsKey("transaction_id") == true ? data["transaction_id"]?.ToString() ?? string.Empty : string.Empty, Status = "PROCESSED", ComplianceValid = true, Results = new Dictionary<string, object>() };
            }
            _logger.LogWarning("KESF transaction processing returned {StatusCode}", response.StatusCode);
            return new KESFResponse { Status = "FAILED", ComplianceValid = false, Results = new Dictionary<string, object>() };
        }
        catch (Exception ex) { _logger.LogError(ex, "KESF transaction processing failed"); return new KESFResponse { Status = "ERROR", ComplianceValid = false, Results = new Dictionary<string, object>() }; }
    }

    public async Task<KESFResponse> ValidateKESFComplianceAsync(KESFRequest request, CancellationToken ct = default)
    {
        try
        {
            using var httpClient = new System.Net.Http.HttpClient();
            var fabricEndpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/fabric";
            var payload = new { correlation_id = request.CorrelationId, transaction_id = request.TransactionId, transaction_type = request.TransactionType, transaction_data = request.TransactionData, operation = "validate_compliance", service_type = "KESF" };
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
            var response = await httpClient.PostAsync($"{fabricEndpoint}/kesf/compliance/validate", content, ct);
            if (response.IsSuccessStatusCode)
            {
                var data = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(await response.Content.ReadAsStringAsync(ct));
                _logger.LogInformation("KESF compliance validated for TransactionId {TransactionId}", request.TransactionId);
                return new KESFResponse { TransactionId = data?.ContainsKey("transaction_id") == true ? data["transaction_id"]?.ToString() ?? string.Empty : string.Empty, Status = "VALIDATED", ComplianceValid = true, Results = new Dictionary<string, object>() };
            }
            _logger.LogWarning("KESF compliance validation returned {StatusCode}", response.StatusCode);
            return new KESFResponse { Status = "FAILED", ComplianceValid = false, Results = new Dictionary<string, object>() };
        }
        catch (Exception ex) { _logger.LogError(ex, "KESF compliance validation failed"); return new KESFResponse { Status = "ERROR", ComplianceValid = false, Results = new Dictionary<string, object>() }; }
    }
}
