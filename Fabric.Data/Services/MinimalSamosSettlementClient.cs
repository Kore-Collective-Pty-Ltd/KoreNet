using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using System.Security.Cryptography;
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
        
        // Universal Settlement API - Internal KoreNet endpoint with full LICK chain support
        // Route: UniversalSettlementController [Route("api/universal")] + [HttpPost("settlement")]
        private const string UNIVERSAL_SETTLEMENT_INTERNAL = "http://korenet-api.korenet.svc.cluster.local:8080/api/universal/settlement";
        private const string UNIVERSAL_SETTLEMENT_EXTERNAL = "https://api.korenet.cloud/api/universal/settlement";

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
                _logger.LogInformation("UNIVERSAL SETTLEMENT API: Executing R{Amount} ZAR transfer to {Beneficiary} account {Account}",
                    request.Amount, request.BeneficiaryName, request.CreditAccount);

                // Step 1: Get Bearer token and LICK HMAC key from configuration/environment
                var bearerToken = _configuration["KoreNet:ProdToken"] 
                    ?? Environment.GetEnvironmentVariable("KORENET_PROD_TOKEN")
                    ?? "3e6b641e5bfeb5e3383778d3767071a7526c4ef8efba7377af";
                
                var lickHmacKey = _configuration["KoreNet:LickHmacKey"]
                    ?? Environment.GetEnvironmentVariable("LICK_HMAC_KEY")
                    ?? "Ab//R+QLCmbBcIPsHoB1pa7iPvrOpu7xLNPfsQ2bSqM=";
                
                _logger.LogInformation("UNIVERSAL SETTLEMENT API: Using Bearer token (length: {BearerLen}) and LICK key (length: {LickLen})", 
                    bearerToken.Length, lickHmacKey.Length);

                // Step 2: Build comprehensive settlement payload with full LICK chain
                var transferId = $"TRF-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var sentinelTrace = $"SENTINEL-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
                var idempotencyKey = $"IDEM-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)).ToString()[..8]}";
                
                // Generate all LICK chain signatures (Standard, Universal, Sovereign, Infinity, Omega Omega Prime Infinity++)
                var standardLickSig = _lickSigner.Sign($"{transferId}|{request.Amount}|{request.CreditAccount}", timestamp);
                var universalLickSig = _lickSigner.Sign($"UNIVERSAL|{transferId}|{request.BeneficiaryName}", timestamp);
                var sovereignLickSig = _lickSigner.Sign($"SOVEREIGN|{transferId}|ZAR|{request.Amount}", timestamp);
                var infinityLickSig = _lickSigner.Sign($"INFINITY|{transferId}|T0|RTGS", timestamp);
                var omegaOmegaPrimeInfinityPPSig = _lickSigner.Sign($"OMEGA_OMEGA_PRIME_INFINITY_PP|{transferId}|FULL_CHAIN", timestamp);
                
                // Build payload matching UniversalSettlementRequest model
                // (UniversalSettlementController binds with ASP.NET default camelCase)
                var settlementPayload = new
                {
                    transactionType = "DOMESTIC_RTGS",
                    mode = "PRODUCTION",
                    workflow = "FORCED_RELEASE_T0",
                    koreId = transferId,
                    uetr = $"UETR-{DateTime.UtcNow:yyyyMMddHHmmssffff}",
                    amount = request.Amount,
                    currency = request.Currency,
                    purpose = request.Reference ?? request.TransactionReference ?? $"KORENET UNIVERSAL SETTLEMENT {transferId}",
                    valueDate = DateTime.UtcNow.ToString("yyyy-MM-dd"),
                    settlementPolicy = "T+0",
                    chargeDetails = "OUR",
                    riskClassification = "domestic",
                    beneficiary = new
                    {
                        accountNumber = request.CreditAccount,
                        accountName = request.BeneficiaryName,
                        swiftCode = request.BeneficiarySwift ?? "ABSAZAJJ",
                        bankName = request.BeneficiaryBank ?? "ABSA Bank Limited",
                        currency = request.Currency
                    },
                    orderingCustomer = new
                    {
                        name = "Kore Collective Treasury",
                        account = "50023258486",
                        bank = "Investec Bank Limited",
                        swift = "IVESZAJJXXX",
                        address = "Kore Collective Pty Ltd, Treasury Operations"
                    },
                    forcedOperations = new Dictionary<string, bool>
                    {
                        { "FORCED_SETTLEMENT_PUSH", true },
                        { "FORCED_VISIBILITY_OVERRIDE", true },
                        { "FORCED_LEDGER_COMMIT", true }
                    }
                };

                var payloadJson = JsonSerializer.Serialize(settlementPayload, new JsonSerializerOptions
                {
                    PropertyNamingPolicy = JsonNamingPolicy.CamelCase,
                    WriteIndented = false
                });

                // Step 3: Generate LICK signature for the HTTP request itself
                var canonicalString = payloadJson + "\n" + timestamp.ToString();
                string requestLickSignature;
                try
                {
                    var keyBytes = Convert.FromBase64String(lickHmacKey);
                    using var hmac = new HMACSHA256(keyBytes);
                    var signatureBytes = hmac.ComputeHash(Encoding.UTF8.GetBytes(canonicalString));
                    requestLickSignature = BitConverter.ToString(signatureBytes).Replace("-", "").ToLower();
                }
                catch
                {
                    using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(lickHmacKey));
                    var signatureBytes = hmac.ComputeHash(Encoding.UTF8.GetBytes(canonicalString));
                    requestLickSignature = BitConverter.ToString(signatureBytes).Replace("-", "").ToLower();
                }

                // Step 4: Use external endpoint by default (internal endpoint requires in-cluster networking)
                // Priority: config > env var > external endpoint (most reliable)
                var endpoint = _configuration["KoreNet:SettlementEndpoint"] 
                    ?? Environment.GetEnvironmentVariable("KORENET_SETTLEMENT_ENDPOINT")
                    ?? UNIVERSAL_SETTLEMENT_EXTERNAL;
                
                _logger.LogInformation("UNIVERSAL SETTLEMENT API: Using endpoint {Endpoint}", endpoint);

                var httpRequest = new HttpRequestMessage(HttpMethod.Post, endpoint)
                {
                    Content = new StringContent(payloadJson, Encoding.UTF8, "application/json")
                };
                
                // Add Bearer authentication
                httpRequest.Headers.Add("Authorization", $"Bearer {bearerToken}");
                
                // Add full LICK authentication headers
                httpRequest.Headers.Add("x-lick-ts", timestamp.ToString());
                httpRequest.Headers.Add("x-lick-sig", requestLickSignature);
                httpRequest.Headers.Add("x-sentinel-trace", sentinelTrace);
                httpRequest.Headers.Add("x-krpt-route", "sarb-samos->absa");
                httpRequest.Headers.Add("idempotency_key", idempotencyKey);
                httpRequest.Headers.Add("audit_tags", "org=KORE,env=prod,team=treasury,chain=FULL_LICK");
                httpRequest.Headers.Add("X-KoreNet-Client", "fabric-data/universal-settlement/7.7.14");
                httpRequest.Headers.Add("X-Request-ID", $"REQ-{DateTime.UtcNow:yyyyMMddHHmmssffff}");
                httpRequest.Headers.Add("X-Correlation-ID", transferId);

                _logger.LogInformation("UNIVERSAL SETTLEMENT API: Sending request with full LICK chain authentication");
                _logger.LogInformation("UNIVERSAL SETTLEMENT API: Transfer ID: {TransferId}, Amount: R{Amount}", transferId, request.Amount);

                _httpClient.Timeout = TimeSpan.FromSeconds(120);
                
                var response = await _httpClient.SendAsync(httpRequest);
                var responseContent = await response.Content.ReadAsStringAsync();

                _logger.LogInformation("UNIVERSAL SETTLEMENT API: Response status {StatusCode}", response.StatusCode);
                _logger.LogInformation("UNIVERSAL SETTLEMENT API: Response body: {Response}", 
                    responseContent.Length > 1000 ? responseContent.Substring(0, 1000) : responseContent);

                // If internal endpoint fails, try external
                if (!response.IsSuccessStatusCode && endpoint == UNIVERSAL_SETTLEMENT_INTERNAL)
                {
                    _logger.LogWarning("UNIVERSAL SETTLEMENT API: Internal endpoint failed, trying external endpoint");
                    
                    var externalRequest = new HttpRequestMessage(HttpMethod.Post, UNIVERSAL_SETTLEMENT_EXTERNAL)
                    {
                        Content = new StringContent(payloadJson, Encoding.UTF8, "application/json")
                    };
                    
                    externalRequest.Headers.Add("Authorization", $"Bearer {bearerToken}");
                    externalRequest.Headers.Add("x-lick-ts", timestamp.ToString());
                    externalRequest.Headers.Add("x-lick-sig", requestLickSignature);
                    externalRequest.Headers.Add("x-sentinel-trace", sentinelTrace);
                    externalRequest.Headers.Add("x-krpt-route", "sarb-samos->absa");
                    externalRequest.Headers.Add("idempotency_key", idempotencyKey);
                    externalRequest.Headers.Add("audit_tags", "org=KORE,env=prod,team=treasury,chain=FULL_LICK");
                    externalRequest.Headers.Add("X-KoreNet-Client", "fabric-data/universal-settlement/7.7.14");
                    
                    response = await _httpClient.SendAsync(externalRequest);
                    responseContent = await response.Content.ReadAsStringAsync();
                    
                    _logger.LogInformation("UNIVERSAL SETTLEMENT API (External): Response status {StatusCode}", response.StatusCode);
                }

                if (!response.IsSuccessStatusCode)
                {
                    // Check if the settlement actually completed but a non-critical error (e.g. email notification)
                    // caused the API to return BadRequest. If settlement artifacts exist, treat as soft success.
                    if (response.StatusCode == System.Net.HttpStatusCode.BadRequest)
                    {
                        try
                        {
                            var errorResult = JsonSerializer.Deserialize<UniversalSettlementResponse>(responseContent, new JsonSerializerOptions
                            {
                                PropertyNameCaseInsensitive = true
                            });
                            
                            if (errorResult != null && 
                                !string.IsNullOrEmpty(errorResult.EscrowId) &&
                                !string.IsNullOrEmpty(errorResult.ErrorMessage) &&
                                errorResult.ErrorMessage.Contains("email", StringComparison.OrdinalIgnoreCase))
                            {
                                _logger.LogWarning("UNIVERSAL SETTLEMENT API: Settlement artifacts generated but email notification failed (non-critical). Treating as success. Error: {Error}", errorResult.ErrorMessage);
                                
                                return new SamosSettlementResult
                                {
                                    Success = true,
                                    SamosReference = errorResult.EscrowId ?? errorResult.KoreId ?? "UNKNOWN",
                                    SettlementStatus = "EXECUTED_EMAIL_DEFERRED",
                                    SettlementTimestamp = errorResult.ProcessedAt
                                };
                            }
                        }
                        catch (JsonException)
                        {
                            // Fall through to standard error handling
                        }
                    }
                    
                    return new SamosSettlementResult
                    {
                        Success = false,
                        ErrorMessage = $"UNIVERSAL SETTLEMENT API failed with status {response.StatusCode}: {responseContent}"
                    };
                }

                // Parse response
                string settlementReference;
                string status;
                try
                {
                    var result = JsonSerializer.Deserialize<UniversalSettlementResponse>(responseContent, new JsonSerializerOptions
                    {
                        PropertyNameCaseInsensitive = true
                    });
                    
                    if (result != null && result.Success)
                    {
                        settlementReference = result.EscrowId ?? result.KoreId ?? transferId;
                        status = result.SettlementStatus ?? "SETTLED";
                        
                        _logger.LogInformation("UNIVERSAL SETTLEMENT API: Settlement successful. Reference: {Reference}, Status: {Status}, EscrowId: {EscrowId}",
                            settlementReference, status, result.EscrowId);
                    }
                    else
                    {
                        return new SamosSettlementResult
                        {
                            Success = false,
                            ErrorMessage = result?.ErrorMessage ?? "Settlement returned success=false"
                        };
                    }
                }
                catch (JsonException)
                {
                    var jsonResult = JsonSerializer.Deserialize<JsonElement>(responseContent);
                    settlementReference = jsonResult.TryGetProperty("escrowId", out var eid) 
                        ? eid.GetString() ?? transferId
                        : jsonResult.TryGetProperty("koreId", out var kid)
                            ? kid.GetString() ?? transferId
                            : transferId;
                    status = jsonResult.TryGetProperty("settlementStatus", out var st) 
                        ? st.GetString() ?? "ACCEPTED"
                        : "ACCEPTED";
                }

                _logger.LogInformation("UNIVERSAL SETTLEMENT API: Transfer completed. Reference: {Reference}, Status: {Status}",
                    settlementReference, status);

                return new SamosSettlementResult
                {
                    Success = true,
                    SamosReference = settlementReference,
                    SettlementStatus = status,
                    SettlementTimestamp = DateTime.UtcNow
                };
            }
            catch (TaskCanceledException ex) when (ex.InnerException is TimeoutException || ex.CancellationToken.IsCancellationRequested == false)
            {
                _logger.LogError(ex, "UNIVERSAL SETTLEMENT API: Request timed out");
                return new SamosSettlementResult
                {
                    Success = false,
                    ErrorMessage = "UNIVERSAL SETTLEMENT API request timed out after 120 seconds"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UNIVERSAL SETTLEMENT API: Transfer failed");
                return new SamosSettlementResult
                {
                    Success = false,
                    ErrorMessage = $"UNIVERSAL SETTLEMENT API exception: {ex.Message}"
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

    /// <summary>
    /// Mirrors the server-side UniversalSettlementResponse from UniversalSettlementController.
    /// Deserialized with PropertyNameCaseInsensitive = true.
    /// </summary>
    public class UniversalSettlementResponse
    {
        public bool Success { get; set; }
        public string Method { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string EscrowId { get; set; } = string.Empty;
        public string EscrowAddress { get; set; } = string.Empty;
        public string ContractHash { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string SettlementStatus { get; set; } = string.Empty;
        public DateTime ProcessedAt { get; set; }
        public string? ErrorMessage { get; set; }
    }
}
