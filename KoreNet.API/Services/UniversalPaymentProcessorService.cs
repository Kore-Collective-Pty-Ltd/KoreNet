using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Security;
using global::Common.Fabric.Services;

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
        private readonly ISTP1LayerService _stp1Service;
        private readonly IIPFSIALayerService _ipfsIaService;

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
            ILickSigner lickSigner,
            ISTP1LayerService stp1Service = null,
            IIPFSIALayerService ipfsIaService = null)
        {
            _httpClient = httpClientFactory.CreateClient();
            _configuration = configuration;
            _logger = logger;
            _auditTrail = auditTrail;
            _lickSigner = lickSigner;
            _stp1Service = stp1Service;
            _ipfsIaService = ipfsIaService;
        }

        public async Task<PaymentProcessorResult> ProcessPaymentAsync(string processorName, PaymentProcessorRequest request)
        {
            var traceId = $"TRACE-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            var operationId = $"OP-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            
            try
            {
                if (!_supportedProcessors.ContainsKey(processorName))
                {
                    throw new ArgumentException($"Unsupported payment processor: {processorName}");
                }

                _logger.LogInformation("Processing payment via {ProcessorName} with STP/1 and IPFS/IA layers: {Amount} {Currency}",
                    processorName, request.Amount, request.Currency);

                // STP/1 Layer Processing - Straight-Through Processing
                STP1ProcessingResult stp1Result = null;
                if (_stp1Service != null)
                {
                    var stp1Request = new STP1PaymentRequest
                    {
                        PaymentId = operationId,
                        Amount = request.Amount,
                        Currency = request.Currency,
                        SourceAccount = "KORENET-PROCESSOR-ACCOUNT",
                        DestinationAccount = request.CustomerId,
                        Channel = processorName,
                        InitiatorId = "UNIVERSAL-PROCESSOR"
                    };

                    stp1Result = await _stp1Service.ProcessPaymentAsync(stp1Request);
                    _logger.LogInformation("STP/1 Processing completed for {ProcessorName} payment {OperationId}: {Status}", 
                        processorName, operationId, stp1Result.Status);

                    if (!stp1Result.Success)
                    {
                        return new PaymentProcessorResult
                        {
                            Success = false,
                            ProcessorName = processorName,
                            OperationId = operationId,
                            Message = $"STP/1 Processing failed: {stp1Result.ErrorMessage}",
                            Error = stp1Result.ErrorMessage,
                            LickAuthenticated = false,
                            TraceId = traceId,
                            STP1Id = stp1Result.STP1Id,
                            STP1Status = stp1Result.Status
                        };
                    }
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

                var paymentPayload = new
                {
                    amount = request.Amount,
                    currency = request.Currency,
                    payment_method = request.PaymentMethod,
                    customer_id = request.CustomerId,
                    description = request.Description,
                    operation_id = operationId,
                    initiated_by = "KORENET_UNIVERSAL_LICK",
                    timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds(),
                    stp1_id = stp1Result?.STP1Id
                };

                var jsonPayload = JsonSerializer.Serialize(paymentPayload);
                var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var signature = _lickSigner.Sign(jsonPayload, ts);

                var httpRequest = new HttpRequestMessage(HttpMethod.Post, $"{baseUrl}/v1/payments");
                httpRequest.Headers.Add("x-lick-ts", ts.ToString());
                httpRequest.Headers.Add("x-lick-sig", signature);
                httpRequest.Headers.Add("x-sentinel-trace", traceId);
                httpRequest.Headers.Add("Authorization", $"Bearer {apiKey}");
                httpRequest.Content = new StringContent(jsonPayload, Encoding.UTF8, "application/json");

                var response = await _httpClient.SendAsync(httpRequest);
                var responseContent = await response.Content.ReadAsStringAsync();

                // IPFS/IA Layer Processing - Immutable Archive (after successful payment)
                IPFSArchiveResult ipfsResult = null;
                IPFSComplianceProof ipfsComplianceProof = null;
                if (_ipfsIaService != null && response.IsSuccessStatusCode)
                {
                    var archiveRequest = new IPFSArchiveRequest
                    {
                        PaymentId = operationId,
                        DocumentType = "PROCESSOR_PAYMENT_RECORD",
                        Content = JsonSerializer.Serialize(new
                        {
                            operationId = operationId,
                            processorName = processorName,
                            amount = request.Amount,
                            currency = request.Currency,
                            customerId = request.CustomerId,
                            stp1Id = stp1Result?.STP1Id,
                            responseContent = responseContent,
                            processedAt = DateTime.UtcNow
                        }),
                        MimeType = "application/json",
                        Metadata = new Dictionary<string, object>
                        {
                            ["processor"] = processorName,
                            ["stp1_id"] = stp1Result?.STP1Id ?? "N/A",
                            ["trace_id"] = traceId
                        }
                    };

                    ipfsResult = await _ipfsIaService.ArchivePaymentDocumentAsync(archiveRequest);
                    _logger.LogInformation("IPFS/IA Archive completed for {ProcessorName} payment {OperationId}: CID={IPFSCid}", 
                        processorName, operationId, ipfsResult.IPFSCid);

                    ipfsComplianceProof = await _ipfsIaService.GenerateComplianceProofAsync(operationId);
                    _logger.LogInformation("IPFS/IA Compliance proof generated for {ProcessorName} payment {OperationId}: {ProofId}", 
                        processorName, operationId, ipfsComplianceProof.ProofId);
                }

                await _auditTrail.LogAsync($"{processorName}_payment_processed", new
                {
                    processor = processorName,
                    operation_id = operationId,
                    amount = request.Amount,
                    currency = request.Currency,
                    customer_id = request.CustomerId,
                    status_code = response.StatusCode,
                    lick_authenticated = true,
                    stp1_id = stp1Result?.STP1Id,
                    stp1_status = stp1Result?.Status,
                    ipfs_cid = ipfsResult?.IPFSCid,
                    ipfs_archive_id = ipfsResult?.ArchiveId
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

                    _logger.LogInformation("{ProcessorName} payment successful with STP/1 and IPFS/IA: {PaymentId}", processorName, paymentId);

                    return new PaymentProcessorResult
                    {
                        Success = true,
                        ProcessorName = processorName,
                        PaymentId = paymentId,
                        OperationId = operationId,
                        Amount = request.Amount,
                        Currency = request.Currency,
                        Status = status,
                        Message = $"Payment processed successfully via {processorName} with STP/1 and IPFS/IA layers",
                        LickAuthenticated = true,
                        TraceId = traceId,
                        STP1Id = stp1Result?.STP1Id,
                        STP1Status = stp1Result?.Status,
                        STP1CertificateHash = stp1Result?.CertificateHash,
                        IPFSCid = ipfsResult?.IPFSCid,
                        IPFSArchiveId = ipfsResult?.ArchiveId,
                        IPFSBlockchainAnchor = ipfsResult?.BlockchainAnchor,
                        IPFSComplianceProofId = ipfsComplianceProof?.ProofId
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
                        TraceId = traceId,
                        STP1Id = stp1Result?.STP1Id,
                        STP1Status = stp1Result?.Status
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
            var traceId = $"TRACE-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            var operationId = $"OP-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            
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
            var traceId = $"TRACE-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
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

        // STP/1 Layer Properties
        public string STP1Id { get; set; } = string.Empty;
        public string STP1Status { get; set; } = string.Empty;
        public string STP1CertificateHash { get; set; } = string.Empty;

        // IPFS/IA Layer Properties
        public string IPFSCid { get; set; } = string.Empty;
        public string IPFSArchiveId { get; set; } = string.Empty;
        public string IPFSBlockchainAnchor { get; set; } = string.Empty;
        public string IPFSComplianceProofId { get; set; } = string.Empty;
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
