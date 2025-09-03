using System.Text;
using System.Text.Json;
using Common.Fabric.Audit;
using KoreNet.API.Models;

namespace KoreNet.API.Services
{
    public interface IWiseBusinessService
    {
        Task<WiseBusinessTransferResult> TransferFromVaultToEuroAccountAsync(WiseBusinessTransferRequest request);
        Task<WiseAccountBalance> GetEuroAccountBalanceAsync();
        Task<WiseTransferQuote> GetTransferQuoteAsync(decimal amount, string sourceCurrency);
        Task<WiseBusinessTransferResult> TransferToBeneficiaryAsync(WiseBeneficiaryRequest req, CancellationToken ct = default);
    }

    public class WiseBusinessService : IWiseBusinessService
    {
        private readonly HttpClient _httpClient;
        private readonly IConfiguration _configuration;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<WiseBusinessService> _logger;
        private readonly string _apiToken;
        private readonly string _profileId;
        private readonly string _euroAccountId;
        private readonly string _baseUrl;

        public WiseBusinessService(
            HttpClient httpClient,
            IConfiguration configuration,
            IAuditTrail auditTrail,
            ILogger<WiseBusinessService> logger)
        {
            _httpClient = httpClient;
            _configuration = configuration;
            _auditTrail = auditTrail;
            _logger = logger;

            _apiToken = _configuration["WiseBusiness:ApiToken"] ?? throw new InvalidOperationException("Wise Business API token not configured");
            _profileId = _configuration["WiseBusiness:ProfileId"] ?? throw new InvalidOperationException("Wise Business Profile ID not configured");
            _euroAccountId = _configuration["WiseBusiness:EuroAccountId"] ?? throw new InvalidOperationException("Wise Business Euro Account ID not configured");
            _baseUrl = _configuration["WiseBusiness:BaseUrl"] ?? "https://api.wise.com";

            _httpClient.DefaultRequestHeaders.Add("Authorization", $"Bearer {_apiToken}");
            _httpClient.DefaultRequestHeaders.Add("User-Agent", "KoreNet-Enterprise/1.0");
        }

        public async Task<WiseBusinessTransferResult> TransferFromVaultToEuroAccountAsync(WiseBusinessTransferRequest request)
        {
            try
            {
                await _auditTrail.LogAsync("WiseBusinessTransferInitiated", new { 
                    vaultId = request.VaultId, 
                    amount = request.Amount, 
                    currency = request.Currency,
                    transactionId = request.TransactionId 
                });

                var quote = await GetTransferQuoteAsync(request.Amount, request.Currency);
                if (!quote.Success)
                {
                    return new WiseBusinessTransferResult 
                    { 
                        Success = false, 
                        Error = $"Failed to get transfer quote: {quote.Error}" 
                    };
                }

                var transferRequest = new
                {
                    targetAccount = _euroAccountId,
                    quoteUuid = quote.QuoteId,
                    details = new
                    {
                        reference = request.Reference,
                        transferPurpose = "VERIFICATION_OF_DEPOSIT",
                        sourceOfFunds = "VERIFICATION_OF_DEPOSIT"
                    }
                };

                var json = JsonSerializer.Serialize(transferRequest);
                var content = new StringContent(json, Encoding.UTF8, "application/json");

                var response = await _httpClient.PostAsync($"{_baseUrl}/v1/transfers", content);
                var responseContent = await response.Content.ReadAsStringAsync();

                if (response.IsSuccessStatusCode)
                {
                    var transferResponse = JsonSerializer.Deserialize<JsonElement>(responseContent);
                    var transferId = transferResponse.GetProperty("id").GetString() ?? "";

                    var fundingResult = await FundTransferAsync(transferId, _profileId);
                    
                    await _auditTrail.LogAsync("WiseBusinessTransferCompleted", new { 
                        transferId = transferId,
                        funded = fundingResult,
                        vaultId = request.VaultId 
                    });

                    return new WiseBusinessTransferResult
                    {
                        Success = true,
                        TransferId = transferId,
                        QuoteId = quote.QuoteId,
                        Status = fundingResult ? "FUNDED" : "CREATED",
                        EuroAccountId = _euroAccountId,
                        Amount = request.Amount,
                        Currency = request.Currency
                    };
                }
                else
                {
                    _logger.LogError("Wise transfer failed: {StatusCode} - {Content}", response.StatusCode, responseContent);
                    return new WiseBusinessTransferResult 
                    { 
                        Success = false, 
                        Error = $"Transfer failed: {response.StatusCode}" 
                    };
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error during Wise business transfer");
                await _auditTrail.LogAsync("WiseBusinessTransferError", new { 
                    error = ex.Message, 
                    vaultId = request.VaultId 
                });
                
                return new WiseBusinessTransferResult 
                { 
                    Success = false, 
                    Error = ex.Message 
                };
            }
        }

        public async Task<WiseAccountBalance> GetEuroAccountBalanceAsync()
        {
            try
            {
                var response = await _httpClient.GetAsync($"{_baseUrl}/v4/profiles/{_profileId}/balances?types=STANDARD");
                var responseContent = await response.Content.ReadAsStringAsync();

                if (response.IsSuccessStatusCode)
                {
                    var balances = JsonSerializer.Deserialize<JsonElement[]>(responseContent);
                    var euroBalance = balances.FirstOrDefault(b => 
                        b.GetProperty("currency").GetString() == "EUR");

                    if (euroBalance.ValueKind != JsonValueKind.Undefined)
                    {
                        var amount = euroBalance.GetProperty("amount").GetProperty("value").GetDecimal();
                        return new WiseAccountBalance
                        {
                            Success = true,
                            Currency = "EUR",
                            Amount = amount,
                            AccountId = _euroAccountId
                        };
                    }
                    else
                    {
                        return new WiseAccountBalance 
                        { 
                            Success = false, 
                            Error = "EUR balance not found" 
                        };
                    }
                }
                else
                {
                    return new WiseAccountBalance 
                    { 
                        Success = false, 
                        Error = $"Failed to get balance: {response.StatusCode}" 
                    };
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting Wise account balance");
                return new WiseAccountBalance 
                { 
                    Success = false, 
                    Error = ex.Message 
                };
            }
        }

        public async Task<WiseTransferQuote> GetTransferQuoteAsync(decimal amount, string sourceCurrency)
        {
            try
            {
                var quoteRequest = new
                {
                    sourceCurrency = sourceCurrency,
                    targetCurrency = "EUR",
                    sourceAmount = amount,
                    profile = _profileId
                };

                var json = JsonSerializer.Serialize(quoteRequest);
                var content = new StringContent(json, Encoding.UTF8, "application/json");

                var response = await _httpClient.PostAsync($"{_baseUrl}/v2/quotes", content);
                var responseContent = await response.Content.ReadAsStringAsync();

                if (response.IsSuccessStatusCode)
                {
                    var quote = JsonSerializer.Deserialize<JsonElement>(responseContent);
                    
                    return new WiseTransferQuote
                    {
                        Success = true,
                        QuoteId = quote.GetProperty("id").GetString() ?? "",
                        Rate = quote.GetProperty("rate").GetDecimal(),
                        Fee = quote.GetProperty("fee").GetDecimal(),
                        SourceAmount = quote.GetProperty("sourceAmount").GetDecimal(),
                        TargetAmount = quote.GetProperty("targetAmount").GetDecimal(),
                        SourceCurrency = quote.GetProperty("sourceCurrency").GetString() ?? "",
                        TargetCurrency = quote.GetProperty("targetCurrency").GetString() ?? ""
                    };
                }
                else
                {
                    return new WiseTransferQuote 
                    { 
                        Success = false, 
                        Error = $"Failed to get quote: {response.StatusCode}" 
                    };
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting Wise transfer quote");
                return new WiseTransferQuote 
                { 
                    Success = false, 
                    Error = ex.Message 
                };
            }
        }

        public async Task<WiseBusinessTransferResult> TransferToBeneficiaryAsync(WiseBeneficiaryRequest req, CancellationToken ct = default)
        {
            try
            {
                await _auditTrail.LogAsync("WiseBeneficiaryTransferInitiated", new { 
                    beneficiaryId = req.BeneficiaryId,
                    amount = req.Amount,
                    currency = req.Currency
                });

                var quote = await GetTransferQuoteAsync(req.Amount, req.Currency);
                if (!quote.Success)
                {
                    return new WiseBusinessTransferResult 
                    { 
                        Success = false, 
                        Error = $"Failed to get transfer quote: {quote.Error}" 
                    };
                }

                var transferRequest = new
                {
                    targetAccount = req.BeneficiaryId,
                    quoteUuid = quote.QuoteId,
                    details = new
                    {
                        reference = req.Reference,
                        transferPurpose = req.TransferPurpose ?? "VERIFICATION_OF_DEPOSIT",
                        sourceOfFunds = req.SourceOfFunds ?? "VERIFICATION_OF_DEPOSIT"
                    }
                };

                var json = JsonSerializer.Serialize(transferRequest);
                var content = new StringContent(json, Encoding.UTF8, "application/json");

                var response = await _httpClient.PostAsync($"{_baseUrl}/v1/transfers", content);
                var responseContent = await response.Content.ReadAsStringAsync();

                if (response.IsSuccessStatusCode)
                {
                    var transferResponse = JsonSerializer.Deserialize<JsonElement>(responseContent);
                    var transferId = transferResponse.GetProperty("id").GetString() ?? "";

                    var fundingResult = await FundTransferAsync(transferId, _profileId);
                    
                    await _auditTrail.LogAsync("WiseBeneficiaryTransferCompleted", new { 
                        transferId = transferId,
                        funded = fundingResult,
                        beneficiaryId = req.BeneficiaryId 
                    });

                    return new WiseBusinessTransferResult
                    {
                        Success = true,
                        TransferId = transferId,
                        QuoteId = quote.QuoteId,
                        Status = fundingResult ? "FUNDED" : "CREATED",
                        Amount = req.Amount,
                        Currency = req.Currency
                    };
                }
                else
                {
                    _logger.LogError("Wise beneficiary transfer failed: {StatusCode} - {Content}", response.StatusCode, responseContent);
                    return new WiseBusinessTransferResult 
                    { 
                        Success = false, 
                        Error = $"Transfer failed: {response.StatusCode}" 
                    };
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error during Wise beneficiary transfer");
                await _auditTrail.LogAsync("WiseBeneficiaryTransferError", new { 
                    error = ex.Message, 
                    beneficiaryId = req.BeneficiaryId 
                });
                
                return new WiseBusinessTransferResult 
                { 
                    Success = false, 
                    Error = ex.Message 
                };
            }
        }

        private async Task<bool> FundTransferAsync(string transferId, string profileId)
        {
            try
            {
                var fundRequest = new
                {
                    type = "BALANCE"
                };

                var json = JsonSerializer.Serialize(fundRequest);
                var content = new StringContent(json, Encoding.UTF8, "application/json");

                var response = await _httpClient.PostAsync($"{_baseUrl}/v3/profiles/{profileId}/transfers/{transferId}/payments", content);
                
                _logger.LogInformation("Wise transfer funded successfully: Transfer ID {TransferId}", transferId);
                return true;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error funding Wise transfer");
                return false;
            }
        }
    }

    public class WiseBusinessTransferRequest
    {
        public string VaultId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string Reference { get; set; } = string.Empty;
    }

    public class WiseBusinessTransferResult
    {
        public bool Success { get; set; }
        public string TransferId { get; set; } = string.Empty;
        public string QuoteId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string EuroAccountId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
    }

    public class WiseAccountBalance
    {
        public bool Success { get; set; }
        public string Currency { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string AccountId { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
    }

    public class WiseTransferQuote
    {
        public bool Success { get; set; }
        public string QuoteId { get; set; } = string.Empty;
        public decimal Rate { get; set; }
        public decimal Fee { get; set; }
        public decimal SourceAmount { get; set; }
        public decimal TargetAmount { get; set; }
        public string SourceCurrency { get; set; } = string.Empty;
        public string TargetCurrency { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
    }
}
