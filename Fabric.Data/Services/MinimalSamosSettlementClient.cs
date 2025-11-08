using System;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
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
        private readonly IUniversalLickService _lickService;
        private readonly HttpClient _httpClient;
        private const string SAMOS_ENDPOINT = "https://api.resbank.co.za/samos/rtgs/withdrawal";

        public MinimalSamosSettlementClient(
            ILogger<MinimalSamosSettlementClient> logger,
            IUniversalLickService lickService,
            HttpClient httpClient)
        {
            _logger = logger;
            _lickService = lickService;
            _httpClient = httpClient;
        }

        public async Task<SamosSettlementResult> ExecuteSamosTransferAsync(SamosTransferRequest request)
        {
            try
            {
                _logger.LogInformation("SAMOS RTGS: Executing R{Amount} ZAR transfer to {Beneficiary} at {Bank}",
                    request.Amount, request.BeneficiaryName, request.BeneficiaryBank);

                var payload = new
                {
                    transactionReference = request.TransactionReference,
                    amount = request.Amount,
                    currency = request.Currency,
                    debitAccount = request.DebitAccount,
                    creditAccount = request.CreditAccount,
                    beneficiaryName = request.BeneficiaryName,
                    beneficiaryBank = request.BeneficiaryBank,
                    beneficiarySwift = request.BeneficiarySwift,
                    settlementType = "RTGS",
                    priority = "URGENT",
                    valueDate = DateTime.UtcNow.ToString("yyyy-MM-dd"),
                    reference = request.Reference
                };

                var payloadJson = JsonSerializer.Serialize(payload, new JsonSerializerOptions
                {
                    PropertyNamingPolicy = JsonNamingPolicy.CamelCase
                });

                var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
                var nonce = Guid.NewGuid().ToString("N");
                var signerId = "korenet-treasury";

                var lickHeaders = await _lickService.GenerateLickHeadersAsync(payloadJson, timestamp, nonce, signerId);

                var httpRequest = new HttpRequestMessage(HttpMethod.Post, SAMOS_ENDPOINT)
                {
                    Content = new StringContent(payloadJson, Encoding.UTF8, "application/json")
                };

                httpRequest.Headers.Add("x-lick-ts", timestamp);
                httpRequest.Headers.Add("x-lick-sig", lickHeaders.Signature);
                httpRequest.Headers.Add("x-lick-nonce", nonce);
                httpRequest.Headers.Add("x-lick-signer", signerId);
                httpRequest.Headers.Add("x-sentinel-trace", Guid.NewGuid().ToString());

                _logger.LogInformation("SAMOS RTGS: Sending request to {Endpoint} with LICK authentication", SAMOS_ENDPOINT);

                var response = await _httpClient.SendAsync(httpRequest);
                var responseContent = await response.Content.ReadAsStringAsync();

                _logger.LogInformation("SAMOS RTGS: Response status {StatusCode}, body: {Response}",
                    response.StatusCode, responseContent.Length > 500 ? responseContent.Substring(0, 500) : responseContent);

                if (!response.IsSuccessStatusCode)
                {
                    return new SamosSettlementResult
                    {
                        Success = false,
                        ErrorMessage = $"SAMOS RTGS failed with status {response.StatusCode}: {responseContent}"
                    };
                }

                var samosResponse = JsonSerializer.Deserialize<SamosResponse>(responseContent, new JsonSerializerOptions
                {
                    PropertyNameCaseInsensitive = true
                });

                return new SamosSettlementResult
                {
                    Success = true,
                    SamosReference = samosResponse?.TransactionId ?? $"SAMOS-{Guid.NewGuid():N}",
                    SettlementStatus = samosResponse?.Status ?? "COMPLETED",
                    SettlementTimestamp = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "SAMOS RTGS: Transfer failed");
                return new SamosSettlementResult
                {
                    Success = false,
                    ErrorMessage = $"SAMOS RTGS exception: {ex.Message}"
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
