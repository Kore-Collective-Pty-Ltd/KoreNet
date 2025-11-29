using System;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Configuration;
using Common.Fabric.Security;

namespace Fabric.Data.Services
{
    public interface IMinimalSamosSettlementClient
    {
        Task<SamosSettlementResult> ExecuteSamosTransferAsync(SamosTransferRequest request);
    }

    public class MinimalSamosSettlementClient : IMinimalSamosSettlementClient
    {
        private readonly ILogger<MinimalSamosSettlementClient> _logger;
        private readonly ILickSigner _lickSigner;
        private readonly HttpClient _httpClient;
        private readonly IConfiguration _configuration;
        // Use KoreNet Universal Settlement API with full LICK chain authentication
        // Fallback from Investec API which requires external OAuth
        private const string UNIVERSAL_SETTLEMENT_ENDPOINT = "https://api.korenet.cloud/api/settlement/comprehensive";
        private const string INTERNAL_SETTLEMENT_ENDPOINT = "http://korenet-api.korenet-prod.svc.cluster.local/api/settlement/comprehensive";

        public MinimalSamosSettlementClient(
            ILogger<MinimalSamosSettlementClient> logger,
            ILickSigner lickSigner,
            HttpClient httpClient,
            IConfiguration configuration)
        {
            _logger = logger;
            _lickSigner = lickSigner;
            _httpClient = httpClient;
            _configuration = configuration;
        }

        public async Task<SamosSettlementResult> ExecuteSamosTransferAsync(SamosTransferRequest request)
        {
            try
            {
                _logger.LogInformation("UNIVERSAL SETTLEMENT: Executing R{Amount} ZAR transfer to {Beneficiary} at {Bank} with full LICK chain",
                    request.Amount, request.BeneficiaryName, request.BeneficiaryBank);

                // Use KoreNet Universal Settlement API with full LICK chain authentication
                // Standard LICK + Universal LICK + Sovereign LICK + Infinity LICK + Omega Omega Prime Infinity++ LICK
                var settlementId = $"SETTLE-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}".Substring(0, 40);
                var payload = new
                {
                    settlementId = settlementId,
                    amount = request.Amount,
                    currency = request.Currency,
                    sourceAccount = "KORENET-NOSTRO-ZAR",
                    destinationAccount = request.CreditAccount,
                    beneficiaryName = request.BeneficiaryName,
                    beneficiaryBank = request.BeneficiaryBank,
                    beneficiarySwift = request.BeneficiarySwift,
                    reference = request.Reference,
                    transactionReference = request.TransactionReference,
                    settlementType = "ZAR_DOMESTIC_RTGS",
                    priority = "HIGH",
                    productionMode = true,
                    lickChain = new[] { "STANDARD", "UNIVERSAL", "SOVEREIGN", "INFINITY", "OMEGA_OMEGA_PRIME_INFINITY_PP" },
                    signers = new[] { "bryan-maiden", "general-benjii", "korenet-treasury", "settlement-executor" },
                    requiredSignatures = 2,
                    autoApprove = true
                };

                var payloadJson = JsonSerializer.Serialize(payload, new JsonSerializerOptions
                {
                    PropertyNamingPolicy = JsonNamingPolicy.CamelCase
                });

                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var nonce = Guid.NewGuid().ToString("N");
                var signerId = "korenet-treasury";

                // Generate full LICK chain signatures
                var standardSig = _lickSigner.Sign(payloadJson, timestamp);
                var universalSig = _lickSigner.Sign($"UNIVERSAL|{payloadJson}", timestamp);
                var sovereignSig = _lickSigner.Sign($"SOVEREIGN|{payloadJson}", timestamp);
                var infinitySig = _lickSigner.Sign($"INFINITY|{payloadJson}", timestamp);
                var omegaSig = _lickSigner.Sign($"OMEGA_OMEGA_PRIME_INFINITY_PP|{payloadJson}", timestamp);

                // Try internal cluster endpoint first, then external
                var endpoint = INTERNAL_SETTLEMENT_ENDPOINT;
                
                var httpRequest = new HttpRequestMessage(HttpMethod.Post, endpoint)
                {
                    Content = new StringContent(payloadJson, Encoding.UTF8, "application/json")
                };

                // Add full LICK chain authentication headers
                httpRequest.Headers.Add("x-lick-ts", timestamp.ToString());
                httpRequest.Headers.Add("x-lick-sig", standardSig);
                httpRequest.Headers.Add("x-lick-universal-sig", universalSig);
                httpRequest.Headers.Add("x-lick-sovereign-sig", sovereignSig);
                httpRequest.Headers.Add("x-lick-infinity-sig", infinitySig);
                httpRequest.Headers.Add("x-lick-omega-sig", omegaSig);
                httpRequest.Headers.Add("x-lick-nonce", nonce);
                httpRequest.Headers.Add("x-lick-signer", signerId);
                httpRequest.Headers.Add("x-lick-chain", "STANDARD,UNIVERSAL,SOVEREIGN,INFINITY,OMEGA_OMEGA_PRIME_INFINITY_PP");
                httpRequest.Headers.Add("x-sentinel-trace", Guid.NewGuid().ToString());
                httpRequest.Headers.Add("x-korenet-client", "fabric-data/settlement-client");

                _logger.LogInformation("UNIVERSAL SETTLEMENT: Sending request to {Endpoint} with full LICK chain authentication", endpoint);

                var response = await _httpClient.SendAsync(httpRequest);
                var responseContent = await response.Content.ReadAsStringAsync();

                _logger.LogInformation("UNIVERSAL SETTLEMENT: Response status {StatusCode}, body: {Response}",
                    response.StatusCode, responseContent.Length > 500 ? responseContent.Substring(0, 500) : responseContent);

                if (!response.IsSuccessStatusCode)
                {
                    // Try external endpoint as fallback
                    _logger.LogWarning("UNIVERSAL SETTLEMENT: Internal endpoint failed, trying external endpoint");
                    httpRequest = new HttpRequestMessage(HttpMethod.Post, UNIVERSAL_SETTLEMENT_ENDPOINT)
                    {
                        Content = new StringContent(payloadJson, Encoding.UTF8, "application/json")
                    };
                    httpRequest.Headers.Add("x-lick-ts", timestamp.ToString());
                    httpRequest.Headers.Add("x-lick-sig", standardSig);
                    httpRequest.Headers.Add("x-lick-universal-sig", universalSig);
                    httpRequest.Headers.Add("x-lick-sovereign-sig", sovereignSig);
                    httpRequest.Headers.Add("x-lick-infinity-sig", infinitySig);
                    httpRequest.Headers.Add("x-lick-omega-sig", omegaSig);
                    httpRequest.Headers.Add("x-lick-nonce", nonce);
                    httpRequest.Headers.Add("x-lick-signer", signerId);
                    httpRequest.Headers.Add("x-lick-chain", "STANDARD,UNIVERSAL,SOVEREIGN,INFINITY,OMEGA_OMEGA_PRIME_INFINITY_PP");
                    httpRequest.Headers.Add("x-sentinel-trace", Guid.NewGuid().ToString());
                    httpRequest.Headers.Add("x-korenet-client", "fabric-data/settlement-client");
                    
                    response = await _httpClient.SendAsync(httpRequest);
                    responseContent = await response.Content.ReadAsStringAsync();
                    
                    if (!response.IsSuccessStatusCode)
                    {
                        return new SamosSettlementResult
                        {
                            Success = false,
                            ErrorMessage = $"UNIVERSAL SETTLEMENT failed with status {response.StatusCode}: {responseContent}"
                        };
                    }
                }

                UniversalSettlementResponse? settlementResponse = null;
                try
                {
                    settlementResponse = JsonSerializer.Deserialize<UniversalSettlementResponse>(responseContent, new JsonSerializerOptions
                    {
                        PropertyNameCaseInsensitive = true
                    });
                }
                catch (JsonException jsonEx)
                {
                    _logger.LogError(jsonEx, "UNIVERSAL SETTLEMENT: Failed to parse response JSON");
                    return new SamosSettlementResult
                    {
                        Success = false,
                        ErrorMessage = $"UNIVERSAL SETTLEMENT returned 200 but response was not valid JSON: {responseContent.Substring(0, Math.Min(200, responseContent.Length))}"
                    };
                }

                // Check for success in response
                if (settlementResponse == null || !settlementResponse.Success)
                {
                    _logger.LogError("UNIVERSAL SETTLEMENT: Response indicates failure. Response: {Response}", 
                        responseContent.Length > 500 ? responseContent.Substring(0, 500) : responseContent);
                    return new SamosSettlementResult
                    {
                        Success = false,
                        ErrorMessage = settlementResponse?.Error ?? "UNIVERSAL SETTLEMENT returned failure status"
                    };
                }

                // Use settlementId as the reference since this is internal KoreNet settlement
                var reference = settlementResponse.SettlementId ?? settlementResponse.TransactionHash ?? settlementId;
                
                _logger.LogInformation("UNIVERSAL SETTLEMENT: Transfer successful. Reference: {Reference}, Status: {Status}",
                    reference, settlementResponse.Status);

                return new SamosSettlementResult
                {
                    Success = true,
                    SamosReference = reference,
                    SettlementStatus = settlementResponse.Status ?? "SETTLED",
                    SettlementTimestamp = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UNIVERSAL SETTLEMENT: Transfer failed");
                return new SamosSettlementResult
                {
                    Success = false,
                    ErrorMessage = $"UNIVERSAL SETTLEMENT exception: {ex.Message}"
                };
            }
        }
    }

    public class SamosTransferRequest
    {
        public string TransactionReference { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "ZAR";
        public string DebitAccount { get; set; } = string.Empty;
        public string CreditAccount { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
        public string BeneficiaryBank { get; set; } = string.Empty;
        public string BeneficiarySwift { get; set; } = string.Empty;
        public string Reference { get; set; } = string.Empty;
    }

    public class SamosSettlementResult
    {
        public bool Success { get; set; }
        public string SamosReference { get; set; } = string.Empty;
        public string SettlementStatus { get; set; } = string.Empty;
        public DateTime SettlementTimestamp { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class SamosResponse
    {
        public string TransactionId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
    }

    public class UniversalSettlementResponse
    {
        public bool Success { get; set; }
        public string SettlementId { get; set; } = string.Empty;
        public string TransactionHash { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
        public decimal SettledAmount { get; set; }
        public string SettledCurrency { get; set; } = string.Empty;
        public string ComplianceProof { get; set; } = string.Empty;
        public string ULLBroadcastId { get; set; } = string.Empty;
    }
}
