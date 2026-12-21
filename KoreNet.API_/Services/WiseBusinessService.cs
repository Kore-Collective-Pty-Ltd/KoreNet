using System.Text;
using System.Text.Json;
using global::Common.Fabric.Audit;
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

            _apiToken = _configuration["WiseBusiness:ApiToken"] ?? throw new InvalidOperationException("Wise Business API token not configured"); // Production: operation guard
            _profileId = _configuration["WiseBusiness:ProfileId"] ?? throw new InvalidOperationException("Wise Business Profile ID not configured"); // Production: operation guard
            _euroAccountId = _configuration["WiseBusiness:EuroAccountId"] ?? throw new InvalidOperationException("Wise Business Euro Account ID not configured"); // Production: operation guard
            _baseUrl = _configuration["WiseBusiness:BaseUrl"] ?? "https://api.transferwise.com";

            _httpClient.DefaultRequestHeaders.Add("Authorization", $"Bearer {_apiToken}");
            _httpClient.DefaultRequestHeaders.Add("User-Agent", "korenet/1.0");
        }

        public async Task<WiseBusinessTransferResult> TransferFromVaultToEuroAccountAsync(WiseBusinessTransferRequest request)
        {
            try
            {
                _logger.LogInformation("Initiating Wise Business transfer from vault {VaultId} for {Amount} {Currency}",
                    request.VaultId, request.Amount, request.Currency);

                if (request.Amount < 5)
                {
                    return new WiseBusinessTransferResult { Success = false, Error = "Amount must be at least 5 in the source currency" };
                }

                var hasCustomRecipient = !string.IsNullOrWhiteSpace(request.AccountHolder);
                var hasIban = !string.IsNullOrWhiteSpace(request.Iban);
                var hasUk = !string.IsNullOrWhiteSpace(request.SortCode) && !string.IsNullOrWhiteSpace(request.AccountNumber);

                if (hasCustomRecipient && !hasIban && !hasUk)
                {
                    return new WiseBusinessTransferResult { Success = false, Error = "AccountHolder provided but no bank details — supply IBAN or SortCode+AccountNumber" };
                }

                var targetCurrency = !string.IsNullOrWhiteSpace(request.TargetCurrency) ? request.TargetCurrency : "EUR";

                var quotePayload = new
                {
                    sourceCurrency = request.Currency,
                    targetCurrency = targetCurrency,
                    sourceAmount = request.Amount,
                    profile = _profileId
                };
                var quoteJson = JsonSerializer.Serialize(quotePayload);
                var quoteResponse = await _httpClient.PostAsync($"{_baseUrl}/v3/quotes", new StringContent(quoteJson, Encoding.UTF8, "application/json"));
                var quoteContent = await quoteResponse.Content.ReadAsStringAsync();

                if (!quoteResponse.IsSuccessStatusCode)
                {
                    return new WiseBusinessTransferResult { Success = false, Error = $"Quote failed: {quoteResponse.StatusCode} - {quoteContent}" };
                }

                using var qDoc = JsonDocument.Parse(quoteContent);
                var quoteId = qDoc.RootElement.GetProperty("id").GetString() ?? "";

                long targetAccountId;

                if (hasCustomRecipient)
                {
                    object recipientPayload = hasIban
                        ? (object)new { profile = _profileId, accountHolderName = request.AccountHolder, currency = targetCurrency, type = "iban", legalType = "BUSINESS", details = new { iban = request.Iban.Replace(" ", ""), bic = string.IsNullOrWhiteSpace(request.SwiftBic) ? null : request.SwiftBic } }
                        : new { profile = _profileId, accountHolderName = request.AccountHolder, currency = targetCurrency, type = "sort_code", legalType = "BUSINESS", details = new { sortCode = request.SortCode, accountNumber = request.AccountNumber } };

                    var recRes = await _httpClient.PostAsync($"{_baseUrl}/v1/accounts", new StringContent(JsonSerializer.Serialize(recipientPayload), Encoding.UTF8, "application/json"));
                    var recContent = await recRes.Content.ReadAsStringAsync();

                    if (!recRes.IsSuccessStatusCode)
                    {
                        return new WiseBusinessTransferResult { Success = false, Error = $"Recipient creation failed: {recRes.StatusCode} - {recContent}" };
                    }

                    using var rDoc = JsonDocument.Parse(recContent);
                    targetAccountId = rDoc.RootElement.GetProperty("id").GetInt64();

                    await _auditTrail.LogAsync("WiseVaultRecipientCreated", new { request.VaultId, targetAccountId, holder = request.AccountHolder });
                }
                else
                {
                    targetAccountId = long.Parse(_euroAccountId);
                }

                var transferPayload = new
                {
                    targetAccount = targetAccountId,
                    quoteUuid = quoteId,
                    details = new
                    {
                        reference = string.IsNullOrWhiteSpace(request.Reference) ? $"KoreNet Vault Transfer - {request.VaultId}" : request.Reference,
                        transferPurpose = "verification.transfers.purpose.pay.bills",
                        sourceOfFunds = "verification.source.of.funds.other"
                    }
                };

                var trRes = await _httpClient.PostAsync($"{_baseUrl}/v1/transfers", new StringContent(JsonSerializer.Serialize(transferPayload), Encoding.UTF8, "application/json"));
                var trContent = await trRes.Content.ReadAsStringAsync();

                if (!trRes.IsSuccessStatusCode)
                {
                    _logger.LogError("Wise transfer failed: {StatusCode} - {Content}", trRes.StatusCode, trContent);
                    return new WiseBusinessTransferResult { Success = false, Error = $"Transfer failed: {trRes.StatusCode} - {trContent}" };
                }

                using var tDoc = JsonDocument.Parse(trContent);
                var transferId = tDoc.RootElement.GetProperty("id").GetInt64();

                var fundRes = await _httpClient.PostAsync($"{_baseUrl}/v3/profiles/{_profileId}/transfers/{transferId}/payments",
                    new StringContent(JsonSerializer.Serialize(new { type = "BALANCE" }), Encoding.UTF8, "application/json"));

                if (!fundRes.IsSuccessStatusCode)
                {
                    var fundError = await fundRes.Content.ReadAsStringAsync();
                    _logger.LogError("Wise funding failed: {StatusCode} - {Content}", fundRes.StatusCode, fundError);
                    return new WiseBusinessTransferResult { Success = false, Error = $"Funding failed: {fundRes.StatusCode} - {fundError}" };
                }

                await _auditTrail.LogAsync("WiseVaultTransferCompleted", new
                {
                    vaultId = request.VaultId,
                    amount = request.Amount,
                    currency = request.Currency,
                    targetCurrency,
                    wiseTransferId = transferId,
                    quoteId,
                    targetAccountId,
                    hasCustomRecipient
                });

                _logger.LogInformation("Wise vault transfer completed: Transfer ID {TransferId}", transferId);

                return new WiseBusinessTransferResult
                {
                    Success = true,
                    TransferId = transferId.ToString(),
                    QuoteId = quoteId,
                    Status = "transfer_initiated",
                    EuroAccountId = targetAccountId.ToString(),
                    Amount = request.Amount,
                    Currency = request.Currency
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing Wise vault transfer from {VaultId}", request.VaultId);
                throw;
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
                throw;
            }
        }

        public async Task<WiseTransferQuote> GetTransferQuoteAsync(decimal amount, string sourceCurrency)
        {
            try
            {
                var quotePayload = new
                {
                    profile = _profileId,
                    sourceCurrency = sourceCurrency,
                    targetCurrency = "EUR",
                    sourceAmount = amount
                };

                var jsonPayload = JsonSerializer.Serialize(quotePayload);
                var content = new StringContent(jsonPayload, Encoding.UTF8, "application/json");

                var response = await _httpClient.PostAsync($"{_baseUrl}/v3/quotes", content);
                var responseContent = await response.Content.ReadAsStringAsync();

                if (!response.IsSuccessStatusCode)
                {
                    return new WiseTransferQuote { Success = false, Error = $"Quote API error: {response.StatusCode} - {responseContent}" };
                }

                var quoteResponse = JsonSerializer.Deserialize<JsonElement>(responseContent);
                var quoteId = quoteResponse.GetProperty("id").GetString() ?? "";

                // v3 quotes: rate is in paymentOptions[0].price.total, fee in paymentOptions[0].fee.total
                // Fallback: try root-level "rate" / "targetAmount" if paymentOptions absent
                decimal rate = 1m, fee = 0m, targetAmount = 0m;
                if (quoteResponse.TryGetProperty("paymentOptions", out var opts) && opts.GetArrayLength() > 0)
                {
                    var opt = opts[0];
                    if (opt.TryGetProperty("price", out var price) && price.TryGetProperty("total", out var rateEl))
                        rate = rateEl.GetDecimal();
                    if (opt.TryGetProperty("fee", out var feeEl) && feeEl.TryGetProperty("total", out var feeTotEl))
                        fee = feeTotEl.GetDecimal();
                    if (opt.TryGetProperty("targetAmount", out var tAmtEl))
                        targetAmount = tAmtEl.GetDecimal();
                }
                else
                {
                    if (quoteResponse.TryGetProperty("rate", out var rateEl)) rate = rateEl.GetDecimal();
                    if (quoteResponse.TryGetProperty("fee", out var feeEl)) fee = feeEl.GetDecimal();
                    if (quoteResponse.TryGetProperty("targetAmount", out var tAmtEl)) targetAmount = tAmtEl.GetDecimal();
                }

                return new WiseTransferQuote
                {
                    Success = true,
                    QuoteId = quoteId,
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
                throw;
            }
        }
        public async Task<WiseBusinessTransferResult> TransferToBeneficiaryAsync(WiseBeneficiaryRequest req, CancellationToken ct = default)
        {
            var koreId = $"KORE-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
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

                object recipientPayload = hasIban
                    ? (object)new { profile = profileId, accountHolderName = req.AccountHolder, currency = "GBP", type = "iban", legalType = "BUSINESS", details = new { iban = req.Iban.Replace(" ", ""), bic = string.IsNullOrWhiteSpace(req.SwiftBic) ? null : req.SwiftBic } }
                    : new { profile = profileId, accountHolderName = req.AccountHolder, currency = "GBP", type = "sort_code", legalType = "BUSINESS", details = new { sortCode = req.SortCode, accountNumber = req.AccountNumber } };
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
                throw;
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
        public string BankName { get; set; } = string.Empty;
        public string BankAddress { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Reference { get; set; } = string.Empty;
        public bool FlashSettle { get; set; }
        public bool Anchoring { get; set; }
        public string SourceBridge { get; set; } = "vale";
        public string PayoutRoute { get; set; } = "boc->wise-gbp";
        public bool ApprovedExecution { get; set; }
    }

    // PRODUCTION: WiseBusinessServiceStub removed - all Wise operations must use real WiseBusinessService
    // Configure WiseBusiness:ApiToken, WiseBusiness:ProfileId, WiseBusiness:EuroAccountId in environment
}
