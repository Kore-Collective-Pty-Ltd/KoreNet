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
                _logger.LogInformation("Initiating Wise Business transfer from vault {VaultId} to Euro account for {Amount} {Currency}",
                    request.VaultId, request.Amount, request.Currency);

                var quote = await GetTransferQuoteAsync(request.Amount, request.Currency);
                if (!quote.Success)
                {
                    throw new InvalidOperationException($"Failed to get transfer quote: {quote.Error}");
                }

                var transferPayload = new
                {
                    targetAccount = _euroAccountId,
                    quoteUuid = quote.QuoteId,
                    customerTransactionId = request.TransactionId,
                    details = new
                    {
                        reference = $"KoreNet Vault Transfer - {request.VaultId}",
                        transferPurpose = "verification.transfers.purpose.pay.bills",
                        sourceOfFunds = "verification.source.of.funds.other"
                    }
                };

                var jsonPayload = JsonSerializer.Serialize(transferPayload);
                var content = new StringContent(jsonPayload, Encoding.UTF8, "application/json");

                var response = await _httpClient.PostAsync($"{_baseUrl}/v1/transfers", content);
                var responseContent = await response.Content.ReadAsStringAsync();

                if (!response.IsSuccessStatusCode)
                {
                    _logger.LogError("Wise Business transfer failed: {StatusCode} - {Content}", response.StatusCode, responseContent);
                    throw new HttpRequestException($"Wise API error: {response.StatusCode} - {responseContent}");
                }

                var transferResponse = JsonSerializer.Deserialize<JsonElement>(responseContent);
                var transferId = transferResponse.GetProperty("id").GetInt32();

                var fundingPayload = new
                {
                    type = "BALANCE"
                };

                var fundingContent = new StringContent(JsonSerializer.Serialize(fundingPayload), Encoding.UTF8, "application/json");
                var fundingResponse = await _httpClient.PostAsync($"{_baseUrl}/v3/profiles/{_profileId}/transfers/{transferId}/payments", fundingContent);

                if (!fundingResponse.IsSuccessStatusCode)
                {
                    var fundingError = await fundingResponse.Content.ReadAsStringAsync();
                    _logger.LogError("Wise Business transfer funding failed: {StatusCode} - {Content}", fundingResponse.StatusCode, fundingError);
                    throw new HttpRequestException($"Wise funding error: {fundingResponse.StatusCode} - {fundingError}");
                }

                await _auditTrail.LogAsync("WiseBusinessTransfer", new
                {
                    vaultId = request.VaultId,
                    amount = request.Amount,
                    currency = request.Currency,
                    wiseTransferId = transferId,
                    quoteId = quote.QuoteId,
                    euroAccountId = _euroAccountId
                });

                _logger.LogInformation("Wise Business transfer completed successfully: Transfer ID {TransferId}", transferId);

                return new WiseBusinessTransferResult
                {
                    Success = true,
                    TransferId = transferId.ToString(),
                    QuoteId = quote.QuoteId,
                    Status = "transfer_initiated",
                    EuroAccountId = _euroAccountId,
                    Amount = request.Amount,
                    Currency = request.Currency
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing Wise Business transfer from vault {VaultId}", request.VaultId);

                await _auditTrail.LogAsync("WiseBusinessTransferError", new
                {
                    vaultId = request.VaultId,
                    amount = request.Amount,
                    currency = request.Currency,
                    error = ex.Message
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

                if (!response.IsSuccessStatusCode)
                {
                    throw new HttpRequestException($"Wise API error: {response.StatusCode} - {responseContent}");
                }

                var balances = JsonSerializer.Deserialize<JsonElement[]>(responseContent);
                var euroBalance = balances.FirstOrDefault(b =>
                    b.GetProperty("currency").GetString() == "EUR");

                if (euroBalance.ValueKind == JsonValueKind.Undefined)
                {
                    return new WiseAccountBalance { Success = false, Error = "EUR balance not found" };
                }

                var amount = euroBalance.GetProperty("amount").GetProperty("value").GetDecimal();

                return new WiseAccountBalance
                {
                    Success = true,
                    Currency = "EUR",
                    Amount = amount,
                    AccountId = _euroAccountId
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error retrieving Wise Euro account balance");
                return new WiseAccountBalance { Success = false, Error = ex.Message };
            }
        }

        public async Task<WiseTransferQuote> GetTransferQuoteAsync(decimal amount, string sourceCurrency)
        {
            try
            {
                var quotePayload = new
                {
                    sourceCurrency = sourceCurrency,
                    targetCurrency = "EUR",
                    sourceAmount = amount,
                    profile = _profileId
                };

                var jsonPayload = JsonSerializer.Serialize(quotePayload);
                var content = new StringContent(jsonPayload, Encoding.UTF8, "application/json");

                var response = await _httpClient.PostAsync($"{_baseUrl}/v2/quotes", content);
                var responseContent = await response.Content.ReadAsStringAsync();

                if (!response.IsSuccessStatusCode)
                {
                    return new WiseTransferQuote { Success = false, Error = $"Quote API error: {response.StatusCode}" };
                }

                var quoteResponse = JsonSerializer.Deserialize<JsonElement>(responseContent);
                var quoteId = quoteResponse.GetProperty("id").GetString();
                var rate = quoteResponse.GetProperty("rate").GetDecimal();
                var fee = quoteResponse.GetProperty("fee").GetDecimal();
                var targetAmount = quoteResponse.GetProperty("targetAmount").GetDecimal();

                return new WiseTransferQuote
                {
                    Success = true,
                    QuoteId = quoteId!,
                    Rate = rate,
                    Fee = fee,
                    SourceAmount = amount,
                    TargetAmount = targetAmount,
                    SourceCurrency = sourceCurrency,
                    TargetCurrency = "EUR"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting Wise transfer quote");
                return new WiseTransferQuote { Success = false, Error = ex.Message };
            }
        }
        public async Task<WiseBusinessTransferResult> TransferToBeneficiaryAsync(WiseBeneficiaryRequest req, CancellationToken ct = default)
        {
            try
            {
                if (req == null) return new WiseBusinessTransferResult { Success = false, Error = "Invalid request" };
                if (string.IsNullOrWhiteSpace(req.Currency) || req.Currency.ToUpper() != "GBP")
                    return new WiseBusinessTransferResult { Success = false, Error = "Currency must be GBP" };
                if (req.Amount <= 0) return new WiseBusinessTransferResult { Success = false, Error = "Amount must be greater than zero" };
                var hasIban = !string.IsNullOrWhiteSpace(req.Iban);
                var hasUk = !string.IsNullOrWhiteSpace(req.SortCode) && !string.IsNullOrWhiteSpace(req.AccountNumber);
                if (!hasIban && !hasUk)
                    return new WiseBusinessTransferResult { Success = false, Error = "IBAN or UK sort code + account number required" };
                await _auditTrail.LogAsync("WiseBeneficiaryValidation", new
                {
                    req.AccountHolder,
                    req.Iban,
                    req.SortCode,
                    req.AccountNumber,
                    req.Amount,
                    req.Currency
                });
                return new WiseBusinessTransferResult
                {
                    Success = false,
                    Error = "Live Wise GBP execution requires production credentials and recipient creation; pending Key Vault config"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error in TransferToBeneficiaryAsync");
                return new WiseBusinessTransferResult { Success = false, Error = ex.Message };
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
