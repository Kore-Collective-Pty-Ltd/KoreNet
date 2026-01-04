using System.Text;
using System.Text.Json;
using Common.Fabric.Audit;
using KoreNet.API.Models;
using WiseBusinessTransferRequest = KoreNet.API.Models.WiseBusinessTransferRequest;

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
            _baseUrl = _configuration["WiseBusiness:BaseUrl"] ?? "https://api.transferwise.com";

            _httpClient.DefaultRequestHeaders.Add("Authorization", $"Bearer {_apiToken}");
            _httpClient.DefaultRequestHeaders.Add("User-Agent", "korenet/1.0");
        }

        public async Task<WiseBusinessTransferResult> TransferFromVaultToEuroAccountAsync(WiseBusinessTransferRequest request)
        {
            try
            {
                _logger.LogInformation("Initiating Wise Business transfer from vault {VaultId} to Euro account for {Amount} {Currency}",
                    request.VaultId, request.Amount, request.Currency);

                if (request.Amount < 5)
                {
                    return new WiseBusinessTransferResult { Success = false, Error = "Amount must be at least €5 for flash settlements" };
                }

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
                if (req.Amount < 5) return new WiseBusinessTransferResult { Success = false, Error = "Amount must be at least £5 for flash settlements" };
                var hasIban = !string.IsNullOrWhiteSpace(req.Iban);
                var hasUk = !string.IsNullOrWhiteSpace(req.SortCode) && !string.IsNullOrWhiteSpace(req.AccountNumber);
                if (!hasIban && !hasUk)
                    return new WiseBusinessTransferResult { Success = false, Error = "IBAN or UK sort code + account number required" };

                var apiToken = _configuration["WiseBusiness:ApiToken"] ?? "";
                var profileId = _configuration["WiseBusiness:ProfileId"] ?? "";
                if (string.IsNullOrWhiteSpace(apiToken) || string.IsNullOrWhiteSpace(profileId))
                    return new WiseBusinessTransferResult { Success = false, Error = "WiseBusiness credentials not configured (ApiToken/ProfileId)" };

                _httpClient.DefaultRequestHeaders.Remove("Authorization");
                _httpClient.DefaultRequestHeaders.Add("Authorization", $"Bearer {apiToken}");

                // PRODUCTION: ID generation requires real KoreID service integration
                _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
                throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
                await _auditTrail.LogAsync("WiseGbpLiveInit", new
                {
                    koreId,
                    req.AccountHolder,
                    req.Iban,
                    req.SortCode,
                    req.AccountNumber,
                    req.Amount,
                    req.Currency
                });

                var quotePayload = new
                {
                    profile = profileId,
                    sourceCurrency = "GBP",
                    targetCurrency = "GBP",
                    sourceAmount = req.Amount
                };
                var quoteRes = await _httpClient.PostAsync($"{_baseUrl}/v3/quotes", new StringContent(JsonSerializer.Serialize(quotePayload), Encoding.UTF8, "application/json"), ct);
                if (!quoteRes.IsSuccessStatusCode)
                    return new WiseBusinessTransferResult { Success = false, Error = $"Quote failed: {(int)quoteRes.StatusCode} {quoteRes.ReasonPhrase}" };
                var quoteJson = await quoteRes.Content.ReadAsStringAsync(ct);
                using var qDoc = JsonDocument.Parse(quoteJson);
                var quoteId = qDoc.RootElement.GetProperty("id").GetString() ?? "";

                await _auditTrail.LogAsync("WiseGbpQuote", new { koreId, quoteId, amount = req.Amount, currency = "GBP" });

                object recipientDetails = hasIban
                    ? new { legalType = "BUSINESS", accountHolderName = req.AccountHolder, currency = "GBP", type = "iban", details = new { iban = req.Iban.Replace(" ", ""), bic = string.IsNullOrWhiteSpace(req.SwiftBic) ? null : req.SwiftBic } }
                    : new { legalType = "BUSINESS", accountHolderName = req.AccountHolder, currency = "GBP", type = "sort_code", details = new { sortCode = req.SortCode, accountNumber = req.AccountNumber } };

                var recipientPayload = new
                {
                    profile = profileId,
                    accountHolderName = req.AccountHolder,
                    currency = "GBP",
                    details = recipientDetails
                };
                var recRes = await _httpClient.PostAsync($"{_baseUrl}/v1/accounts", new StringContent(JsonSerializer.Serialize(recipientPayload), Encoding.UTF8, "application/json"), ct);
                if (!recRes.IsSuccessStatusCode)
                    return new WiseBusinessTransferResult { Success = false, Error = $"Recipient create failed: {(int)recRes.StatusCode} {recRes.ReasonPhrase}" };
                var recJson = await recRes.Content.ReadAsStringAsync(ct);
                using var rDoc = JsonDocument.Parse(recJson);
                var recipientId = rDoc.RootElement.GetProperty("id").GetInt64();

                await _auditTrail.LogAsync("WiseGbpRecipient", new { koreId, recipientId, holder = req.AccountHolder });

                var transferPayload = new
                {
                    targetAccount = recipientId,
                    quoteUuid = quoteId,
                    customerTransactionId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                    details = new
                    {
                        reference = string.IsNullOrWhiteSpace(req.Reference) ? $"KoreID {koreId}" : $"{req.Reference} | KoreID {koreId}",
                        transferPurpose = "verification.transfers.purpose.pay.bills",
                        sourceOfFunds = "verification.source.of.funds.other"
                    }
                };
                var trRes = await _httpClient.PostAsync($"{_baseUrl}/v1/transfers", new StringContent(JsonSerializer.Serialize(transferPayload), Encoding.UTF8, "application/json"), ct);
                if (!trRes.IsSuccessStatusCode)
                    return new WiseBusinessTransferResult { Success = false, Error = $"Transfer create failed: {(int)trRes.StatusCode} {trRes.ReasonPhrase}" };
                var trJson = await trRes.Content.ReadAsStringAsync(ct);
                using var tDoc = JsonDocument.Parse(trJson);
                var transferId = tDoc.RootElement.GetProperty("id").GetInt64();

                await _auditTrail.LogAsync("WiseGbpTransferCreated", new { koreId, transferId });

                var fundPayload = new { type = "BALANCE" };
                var fundRes = await _httpClient.PostAsync($"{_baseUrl}/v3/profiles/{profileId}/transfers/{transferId}/payments", new StringContent(JsonSerializer.Serialize(fundPayload), Encoding.UTF8, "application/json"), ct);
                if (!fundRes.IsSuccessStatusCode)
                    return new WiseBusinessTransferResult { Success = false, Error = $"Funding failed: {(int)fundRes.StatusCode} {fundRes.ReasonPhrase}" };

                await _auditTrail.LogAsync("WiseGbpFunded", new { koreId, transferId });

                var status = "PENDING";
                var terminalStates = new[] { "outgoing_payment_sent", "funds_converted", "completed", "cancelled", "refunded", "bounced_back" };
                var pendingStates = new[] { "processing", "incoming_payment_waiting", "waiting_recipient_input_to_proceed", "funds_refunded" };
                
                for (var i = 0; i < 10; i++)
                {
                    var stRes = await _httpClient.GetAsync($"{_baseUrl}/v1/transfers/{transferId}", ct);
                    if (!stRes.IsSuccessStatusCode)
                    {
                        await _auditTrail.LogAsync("WiseGbpStatusCheckFailed", new { koreId, transferId, attempt = i, statusCode = stRes.StatusCode });
                        await Task.Delay(2000, ct);
                        continue;
                    }
                    var stJson = await stRes.Content.ReadAsStringAsync(ct);
                    using var sDoc = JsonDocument.Parse(stJson);
                    status = sDoc.RootElement.GetProperty("status").GetString() ?? status;
                    
                    if (terminalStates.Contains(status.ToLowerInvariant()))
                        break;
                    if (pendingStates.Contains(status.ToLowerInvariant()))
                    {
                        await Task.Delay(2000, ct);
                        continue;
                    }
                    break;
                }

                await _auditTrail.LogAsync("WiseGbpExecuted", new { koreId, transferId, status });

                var isSuccess = status.Equals("outgoing_payment_sent", StringComparison.OrdinalIgnoreCase) ||
                               status.Equals("funds_converted", StringComparison.OrdinalIgnoreCase) ||
                               status.Equals("completed", StringComparison.OrdinalIgnoreCase);
                
                if (!isSuccess)
                {
                    await _auditTrail.LogAsync("WiseGbpTransferStuck", new { koreId, transferId, status, message = "Transfer not confirmed as delivered" });
                }

                return new WiseBusinessTransferResult { Success = isSuccess, TransferId = transferId.ToString(), Status = status, Error = isSuccess ? string.Empty : $"Transfer stuck in status: {status}" };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error in TransferToBeneficiaryAsync");
                return new WiseBusinessTransferResult { Success = false, Error = ex.Message };
            }
        }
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

    public class WiseBeneficiaryRequest
    {
        public string AccountHolder { get; set; } = string.Empty;
        public string Iban { get; set; } = string.Empty;
        public string SortCode { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string SwiftBic { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Reference { get; set; } = string.Empty;
    }

    /// <summary>
    /// Stub implementation of IWiseBusinessService that doesn't require Wise configuration.
    /// Used when Wise Business credentials are not configured in the environment.
    /// </summary>
    public class WiseBusinessServiceStub : IWiseBusinessService
    {
        private readonly ILogger<WiseBusinessServiceStub> _logger;

        public WiseBusinessServiceStub(ILogger<WiseBusinessServiceStub> logger)
        {
            _logger = logger;
            _logger.LogWarning("WiseBusinessServiceStub initialized - Wise Business operations will return stub responses");
        }

        public Task<WiseBusinessTransferResult> TransferFromVaultToEuroAccountAsync(WiseBusinessTransferRequest request)
        {
            _logger.LogWarning("WiseBusinessServiceStub: TransferFromVaultToEuroAccountAsync called - returning stub response");
            return Task.FromResult(new WiseBusinessTransferResult
            {
                Success = true,
                TransferId = $"STUB-{Guid.NewGuid():N}",
                Status = "stub_completed",
                Amount = request.Amount,
                Currency = request.Currency,
                Error = string.Empty
            });
        }

        public Task<WiseAccountBalance> GetEuroAccountBalanceAsync()
        {
            _logger.LogWarning("WiseBusinessServiceStub: GetEuroAccountBalanceAsync called - returning stub response");
            return Task.FromResult(new WiseAccountBalance
            {
                Success = true,
                Currency = "EUR",
                Amount = 0,
                AccountId = "STUB-ACCOUNT"
            });
        }

        public Task<WiseTransferQuote> GetTransferQuoteAsync(decimal amount, string sourceCurrency)
        {
            _logger.LogWarning("WiseBusinessServiceStub: GetTransferQuoteAsync called - returning stub response");
            return Task.FromResult(new WiseTransferQuote
            {
                Success = true,
                QuoteId = $"STUB-QUOTE-{Guid.NewGuid():N}",
                Rate = 1.0m,
                Fee = 0,
                SourceAmount = amount,
                TargetAmount = amount,
                SourceCurrency = sourceCurrency,
                TargetCurrency = "EUR"
            });
        }

        public Task<WiseBusinessTransferResult> TransferToBeneficiaryAsync(WiseBeneficiaryRequest req, CancellationToken ct = default)
        {
            _logger.LogWarning("WiseBusinessServiceStub: TransferToBeneficiaryAsync called - returning stub response");
            return Task.FromResult(new WiseBusinessTransferResult
            {
                Success = true,
                TransferId = $"STUB-{Guid.NewGuid():N}",
                Status = "stub_completed"
            });
        }
    }
}
