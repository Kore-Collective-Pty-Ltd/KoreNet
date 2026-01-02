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
    public interface IUniversalPaymentProcessorService
    {
        Task<PaymentProcessorResult> ProcessPaymentAsync(string processorName, PaymentProcessorRequest request);
        Task<PaymentProcessorRefundResult> ProcessRefundAsync(string processorName, string transactionId, decimal amount);
        Task<PaymentProcessorHealthResult> CheckProcessorHealthAsync(string processorName);
    }

    public class UniversalPaymentProcessorService : IUniversalPaymentProcessorService
    {
        private readonly HttpClient _httpClient;
        private readonly IConfiguration _configuration;
        private readonly ILogger<UniversalPaymentProcessorService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly ILickSigner _lickSigner;

        private readonly Dictionary<string, string> _supportedProcessors = new()
        {
            { "Stripe", "PaymentProcessors:Stripe" },
            { "PayPal", "PaymentProcessors:PayPal" },
            { "Square", "PaymentProcessors:Square" },
            { "Adyen", "PaymentProcessors:Adyen" },
            { "Checkout", "PaymentProcessors:Checkout" }
        };

        public UniversalPaymentProcessorService(
            IHttpClientFactory httpClientFactory,
            IConfiguration configuration,
            ILogger<UniversalPaymentProcessorService> logger,
            IAuditTrail auditTrail,
            ILickSigner lickSigner)
        {
            _httpClient = httpClientFactory.CreateClient();
            _configuration = configuration;
            _logger = logger;
            _auditTrail = auditTrail;
            _lickSigner = lickSigner;
        }

        public async Task<PaymentProcessorResult> ProcessPaymentAsync(string processorName, PaymentProcessorRequest request)
        {
            // PRODUCTION: ID generation requires real KoreID service integration
            _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
            throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
            
            try
            {
                if (!_supportedProcessors.ContainsKey(processorName))
                {
                    throw new ArgumentException($"Unsupported payment processor: {processorName}");
                }

                var configPath = _supportedProcessors[processorName];
                var baseUrl = _configuration[$"{configPath}:BaseUrl"];
                var apiKey = _configuration[$"{configPath}:ApiKey"];
                var apiSecret = _configuration[$"{configPath}:ApiSecret"];
                var enabled = _configuration.GetValue<bool>($"{configPath}:Enabled", true);

                if (!enabled)
                {
                    throw new InvalidOperationException($"{processorName} integration is disabled");
                }

                _logger.LogInformation("Processing payment via {ProcessorName}: {Amount} {Currency}",
                    processorName, request.Amount, request.Currency);

                var paymentPayload = new
                {
                    amount = request.Amount,
                    currency = request.Currency,
                    payment_method = request.PaymentMethod,
                    customer_id = request.CustomerId,
                    description = request.Description,
                    operation_id = operationId,
                    initiated_by = "KORENET_UNIVERSAL_LICK",
                    timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds()
                };

                var jsonPayload = JsonSerializer.Serialize(paymentPayload);
                var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var signature = _lickSigner.Sign(jsonPayload, ts);
                // PRODUCTION: ID generation requires real KoreID service integration
                _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
                throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

                var httpRequest = new HttpRequestMessage(HttpMethod.Post, $"{baseUrl}/v1/payments");
                httpRequest.Headers.Add("x-lick-ts", ts.ToString());
                httpRequest.Headers.Add("x-lick-sig", signature);
                httpRequest.Headers.Add("x-sentinel-trace", traceId);
                httpRequest.Headers.Add("Authorization", $"Bearer {apiKey}");
                httpRequest.Content = new StringContent(jsonPayload, Encoding.UTF8, "application/json");

                var response = await _httpClient.SendAsync(httpRequest);
                var responseContent = await response.Content.ReadAsStringAsync();

                await _auditTrail.LogAsync($"{processorName}_payment_processed", new
                {
                    processor = processorName,
                    operation_id = operationId,
                    amount = request.Amount,
                    currency = request.Currency,
                    customer_id = request.CustomerId,
                    status_code = response.StatusCode,
                    lick_authenticated = true
                });

                if (response.IsSuccessStatusCode)
                {
                    var result = JsonSerializer.Deserialize<JsonElement>(responseContent);
                    var paymentId = result.TryGetProperty("id", out var id) 
                        ? id.GetString() 
                        : result.TryGetProperty("payment_id", out var pId) 
                            ? pId.GetString() 
                            : operationId;

                    var status = result.TryGetProperty("status", out var st) 
                        ? st.GetString() 
                        : "completed";

                    _logger.LogInformation("{ProcessorName} payment successful: {PaymentId}", processorName, paymentId);

                    return new PaymentProcessorResult
                    {
                        Success = true,
                        ProcessorName = processorName,
                        PaymentId = paymentId,
                        OperationId = operationId,
                        Amount = request.Amount,
                        Currency = request.Currency,
                        Status = status,
                        Message = $"Payment processed successfully via {processorName}",
                        LickAuthenticated = true,
                        TraceId = traceId
                    };
                }
                else
                {
                    _logger.LogError("{ProcessorName} payment failed: {StatusCode} - {Response}", 
                        processorName, response.StatusCode, responseContent);

                    return new PaymentProcessorResult
                    {
                        Success = false,
                        ProcessorName = processorName,
                        OperationId = operationId,
                        Message = $"{processorName} payment failed: {response.StatusCode}",
                        Error = responseContent,
                        LickAuthenticated = true,
                        TraceId = traceId
                    };
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing {ProcessorName} payment: {OperationId}", processorName, operationId);

                await _auditTrail.LogAsync($"{processorName}_payment_error", new
                {
                    processor = processorName,
                    operation_id = operationId,
                    error = ex.Message,
                    stack_trace = ex.StackTrace
                });

                return new PaymentProcessorResult
                {
                    Success = false,
                    ProcessorName = processorName,
                    OperationId = operationId,
                    Message = $"{processorName} payment failed",
                    Error = ex.Message,
                    LickAuthenticated = false
                };
            }
        }

        public async Task<PaymentProcessorRefundResult> ProcessRefundAsync(string processorName, string transactionId, decimal amount)
        {
            // PRODUCTION: ID generation requires real KoreID service integration
            _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
            throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
            
            try
            {
                if (!_supportedProcessors.ContainsKey(processorName))
                {
                    throw new ArgumentException($"Unsupported payment processor: {processorName}");
                }

                var configPath = _supportedProcessors[processorName];
                var baseUrl = _configuration[$"{configPath}:BaseUrl"];
                var apiKey = _configuration[$"{configPath}:ApiKey"];
                var enabled = _configuration.GetValue<bool>($"{configPath}:Enabled", true);

                if (!enabled)
                {
                    throw new InvalidOperationException($"{processorName} integration is disabled");
                }

                _logger.LogInformation("Processing refund via {ProcessorName}: {Amount} for transaction {TransactionId}",
                    processorName, amount, transactionId);

                var refundPayload = new
                {
                    transaction_id = transactionId,
                    amount = amount,
                    operation_id = operationId,
                    initiated_by = "KORENET_UNIVERSAL_LICK",
                    timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds()
                };

                var jsonPayload = JsonSerializer.Serialize(refundPayload);
                var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var signature = _lickSigner.Sign(jsonPayload, ts);
                // PRODUCTION: ID generation requires real KoreID service integration
                _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
                throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

                var httpRequest = new HttpRequestMessage(HttpMethod.Post, $"{baseUrl}/v1/refunds");
                httpRequest.Headers.Add("x-lick-ts", ts.ToString());
                httpRequest.Headers.Add("x-lick-sig", signature);
                httpRequest.Headers.Add("x-sentinel-trace", traceId);
                httpRequest.Headers.Add("Authorization", $"Bearer {apiKey}");
                httpRequest.Content = new StringContent(jsonPayload, Encoding.UTF8, "application/json");

                var response = await _httpClient.SendAsync(httpRequest);
                var responseContent = await response.Content.ReadAsStringAsync();

                if (response.IsSuccessStatusCode)
                {
                    var result = JsonSerializer.Deserialize<JsonElement>(responseContent);
                    var refundId = result.TryGetProperty("refund_id", out var rId) 
                        ? rId.GetString() 
                        : operationId;

                    return new PaymentProcessorRefundResult
                    {
                        Success = true,
                        ProcessorName = processorName,
                        RefundId = refundId,
                        OperationId = operationId,
                        Amount = amount,
                        Message = $"Refund processed successfully via {processorName}",
                        LickAuthenticated = true,
                        TraceId = traceId
                    };
                }
                else
                {
                    return new PaymentProcessorRefundResult
                    {
                        Success = false,
                        ProcessorName = processorName,
                        OperationId = operationId,
                        Error = $"Refund failed: {response.StatusCode}",
                        LickAuthenticated = true,
                        TraceId = traceId
                    };
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing {ProcessorName} refund: {OperationId}", processorName, operationId);

                return new PaymentProcessorRefundResult
                {
                    Success = false,
                    ProcessorName = processorName,
                    OperationId = operationId,
                    Error = ex.Message,
                    LickAuthenticated = false
                };
            }
        }

        public async Task<PaymentProcessorHealthResult> CheckProcessorHealthAsync(string processorName)
        {
            try
            {
                if (!_supportedProcessors.ContainsKey(processorName))
                {
                    throw new ArgumentException($"Unsupported payment processor: {processorName}");
                }

                var configPath = _supportedProcessors[processorName];
                var baseUrl = _configuration[$"{configPath}:BaseUrl"];
                var apiKey = _configuration[$"{configPath}:ApiKey"];
                var enabled = _configuration.GetValue<bool>($"{configPath}:Enabled", true);

                if (!enabled)
                {
                    return new PaymentProcessorHealthResult
                    {
                        ProcessorName = processorName,
                        IsHealthy = false,
                        Message = $"{processorName} integration is disabled",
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

                return new PaymentProcessorHealthResult
                {
                    ProcessorName = processorName,
                    IsHealthy = response.IsSuccessStatusCode,
                    StatusCode = (int)response.StatusCode,
                    Message = response.IsSuccessStatusCode 
                        ? $"{processorName} is healthy" 
                        : $"{processorName} health check failed",
                    Enabled = enabled,
                    LickAuthenticated = true,
                    TraceId = traceId
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error checking {ProcessorName} health", processorName);

                return new PaymentProcessorHealthResult
                {
                    ProcessorName = processorName,
                    IsHealthy = false,
                    Message = $"Health check error: {ex.Message}",
                    Enabled = false,
                    LickAuthenticated = false
                };
            }
        }
    }

    public class PaymentProcessorRequest
    {
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string PaymentMethod { get; set; } = string.Empty;
        public string CustomerId { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
    }

    public class PaymentProcessorResult
    {
        public bool Success { get; set; }
        public string ProcessorName { get; set; } = string.Empty;
        public string PaymentId { get; set; } = string.Empty;
        public string OperationId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
        public bool LickAuthenticated { get; set; }
        public string TraceId { get; set; } = string.Empty;
    }

    public class PaymentProcessorRefundResult
    {
        public bool Success { get; set; }
        public string ProcessorName { get; set; } = string.Empty;
        public string RefundId { get; set; } = string.Empty;
        public string OperationId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Message { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
        public bool LickAuthenticated { get; set; }
        public string TraceId { get; set; } = string.Empty;
    }

    public class PaymentProcessorHealthResult
    {
        public string ProcessorName { get; set; } = string.Empty;
        public bool IsHealthy { get; set; }
        public int StatusCode { get; set; }
        public string Message { get; set; } = string.Empty;
        public bool Enabled { get; set; }
        public bool LickAuthenticated { get; set; }
        public string TraceId { get; set; } = string.Empty;
    }
}
