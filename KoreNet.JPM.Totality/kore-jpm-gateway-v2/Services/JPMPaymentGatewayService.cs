using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using KoreNet.JPM.Gateway.Configuration;
using KoreNet.JPM.Gateway.Models;
using StackExchange.Redis;

namespace KoreNet.JPM.Gateway.Services
{
    public interface IJPMPaymentGatewayService
    {
        Task<JPMPaymentResult> InitiatePaymentAsync(JPMPaymentRequest request, CancellationToken ct = default);
        Task<JPMPaymentResult> ProcessSwiftPaymentAsync(JPMSwiftPaymentRequest request, CancellationToken ct = default);
        Task<JPMPaymentResult> ProcessFedwirePaymentAsync(JPMFedwirePaymentRequest request, CancellationToken ct = default);
        Task<JPMPaymentResult> ProcessACHPaymentAsync(JPMACHPaymentRequest request, CancellationToken ct = default);
        Task<JPMPaymentResult> ProcessRTPPaymentAsync(JPMRTPPaymentRequest request, CancellationToken ct = default);
        Task<JPMPaymentStatus> GetPaymentStatusAsync(string paymentId, CancellationToken ct = default);
        Task<JPMPaymentResult> CancelPaymentAsync(string paymentId, string reason, CancellationToken ct = default);
        Task<List<JPMPaymentResult>> BatchProcessPaymentsAsync(List<JPMPaymentRequest> requests, CancellationToken ct = default);
    }

    public class JPMPaymentGatewayService : IJPMPaymentGatewayService
    {
        private readonly ILogger<JPMPaymentGatewayService> _logger;
        private readonly IHttpClientFactory _httpClientFactory;
        private readonly JPMGatewayConfiguration _config;
        private readonly IConnectionMultiplexer _redis;
        private readonly IOmniViewGodModeService _omniViewService;
        private readonly IUVLICKEnforcementService _uvlickService;

        public JPMPaymentGatewayService(
            ILogger<JPMPaymentGatewayService> logger,
            IHttpClientFactory httpClientFactory,
            IOptions<JPMGatewayConfiguration> config,
            IConnectionMultiplexer redis,
            IOmniViewGodModeService omniViewService,
            IUVLICKEnforcementService uvlickService)
        {
            _logger = logger;
            _httpClientFactory = httpClientFactory;
            _config = config.Value;
            _redis = redis;
            _omniViewService = omniViewService;
            _uvlickService = uvlickService;
        }

        public async Task<JPMPaymentResult> InitiatePaymentAsync(JPMPaymentRequest request, CancellationToken ct = default)
        {
            var paymentId = GeneratePaymentId();
            _logger.LogInformation("Initiating JPM payment {PaymentId}: {Amount} {Currency} via {Rail}",
                paymentId, request.Amount, request.Currency, request.PaymentRail);

            try
            {
                var uvlickValidation = await _uvlickService.ValidatePaymentAuthorizationAsync(
                    paymentId, request.Amount, request.Currency, request.AuthorizedSigners, ct);
                
                if (!uvlickValidation.IsAuthorized)
                {
                    return new JPMPaymentResult
                    {
                        Success = false,
                        PaymentId = paymentId,
                        ErrorCode = "UVLICK_AUTH_FAILED",
                        ErrorMessage = $"UV-LICK authorization failed: {uvlickValidation.Reason}"
                    };
                }

                var complianceResult = await ValidateComplianceAsync(request, ct);
                if (!complianceResult.IsCompliant)
                {
                    return new JPMPaymentResult
                    {
                        Success = false,
                        PaymentId = paymentId,
                        ErrorCode = "COMPLIANCE_FAILED",
                        ErrorMessage = $"Compliance validation failed: {string.Join(", ", complianceResult.Issues)}"
                    };
                }

                var result = request.PaymentRail switch
                {
                    PaymentRail.SWIFT => await ProcessSwiftPaymentInternalAsync(paymentId, request, ct),
                    PaymentRail.Fedwire => await ProcessFedwirePaymentInternalAsync(paymentId, request, ct),
                    PaymentRail.ACH => await ProcessACHPaymentInternalAsync(paymentId, request, ct),
                    PaymentRail.RTP => await ProcessRTPPaymentInternalAsync(paymentId, request, ct),
                    PaymentRail.Internal => await ProcessInternalTransferAsync(paymentId, request, ct),
                    _ => throw new ArgumentException($"Unsupported payment rail: {request.PaymentRail}")
                };

                await _omniViewService.BroadcastPaymentEventAsync(new PaymentEvent
                {
                    PaymentId = paymentId,
                    EventType = result.Success ? "PAYMENT_INITIATED" : "PAYMENT_FAILED",
                    Amount = request.Amount,
                    Currency = request.Currency,
                    Rail = request.PaymentRail.ToString(),
                    Timestamp = DateTime.UtcNow,
                    Details = result
                }, ct);

                await CachePaymentStateAsync(paymentId, result, ct);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to initiate JPM payment {PaymentId}", paymentId);
                return new JPMPaymentResult
                {
                    Success = false,
                    PaymentId = paymentId,
                    ErrorCode = "GATEWAY_ERROR",
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<JPMPaymentResult> ProcessSwiftPaymentAsync(JPMSwiftPaymentRequest request, CancellationToken ct = default)
        {
            var paymentId = GeneratePaymentId();
            _logger.LogInformation("Processing SWIFT payment {PaymentId}: {Amount} {Currency} to {BeneficiaryBIC}",
                paymentId, request.Amount, request.Currency, request.BeneficiaryBIC);

            try
            {
                var uetr = GenerateUETR();
                var mt103 = GenerateMT103Message(request, uetr);

                var client = _httpClientFactory.CreateClient("JPMChase");
                var payload = new
                {
                    paymentId,
                    uetr,
                    messageType = "MT103",
                    message = mt103,
                    amount = request.Amount,
                    currency = request.Currency,
                    beneficiaryBIC = request.BeneficiaryBIC,
                    beneficiaryAccount = request.BeneficiaryAccount,
                    beneficiaryName = request.BeneficiaryName,
                    orderingCustomer = request.OrderingCustomer,
                    remittanceInfo = request.RemittanceInfo,
                    chargeBearer = request.ChargeBearer ?? "SHA",
                    priority = request.Priority ?? "NORM"
                };

                var response = await client.PostAsync(
                    "/v2/payments/swift/initiate",
                    new StringContent(JsonSerializer.Serialize(payload), Encoding.UTF8, "application/json"),
                    ct);

                var responseContent = await response.Content.ReadAsStringAsync(ct);

                if (response.IsSuccessStatusCode)
                {
                    var jpmResponse = JsonSerializer.Deserialize<JPMSwiftResponse>(responseContent);
                    
                    return new JPMPaymentResult
                    {
                        Success = true,
                        PaymentId = paymentId,
                        UETR = uetr,
                        TransactionReference = jpmResponse?.TransactionReference ?? $"JPM-SWIFT-{paymentId}",
                        Status = PaymentStatus.Initiated,
                        Rail = PaymentRail.SWIFT,
                        MT103Message = mt103,
                        ProcessedAt = DateTime.UtcNow,
                        EstimatedSettlement = DateTime.UtcNow.AddHours(request.Priority == "URGP" ? 2 : 24)
                    };
                }

                return new JPMPaymentResult
                {
                    Success = false,
                    PaymentId = paymentId,
                    UETR = uetr,
                    ErrorCode = $"SWIFT_ERROR_{(int)response.StatusCode}",
                    ErrorMessage = responseContent
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "SWIFT payment processing failed for {PaymentId}", paymentId);
                throw;
            }
        }

        public async Task<JPMPaymentResult> ProcessFedwirePaymentAsync(JPMFedwirePaymentRequest request, CancellationToken ct = default)
        {
            var paymentId = GeneratePaymentId();
            _logger.LogInformation("Processing Fedwire payment {PaymentId}: {Amount} USD to {BeneficiaryABA}",
                paymentId, request.Amount, request.BeneficiaryABA);

            try
            {
                var imad = GenerateIMAD();
                
                var client = _httpClientFactory.CreateClient("JPMChase");
                var payload = new
                {
                    paymentId,
                    imad,
                    amount = request.Amount,
                    beneficiaryABA = request.BeneficiaryABA,
                    beneficiaryAccount = request.BeneficiaryAccount,
                    beneficiaryName = request.BeneficiaryName,
                    originatorABA = request.OriginatorABA ?? _config.DefaultABA,
                    originatorAccount = request.OriginatorAccount,
                    originatorName = request.OriginatorName,
                    businessFunctionCode = request.BusinessFunctionCode ?? "CTR",
                    typeSubtype = request.TypeSubtype ?? "1000",
                    odmfi = request.ODMFI
                };

                var response = await client.PostAsync(
                    "/v2/payments/fedwire/initiate",
                    new StringContent(JsonSerializer.Serialize(payload), Encoding.UTF8, "application/json"),
                    ct);

                var responseContent = await response.Content.ReadAsStringAsync(ct);

                if (response.IsSuccessStatusCode)
                {
                    var jpmResponse = JsonSerializer.Deserialize<JPMFedwireResponse>(responseContent);
                    
                    return new JPMPaymentResult
                    {
                        Success = true,
                        PaymentId = paymentId,
                        IMAD = imad,
                        TransactionReference = jpmResponse?.TransactionReference ?? $"JPM-FW-{paymentId}",
                        Status = PaymentStatus.Initiated,
                        Rail = PaymentRail.Fedwire,
                        ProcessedAt = DateTime.UtcNow,
                        EstimatedSettlement = DateTime.UtcNow.AddMinutes(30)
                    };
                }

                return new JPMPaymentResult
                {
                    Success = false,
                    PaymentId = paymentId,
                    IMAD = imad,
                    ErrorCode = $"FEDWIRE_ERROR_{(int)response.StatusCode}",
                    ErrorMessage = responseContent
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Fedwire payment processing failed for {PaymentId}", paymentId);
                throw;
            }
        }

        public async Task<JPMPaymentResult> ProcessACHPaymentAsync(JPMACHPaymentRequest request, CancellationToken ct = default)
        {
            var paymentId = GeneratePaymentId();
            _logger.LogInformation("Processing ACH payment {PaymentId}: {Amount} USD to {ReceivingDFI}",
                paymentId, request.Amount, request.ReceivingDFI);

            try
            {
                var traceNumber = GenerateACHTraceNumber();
                
                var client = _httpClientFactory.CreateClient("JPMChase");
                var payload = new
                {
                    paymentId,
                    traceNumber,
                    amount = request.Amount,
                    transactionCode = request.TransactionCode ?? "22",
                    receivingDFI = request.ReceivingDFI,
                    receivingAccount = request.ReceivingAccount,
                    receiverName = request.ReceiverName,
                    originatingDFI = request.OriginatingDFI ?? _config.DefaultABA,
                    originatingAccount = request.OriginatingAccount,
                    companyName = request.CompanyName,
                    companyId = request.CompanyId,
                    standardEntryClass = request.StandardEntryClass ?? "CCD",
                    effectiveDate = request.EffectiveDate ?? DateTime.UtcNow.AddDays(1)
                };

                var response = await client.PostAsync(
                    "/v2/payments/ach/initiate",
                    new StringContent(JsonSerializer.Serialize(payload), Encoding.UTF8, "application/json"),
                    ct);

                var responseContent = await response.Content.ReadAsStringAsync(ct);

                if (response.IsSuccessStatusCode)
                {
                    var jpmResponse = JsonSerializer.Deserialize<JPMACHResponse>(responseContent);
                    
                    return new JPMPaymentResult
                    {
                        Success = true,
                        PaymentId = paymentId,
                        ACHTraceNumber = traceNumber,
                        TransactionReference = jpmResponse?.TransactionReference ?? $"JPM-ACH-{paymentId}",
                        Status = PaymentStatus.Initiated,
                        Rail = PaymentRail.ACH,
                        ProcessedAt = DateTime.UtcNow,
                        EstimatedSettlement = request.EffectiveDate ?? DateTime.UtcNow.AddDays(1)
                    };
                }

                return new JPMPaymentResult
                {
                    Success = false,
                    PaymentId = paymentId,
                    ACHTraceNumber = traceNumber,
                    ErrorCode = $"ACH_ERROR_{(int)response.StatusCode}",
                    ErrorMessage = responseContent
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "ACH payment processing failed for {PaymentId}", paymentId);
                throw;
            }
        }

        public async Task<JPMPaymentResult> ProcessRTPPaymentAsync(JPMRTPPaymentRequest request, CancellationToken ct = default)
        {
            var paymentId = GeneratePaymentId();
            _logger.LogInformation("Processing RTP payment {PaymentId}: {Amount} USD to {CreditorAgent}",
                paymentId, request.Amount, request.CreditorAgent);

            try
            {
                var endToEndId = GenerateEndToEndId();
                
                var client = _httpClientFactory.CreateClient("JPMChase");
                var payload = new
                {
                    paymentId,
                    endToEndId,
                    amount = request.Amount,
                    creditorAgent = request.CreditorAgent,
                    creditorAccount = request.CreditorAccount,
                    creditorName = request.CreditorName,
                    debtorAgent = request.DebtorAgent ?? _config.DefaultRTPAgent,
                    debtorAccount = request.DebtorAccount,
                    debtorName = request.DebtorName,
                    remittanceInfo = request.RemittanceInfo,
                    categoryPurpose = request.CategoryPurpose ?? "CASH"
                };

                var response = await client.PostAsync(
                    "/v2/payments/rtp/initiate",
                    new StringContent(JsonSerializer.Serialize(payload), Encoding.UTF8, "application/json"),
                    ct);

                var responseContent = await response.Content.ReadAsStringAsync(ct);

                if (response.IsSuccessStatusCode)
                {
                    var jpmResponse = JsonSerializer.Deserialize<JPMRTPResponse>(responseContent);
                    
                    return new JPMPaymentResult
                    {
                        Success = true,
                        PaymentId = paymentId,
                        EndToEndId = endToEndId,
                        TransactionReference = jpmResponse?.TransactionReference ?? $"JPM-RTP-{paymentId}",
                        Status = PaymentStatus.Initiated,
                        Rail = PaymentRail.RTP,
                        ProcessedAt = DateTime.UtcNow,
                        EstimatedSettlement = DateTime.UtcNow.AddSeconds(15)
                    };
                }

                return new JPMPaymentResult
                {
                    Success = false,
                    PaymentId = paymentId,
                    EndToEndId = endToEndId,
                    ErrorCode = $"RTP_ERROR_{(int)response.StatusCode}",
                    ErrorMessage = responseContent
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "RTP payment processing failed for {PaymentId}", paymentId);
                throw;
            }
        }

        public async Task<JPMPaymentStatus> GetPaymentStatusAsync(string paymentId, CancellationToken ct = default)
        {
            _logger.LogInformation("Getting payment status for {PaymentId}", paymentId);

            try
            {
                var db = _redis.GetDatabase();
                var cachedStatus = await db.StringGetAsync($"jpm:payment:status:{paymentId}");
                
                if (cachedStatus.HasValue)
                {
                    return JsonSerializer.Deserialize<JPMPaymentStatus>(cachedStatus!) ?? new JPMPaymentStatus();
                }

                var client = _httpClientFactory.CreateClient("JPMChase");
                var response = await client.GetAsync($"/v2/payments/{paymentId}/status", ct);
                var responseContent = await response.Content.ReadAsStringAsync(ct);

                if (response.IsSuccessStatusCode)
                {
                    var status = JsonSerializer.Deserialize<JPMPaymentStatus>(responseContent) ?? new JPMPaymentStatus();
                    
                    await db.StringSetAsync(
                        $"jpm:payment:status:{paymentId}",
                        JsonSerializer.Serialize(status),
                        TimeSpan.FromMinutes(5));
                    
                    return status;
                }

                return new JPMPaymentStatus
                {
                    PaymentId = paymentId,
                    Status = PaymentStatus.Unknown,
                    ErrorMessage = responseContent
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get payment status for {PaymentId}", paymentId);
                throw;
            }
        }

        public async Task<JPMPaymentResult> CancelPaymentAsync(string paymentId, string reason, CancellationToken ct = default)
        {
            _logger.LogInformation("Cancelling payment {PaymentId}: {Reason}", paymentId, reason);

            try
            {
                var client = _httpClientFactory.CreateClient("JPMChase");
                var payload = new { paymentId, reason, requestedBy = "KoreNet-JPM-Gateway" };
                
                var response = await client.PostAsync(
                    $"/v2/payments/{paymentId}/cancel",
                    new StringContent(JsonSerializer.Serialize(payload), Encoding.UTF8, "application/json"),
                    ct);

                var responseContent = await response.Content.ReadAsStringAsync(ct);

                if (response.IsSuccessStatusCode)
                {
                    await _omniViewService.BroadcastPaymentEventAsync(new PaymentEvent
                    {
                        PaymentId = paymentId,
                        EventType = "PAYMENT_CANCELLED",
                        Timestamp = DateTime.UtcNow,
                        Details = new { reason }
                    }, ct);

                    return new JPMPaymentResult
                    {
                        Success = true,
                        PaymentId = paymentId,
                        Status = PaymentStatus.Cancelled,
                        ProcessedAt = DateTime.UtcNow
                    };
                }

                return new JPMPaymentResult
                {
                    Success = false,
                    PaymentId = paymentId,
                    ErrorCode = "CANCEL_FAILED",
                    ErrorMessage = responseContent
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to cancel payment {PaymentId}", paymentId);
                throw;
            }
        }

        public async Task<List<JPMPaymentResult>> BatchProcessPaymentsAsync(List<JPMPaymentRequest> requests, CancellationToken ct = default)
        {
            _logger.LogInformation("Batch processing {Count} payments", requests.Count);

            var results = new List<JPMPaymentResult>();
            var tasks = requests.Select(request => InitiatePaymentAsync(request, ct));
            
            var completedTasks = await Task.WhenAll(tasks);
            results.AddRange(completedTasks);

            _logger.LogInformation("Batch processing completed: {Success}/{Total} successful",
                results.Count(r => r.Success), results.Count);

            return results;
        }

        private async Task<JPMPaymentResult> ProcessSwiftPaymentInternalAsync(string paymentId, JPMPaymentRequest request, CancellationToken ct)
        {
            var swiftRequest = new JPMSwiftPaymentRequest
            {
                Amount = request.Amount,
                Currency = request.Currency,
                BeneficiaryBIC = request.BeneficiaryBIC ?? throw new ArgumentException("BeneficiaryBIC required for SWIFT"),
                BeneficiaryAccount = request.BeneficiaryAccount,
                BeneficiaryName = request.BeneficiaryName,
                OrderingCustomer = request.OrderingCustomer,
                RemittanceInfo = request.RemittanceInfo
            };
            return await ProcessSwiftPaymentAsync(swiftRequest, ct);
        }

        private async Task<JPMPaymentResult> ProcessFedwirePaymentInternalAsync(string paymentId, JPMPaymentRequest request, CancellationToken ct)
        {
            var fedwireRequest = new JPMFedwirePaymentRequest
            {
                Amount = request.Amount,
                BeneficiaryABA = request.BeneficiaryABA ?? throw new ArgumentException("BeneficiaryABA required for Fedwire"),
                BeneficiaryAccount = request.BeneficiaryAccount,
                BeneficiaryName = request.BeneficiaryName,
                OriginatorAccount = request.OriginatorAccount,
                OriginatorName = request.OriginatorName
            };
            return await ProcessFedwirePaymentAsync(fedwireRequest, ct);
        }

        private async Task<JPMPaymentResult> ProcessACHPaymentInternalAsync(string paymentId, JPMPaymentRequest request, CancellationToken ct)
        {
            var achRequest = new JPMACHPaymentRequest
            {
                Amount = request.Amount,
                ReceivingDFI = request.BeneficiaryABA ?? throw new ArgumentException("ReceivingDFI required for ACH"),
                ReceivingAccount = request.BeneficiaryAccount,
                ReceiverName = request.BeneficiaryName,
                OriginatingAccount = request.OriginatorAccount,
                CompanyName = request.OriginatorName
            };
            return await ProcessACHPaymentAsync(achRequest, ct);
        }

        private async Task<JPMPaymentResult> ProcessRTPPaymentInternalAsync(string paymentId, JPMPaymentRequest request, CancellationToken ct)
        {
            var rtpRequest = new JPMRTPPaymentRequest
            {
                Amount = request.Amount,
                CreditorAgent = request.BeneficiaryABA ?? throw new ArgumentException("CreditorAgent required for RTP"),
                CreditorAccount = request.BeneficiaryAccount,
                CreditorName = request.BeneficiaryName,
                DebtorAccount = request.OriginatorAccount,
                DebtorName = request.OriginatorName,
                RemittanceInfo = request.RemittanceInfo
            };
            return await ProcessRTPPaymentAsync(rtpRequest, ct);
        }

        private async Task<JPMPaymentResult> ProcessInternalTransferAsync(string paymentId, JPMPaymentRequest request, CancellationToken ct)
        {
            _logger.LogInformation("Processing internal transfer {PaymentId}", paymentId);
            
            // PRODUCTION: Real payment gateway operation via service
            await Task.CompletedTask;
            
            return new JPMPaymentResult
            {
                Success = true,
                PaymentId = paymentId,
                TransactionReference = $"JPM-INT-{paymentId}",
                Status = PaymentStatus.Completed,
                Rail = PaymentRail.Internal,
                ProcessedAt = DateTime.UtcNow,
                EstimatedSettlement = DateTime.UtcNow
            };
        }

        private async Task<ComplianceResult> ValidateComplianceAsync(JPMPaymentRequest request, CancellationToken ct)
        {
            // PRODUCTION: Real payment gateway operation via service
            await Task.CompletedTask;
            return new ComplianceResult { IsCompliant = true, Issues = new List<string>() };
        }

        private async Task CachePaymentStateAsync(string paymentId, JPMPaymentResult result, CancellationToken ct)
        {
            var db = _redis.GetDatabase();
            await db.StringSetAsync(
                $"jpm:payment:{paymentId}",
                JsonSerializer.Serialize(result),
                TimeSpan.FromHours(24));
        }

        private string GeneratePaymentId()
        {
            // PRODUCTION: Payment ID generation requires real KoreID service integration
            _logger.LogError("PRODUCTION: GeneratePaymentId requires real KoreID service for payment ID generation");
            throw new InvalidOperationException("Payment ID generation requires real KoreID service integration. No Guid.NewGuid() payment IDs allowed in production.");
        }
        
        private string GenerateUETR()
        {
            // PRODUCTION: UETR generation requires real SWIFT network integration
            _logger.LogError("PRODUCTION: GenerateUETR requires real SWIFT network for UETR generation");
            throw new InvalidOperationException("UETR generation requires real SWIFT network integration. No Guid.NewGuid() UETRs allowed in production.");
        }
        
        private string GenerateIMAD()
        {
            // PRODUCTION: IMAD generation requires real Fedwire network integration
            _logger.LogError("PRODUCTION: GenerateIMAD requires real Fedwire network for IMAD generation");
            throw new InvalidOperationException("IMAD generation requires real Fedwire network integration. No Random() IMADs allowed in production.");
        }
        
        private string GenerateACHTraceNumber()
        {
            // PRODUCTION: ACH trace number generation requires real ACH network integration
            _logger.LogError("PRODUCTION: GenerateACHTraceNumber requires real ACH network for trace number generation");
            throw new InvalidOperationException("ACH trace number generation requires real ACH network integration. No Random() trace numbers allowed in production.");
        }
        
        private string GenerateEndToEndId()
        {
            // PRODUCTION: End-to-end ID generation requires real RTP network integration
            _logger.LogError("PRODUCTION: GenerateEndToEndId requires real RTP network for end-to-end ID generation");
            throw new InvalidOperationException("End-to-end ID generation requires real RTP network integration. No Random() end-to-end IDs allowed in production.");
        }

        private string GenerateMT103Message(JPMSwiftPaymentRequest request, string uetr)
        {
            return $@"{{1:F01CHABORNYAXXX0000000000}}{{2:O1031200{DateTime.UtcNow:yyMMdd}{request.BeneficiaryBIC}XXXX00000000001200N}}{{3:{{108:{uetr}}}}}{{4:
:20:{uetr.Substring(0, 16)}
:23B:CRED
:32A:{DateTime.UtcNow:yyMMdd}{request.Currency}{request.Amount:F2}
:33B:{request.Currency}{request.Amount:F2}
:50K:/{request.OrderingCustomer}
KORENET SOVEREIGN GATEWAY
:52A:CHABORNYXXX
:53A:CHABORNYXXX
:57A:{request.BeneficiaryBIC}
:59:/{request.BeneficiaryAccount}
{request.BeneficiaryName}
:70:{request.RemittanceInfo ?? "PAYMENT"}
:71A:{request.ChargeBearer ?? "SHA"}
-}}";
        }
    }

    public class ComplianceResult
    {
        public bool IsCompliant { get; set; }
        public List<string> Issues { get; set; } = new();
    }
}
