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
        // Use Investec API for ZAR domestic transfers (SAMOS endpoint not accessible)
        private const string INVESTEC_ENDPOINT = "https://openapi.investec.com/za/pb/v1/accounts/transfer";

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
                _logger.LogInformation("INVESTEC RTGS: Executing R{Amount} ZAR transfer to {Beneficiary} at {Bank}",
                    request.Amount, request.BeneficiaryName, request.BeneficiaryBank);

                // Use Investec API for ZAR domestic transfers with LICK authentication
                var payload = new
                {
                    transferType = "INTRA_COUNTRY",
                    beneficiaryAccountId = request.CreditAccount,
                    amount = request.Amount.ToString("F2"),
                    myReference = request.TransactionReference,
                    theirReference = request.Reference,
                    beneficiaryName = request.BeneficiaryName,
                    beneficiaryBankId = request.BeneficiarySwift,
                    beneficiaryAccountNumber = request.CreditAccount,
                    ownNotification = "NONE",
                    beneficiaryNotification = "NONE"
                };

                var payloadJson = JsonSerializer.Serialize(payload, new JsonSerializerOptions
                {
                    PropertyNamingPolicy = JsonNamingPolicy.CamelCase
                });

                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
                var nonce = Guid.NewGuid().ToString("N");
                var signerId = "korenet-treasury";

                var signature = _lickSigner.Sign(payloadJson, timestamp);

                // Get Investec API key from configuration or use LICK for auth
                var investecApiKey = _configuration["Investec:ApiKey"] ?? "";
                
                var httpRequest = new HttpRequestMessage(HttpMethod.Post, INVESTEC_ENDPOINT)
                {
                    Content = new StringContent(payloadJson, Encoding.UTF8, "application/json")
                };

                // Add both Investec Bearer auth and LICK authentication
                if (!string.IsNullOrEmpty(investecApiKey))
                {
                    httpRequest.Headers.Add("Authorization", $"Bearer {investecApiKey}");
                }
                httpRequest.Headers.Add("x-lick-ts", timestamp.ToString());
                httpRequest.Headers.Add("x-lick-sig", signature);
                httpRequest.Headers.Add("x-lick-nonce", nonce);
                httpRequest.Headers.Add("x-lick-signer", signerId);
                httpRequest.Headers.Add("x-sentinel-trace", Guid.NewGuid().ToString());

                _logger.LogInformation("INVESTEC RTGS: Sending request to {Endpoint} with LICK authentication", INVESTEC_ENDPOINT);

                var response = await _httpClient.SendAsync(httpRequest);
                var responseContent = await response.Content.ReadAsStringAsync();

                _logger.LogInformation("INVESTEC RTGS: Response status {StatusCode}, body: {Response}",
                    response.StatusCode, responseContent.Length > 500 ? responseContent.Substring(0, 500) : responseContent);

                if (!response.IsSuccessStatusCode)
                {
                    return new SamosSettlementResult
                    {
                        Success = false,
                        ErrorMessage = $"INVESTEC RTGS failed with status {response.StatusCode}: {responseContent}"
                    };
                }

                SamosResponse? samosResponse = null;
                try
                {
                    samosResponse = JsonSerializer.Deserialize<SamosResponse>(responseContent, new JsonSerializerOptions
                    {
                        PropertyNameCaseInsensitive = true
                    });
                }
                catch (JsonException jsonEx)
                {
                    _logger.LogError(jsonEx, "INVESTEC RTGS: Failed to parse response JSON");
                    return new SamosSettlementResult
                    {
                        Success = false,
                        ErrorMessage = $"INVESTEC returned 200 but response was not valid JSON: {responseContent.Substring(0, Math.Min(200, responseContent.Length))}"
                    };
                }

                // CRITICAL: Do NOT generate fake references - if no real TransactionId, treat as failure
                if (samosResponse == null || string.IsNullOrWhiteSpace(samosResponse.TransactionId))
                {
                    _logger.LogError("INVESTEC RTGS: Response missing TransactionId - treating as failure. Response: {Response}", 
                        responseContent.Length > 500 ? responseContent.Substring(0, 500) : responseContent);
                    return new SamosSettlementResult
                    {
                        Success = false,
                        ErrorMessage = $"INVESTEC returned 200 but no TransactionId in response - cannot confirm settlement"
                    };
                }

                return new SamosSettlementResult
                {
                    Success = true,
                    SamosReference = samosResponse.TransactionId,
                    SettlementStatus = samosResponse.Status ?? "PENDING_CONFIRMATION",
                    SettlementTimestamp = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "INVESTEC RTGS: Transfer failed");
                return new SamosSettlementResult
                {
                    Success = false,
                    ErrorMessage = $"INVESTEC RTGS exception: {ex.Message}"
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
}
