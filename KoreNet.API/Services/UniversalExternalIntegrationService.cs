using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.Security;

namespace KoreNet.API.Services
{
    public interface IUniversalExternalIntegrationService
    {
        Task<ExternalIntegrationResult> ExecuteOperationAsync(string serviceName, ExternalIntegrationRequest request);
        Task<ExternalIntegrationHealthResult> CheckServiceHealthAsync(string serviceName);
    }

    public class UniversalExternalIntegrationService : IUniversalExternalIntegrationService
    {
        private readonly HttpClient _httpClient;
        private readonly IConfiguration _configuration;
        private readonly ILogger<UniversalExternalIntegrationService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly ILickSigner _lickSigner;

        private readonly Dictionary<string, string> _supportedServices = new()
        {
            { "Sentinel", "ExternalIntegrations:Sentinel" },
            { "SwiftGpi", "ExternalIntegrations:SwiftGpi" },
            { "KoreNow", "ExternalIntegrations:KoreNow" },
            { "ValeLiquidityBridge", "ExternalIntegrations:ValeLiquidityBridge" },
            { "Barclays", "ExternalIntegrations:Barclays" },
            { "ISO20022", "ExternalIntegrations:ISO20022" },
            { "NvidiaFoundry", "ExternalIntegrations:NvidiaFoundry" },
            { "Benjii", "ExternalIntegrations:Benjii" }
        };

        public UniversalExternalIntegrationService(
            IHttpClientFactory httpClientFactory,
            IConfiguration configuration,
            ILogger<UniversalExternalIntegrationService> logger,
            IAuditTrail auditTrail,
            ILickSigner lickSigner)
        {
            _httpClient = httpClientFactory.CreateClient();
            _configuration = configuration;
            _logger = logger;
            _auditTrail = auditTrail;
            _lickSigner = lickSigner;
        }

        public async Task<ExternalIntegrationResult> ExecuteOperationAsync(string serviceName, ExternalIntegrationRequest request)
        {
            // PRODUCTION: ID generation requires real KoreID service integration
            _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
            throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
            
            try
            {
                if (!_supportedServices.ContainsKey(serviceName))
                {
                    throw new ArgumentException($"Unsupported service: {serviceName}");
                }

                var configPath = _supportedServices[serviceName];
                var baseUrl = _configuration[$"{configPath}:BaseUrl"];
                var apiKey = _configuration[$"{configPath}:ApiKey"];
                var apiSecret = _configuration[$"{configPath}:ApiSecret"];
                var enabled = _configuration.GetValue<bool>($"{configPath}:Enabled", true);

                if (!enabled)
                {
                    throw new InvalidOperationException($"{serviceName} integration is disabled");
                }

                _logger.LogInformation("Executing {ServiceName} operation: {OperationType}",
                    serviceName, request.OperationType);

                var operationPayload = new
                {
                    operation_type = request.OperationType,
                    parameters = request.Parameters,
                    operation_id = operationId,
                    initiated_by = "KORENET_UNIVERSAL_LICK",
                    timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds()
                };

                var jsonPayload = JsonSerializer.Serialize(operationPayload);
                var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var signature = _lickSigner.Sign(jsonPayload, ts);
                // PRODUCTION: ID generation requires real KoreID service integration
                _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
                throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

                var endpoint = request.Endpoint ?? "/v1/operations";
                var httpRequest = new HttpRequestMessage(HttpMethod.Post, $"{baseUrl}{endpoint}");
                httpRequest.Headers.Add("x-lick-ts", ts.ToString());
                httpRequest.Headers.Add("x-lick-sig", signature);
                httpRequest.Headers.Add("x-sentinel-trace", traceId);
                httpRequest.Headers.Add("Authorization", $"Bearer {apiKey}");
                httpRequest.Content = new StringContent(jsonPayload, Encoding.UTF8, "application/json");

                var response = await _httpClient.SendAsync(httpRequest);
                var responseContent = await response.Content.ReadAsStringAsync();

                await _auditTrail.LogAsync($"{serviceName}_operation_executed", new
                {
                    service = serviceName,
                    operation_id = operationId,
                    operation_type = request.OperationType,
                    status_code = response.StatusCode,
                    lick_authenticated = true
                });

                if (response.IsSuccessStatusCode)
                {
                    var result = JsonSerializer.Deserialize<JsonElement>(responseContent);
                    var resultId = result.TryGetProperty("id", out var id) 
                        ? id.GetString() 
                        : result.TryGetProperty("operation_id", out var opId) 
                            ? opId.GetString() 
                            : operationId;

                    var status = result.TryGetProperty("status", out var st) 
                        ? st.GetString() 
                        : "completed";

                    _logger.LogInformation("{ServiceName} operation successful: {ResultId}", serviceName, resultId);

                    return new ExternalIntegrationResult
                    {
                        Success = true,
                        ServiceName = serviceName,
                        ResultId = resultId,
                        OperationId = operationId,
                        OperationType = request.OperationType,
                        Status = status,
                        ResponseData = responseContent,
                        Message = $"Operation completed successfully via {serviceName}",
                        LickAuthenticated = true,
                        TraceId = traceId
                    };
                }
                else
                {
                    _logger.LogError("{ServiceName} operation failed: {StatusCode} - {Response}", 
                        serviceName, response.StatusCode, responseContent);

                    return new ExternalIntegrationResult
                    {
                        Success = false,
                        ServiceName = serviceName,
                        OperationId = operationId,
                        OperationType = request.OperationType,
                        Message = $"{serviceName} operation failed: {response.StatusCode}",
                        Error = responseContent,
                        LickAuthenticated = true,
                        TraceId = traceId
                    };
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error executing {ServiceName} operation: {OperationId}", serviceName, operationId);

                await _auditTrail.LogAsync($"{serviceName}_operation_error", new
                {
                    service = serviceName,
                    operation_id = operationId,
                    error = ex.Message,
                    stack_trace = ex.StackTrace
                });

                return new ExternalIntegrationResult
                {
                    Success = false,
                    ServiceName = serviceName,
                    OperationId = operationId,
                    OperationType = request.OperationType,
                    Message = $"{serviceName} operation failed",
                    Error = ex.Message,
                    LickAuthenticated = false
                };
            }
        }

        public async Task<ExternalIntegrationHealthResult> CheckServiceHealthAsync(string serviceName)
        {
            try
            {
                if (!_supportedServices.ContainsKey(serviceName))
                {
                    throw new ArgumentException($"Unsupported service: {serviceName}");
                }

                var configPath = _supportedServices[serviceName];
                var baseUrl = _configuration[$"{configPath}:BaseUrl"];
                var apiKey = _configuration[$"{configPath}:ApiKey"];
                var enabled = _configuration.GetValue<bool>($"{configPath}:Enabled", true);

                if (!enabled)
                {
                    return new ExternalIntegrationHealthResult
                    {
                        ServiceName = serviceName,
                        IsHealthy = false,
                        Message = $"{serviceName} integration is disabled",
                        Enabled = false
                    };
                }

                var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var payload = JsonSerializer.Serialize(new { health_check = true });
                var signature = _lickSigner.Sign(payload, ts);
                // PRODUCTION: ID generation requires real KoreID service integration
                _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
                throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

                var httpRequest = new HttpRequestMessage(HttpMethod.Get, $"{baseUrl}/health");
                httpRequest.Headers.Add("x-lick-ts", ts.ToString());
                httpRequest.Headers.Add("x-lick-sig", signature);
                httpRequest.Headers.Add("x-sentinel-trace", traceId);
                httpRequest.Headers.Add("Authorization", $"Bearer {apiKey}");

                var response = await _httpClient.SendAsync(httpRequest);

                return new ExternalIntegrationHealthResult
                {
                    ServiceName = serviceName,
                    IsHealthy = response.IsSuccessStatusCode,
                    StatusCode = (int)response.StatusCode,
                    Message = response.IsSuccessStatusCode 
                        ? $"{serviceName} is healthy" 
                        : $"{serviceName} health check failed",
                    Enabled = enabled,
                    LickAuthenticated = true,
                    TraceId = traceId
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error checking {ServiceName} health", serviceName);

                return new ExternalIntegrationHealthResult
                {
                    ServiceName = serviceName,
                    IsHealthy = false,
                    Message = $"Health check error: {ex.Message}",
                    Enabled = false,
                    LickAuthenticated = false
                };
            }
        }
    }

    public class ExternalIntegrationRequest
    {
        public string OperationType { get; set; } = string.Empty;
        public Dictionary<string, object> Parameters { get; set; } = new();
        public string Endpoint { get; set; } = string.Empty;
    }

    public class ExternalIntegrationResult
    {
        public bool Success { get; set; }
        public string ServiceName { get; set; } = string.Empty;
        public string ResultId { get; set; } = string.Empty;
        public string OperationId { get; set; } = string.Empty;
        public string OperationType { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string ResponseData { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
        public bool LickAuthenticated { get; set; }
        public string TraceId { get; set; } = string.Empty;
    }

    public class ExternalIntegrationHealthResult
    {
        public string ServiceName { get; set; } = string.Empty;
        public bool IsHealthy { get; set; }
        public int StatusCode { get; set; }
        public string Message { get; set; } = string.Empty;
        public bool Enabled { get; set; }
        public bool LickAuthenticated { get; set; }
        public string TraceId { get; set; } = string.Empty;
    }
}
