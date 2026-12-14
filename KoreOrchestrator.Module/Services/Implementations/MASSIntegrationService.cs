using KoreOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreOrchestrator.Module.Services.Implementations;

public class MASSIntegrationService : FabricIntegrationBase, IMASSIntegrationService
{
    public MASSIntegrationService(
        IConfiguration configuration,
        ILogger<MASSIntegrationService> logger)
        : base(
            "MASS",
            configuration["Fabric:GrpcEndpoint"] ?? "https://fabric.korenet.cloud:443",
            configuration["ServiceBus:Endpoint"] ?? "korenet-servicebus-premium.servicebus.windows.net",
            configuration["AzureRedis:ConnectionString"] ?? configuration["Redis:ConnectionString"],
            logger)
    {
    }

    public async Task<MASSResponse> ExecuteMASSWorkflowAsync(MASSRequest request, CancellationToken ct = default)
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
                workflow_type = request.WorkflowType,
                persona_type = request.PersonaType,
                workflow_data = request.WorkflowData,
                operation = "execute_workflow",
                service_type = "MASS"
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

            var response = await httpClient.PostAsync($"{fabricEndpoint}/mass/workflow/execute", content, ct);
            
            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync(ct);
                var data = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(responseContent);
                _logger.LogInformation("MASS workflow executed for KoreId {KoreId}", request.KoreId);
                return new MASSResponse
                {
                    WorkflowId = data?.ContainsKey("workflow_id") == true ? data["workflow_id"]?.ToString() ?? string.Empty : string.Empty,
                    Status = "EXECUTED",
                    PersonaValid = true,
                    Results = new Dictionary<string, object>()
                };
            }
            
            _logger.LogWarning("MASS workflow execution returned {StatusCode} for KoreId {KoreId}", response.StatusCode, request.KoreId);
            return new MASSResponse { Status = "FAILED", PersonaValid = false, Results = new Dictionary<string, object>() };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "MASS workflow execution failed for KoreId {KoreId}", request.KoreId);
            return new MASSResponse { Status = "ERROR", PersonaValid = false, Results = new Dictionary<string, object>() };
        }
    }

    public async Task<MASSResponse> ValidateMASSPersonaAsync(MASSRequest request, CancellationToken ct = default)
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
                workflow_type = request.WorkflowType,
                persona_type = request.PersonaType,
                workflow_data = request.WorkflowData,
                operation = "validate_persona",
                service_type = "MASS"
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

            var response = await httpClient.PostAsync($"{fabricEndpoint}/mass/persona/validate", content, ct);
            
            if (response.IsSuccessStatusCode)
            {
                var responseContent = await response.Content.ReadAsStringAsync(ct);
                var data = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, object>>(responseContent);
                _logger.LogInformation("MASS persona validation completed for KoreId {KoreId}", request.KoreId);
                return new MASSResponse
                {
                    WorkflowId = data?.ContainsKey("workflow_id") == true ? data["workflow_id"]?.ToString() ?? string.Empty : string.Empty,
                    Status = "VALIDATED",
                    PersonaValid = true,
                    Results = new Dictionary<string, object>()
                };
            }
            
            _logger.LogWarning("MASS persona validation returned {StatusCode} for KoreId {KoreId}", response.StatusCode, request.KoreId);
            return new MASSResponse { Status = "FAILED", PersonaValid = false, Results = new Dictionary<string, object>() };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "MASS persona validation failed for KoreId {KoreId}", request.KoreId);
            return new MASSResponse { Status = "ERROR", PersonaValid = false, Results = new Dictionary<string, object>() };
        }
    }
}
