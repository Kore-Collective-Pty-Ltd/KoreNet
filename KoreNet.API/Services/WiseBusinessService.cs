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

<<<<<<< HEAD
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
}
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

                _logger.LogInformation("Creating Wise recipient for GBP transfer to {AccountHolder} for {Amount} {Currency}",
                    req.AccountHolder, req.Amount, req.Currency);

                var recipientId = await CreateWiseRecipientAsync(req, ct);
                if (recipientId == null)
                {
                    return new WiseBusinessTransferResult { Success = false, Error = "Failed to create Wise recipient" };
                }

                var quote = await GetGbpTransferQuoteAsync(req.Amount, ct);
                if (!quote.Success)
                {
                    return new WiseBusinessTransferResult { Success = false, Error = $"Failed to get transfer quote: {quote.Error}" };
                }

                var transferId = await CreateWiseTransferAsync(recipientId, quote.QuoteId, req, ct);
                if (transferId == null)
                {
                    return new WiseBusinessTransferResult { Success = false, Error = "Failed to create Wise transfer" };
                }

                var fundingResult = await FundWiseTransferAsync(transferId, ct);
                if (!fundingResult)
                {
                    return new WiseBusinessTransferResult { Success = false, Error = "Failed to fund Wise transfer" };
                }

                await _auditTrail.LogAsync("WiseGbpTransferExecuted", new
                {
                    recipientId,
                    transferId,
                    quoteId = quote.QuoteId,
                    accountHolder = req.AccountHolder,
                    amount = req.Amount,
                    currency = req.Currency,
                    sourceBridge = req.SourceBridge,
                    payoutRoute = req.PayoutRoute
                });

                _logger.LogInformation("Wise GBP transfer completed successfully: Transfer ID {TransferId}, Recipient ID {RecipientId}",
                    transferId, recipientId);

                return new WiseBusinessTransferResult
                {
                    Success = true,
                    TransferId = transferId,
                    QuoteId = quote.QuoteId,
                    Status = "transfer_executed",
                    Amount = req.Amount,
                    Currency = req.Currency
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error in TransferToBeneficiaryAsync");
                await _auditTrail.LogAsync("WiseGbpTransferError", new
                {
                    accountHolder = req?.AccountHolder,
                    amount = req?.Amount,
                    currency = req?.Currency,
                    error = ex.Message
                });
                return new WiseBusinessTransferResult { Success = false, Error = ex.Message };
            }
        }

        private async Task<string?> CreateWiseRecipientAsync(WiseBeneficiaryRequest req, CancellationToken ct)
        {
            try
            {
                var hasIban = !string.IsNullOrWhiteSpace(req.Iban);
                
                object recipientPayload;
                
                if (hasIban)
                {
                    recipientPayload = new
                    {
                        currency = req.Currency.ToUpper(),
                        type = "iban",
                        profile = _profileId,
                        accountHolderName = req.AccountHolder,
                        ownedByCustomer = false,
                        details = new
                        {
                            legalType = "PRIVATE",
                            iban = req.Iban
                        }
                    };
                }
                else
                {
                    recipientPayload = new
                    {
                        currency = req.Currency.ToUpper(),
                        type = "sort_code",
                        profile = _profileId,
                        accountHolderName = req.AccountHolder,
                        ownedByCustomer = false,
                        details = new
                        {
                            legalType = "PRIVATE",
                            sortCode = req.SortCode,
                            accountNumber = req.AccountNumber
                        }
                    };
                }

                var jsonPayload = JsonSerializer.Serialize(recipientPayload);
                var content = new StringContent(jsonPayload, Encoding.UTF8, "application/json");

                var response = await _httpClient.PostAsync($"{_baseUrl}/v1/accounts", content);
                var responseContent = await response.Content.ReadAsStringAsync();

                if (!response.IsSuccessStatusCode)
                {
                    _logger.LogError("Wise recipient creation failed: {StatusCode} - {Content}", response.StatusCode, responseContent);
                    return null;
                }

                var recipientResponse = JsonSerializer.Deserialize<JsonElement>(responseContent);
                var recipientId = recipientResponse.GetProperty("id").GetInt32().ToString();

                _logger.LogInformation("Wise recipient created successfully: ID {RecipientId}", recipientId);
                return recipientId;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error creating Wise recipient");
                return null;
            }
        }

        private async Task<WiseTransferQuote> GetGbpTransferQuoteAsync(decimal amount, CancellationToken ct)
        {
            try
            {
                var quotePayload = new
                {
                    sourceCurrency = "GBP",
                    targetCurrency = "GBP",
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
                    SourceCurrency = "GBP",
                    TargetCurrency = "GBP"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting GBP transfer quote");
                return new WiseTransferQuote { Success = false, Error = ex.Message };
            }
        }

        private async Task<string?> CreateWiseTransferAsync(string recipientId, string quoteId, WiseBeneficiaryRequest req, CancellationToken ct)
        {
            try
            {
                var transferPayload = new
                {
                    targetAccount = int.Parse(recipientId),
                    quoteUuid = quoteId,
                    customerTransactionId = Guid.NewGuid().ToString(),
                    details = new
                    {
                        reference = req.Reference ?? $"Vale-Wise Bridge Transfer - {req.AccountHolder}",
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
                    _logger.LogError("Wise transfer creation failed: {StatusCode} - {Content}", response.StatusCode, responseContent);
                    return null;
                }

                var transferResponse = JsonSerializer.Deserialize<JsonElement>(responseContent);
                var transferId = transferResponse.GetProperty("id").GetInt32().ToString();

                _logger.LogInformation("Wise transfer created successfully: ID {TransferId}", transferId);
                return transferId;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error creating Wise transfer");
                return null;
            }
        }

        private async Task<bool> FundWiseTransferAsync(string transferId, CancellationToken ct)
        {
            try
            {
                var fundingPayload = new
                {
                    type = "BALANCE"
                };

                var fundingContent = new StringContent(JsonSerializer.Serialize(fundingPayload), Encoding.UTF8, "application/json");
                var fundingResponse = await _httpClient.PostAsync($"{_baseUrl}/v3/profiles/{_profileId}/transfers/{transferId}/payments", fundingContent);

                if (!fundingResponse.IsSuccessStatusCode)
                {
                    var fundingError = await fundingResponse.Content.ReadAsStringAsync();
                    _logger.LogError("Wise transfer funding failed: {StatusCode} - {Content}", fundingResponse.StatusCode, fundingError);
                    return false;
                }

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
||||||| parent of a8d20ecd (feat: Register HSBC/First Swiss PID codes for Sasfin treasury dissolution enforcement with 500B EUR limit)
||||||| merged common ancestors
=======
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

||||||| parent of 39da58d1 (fix: Complete merge conflict resolution in WiseBusinessService.cs and other files)
=======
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

>>>>>>> 39da58d1 (fix: Complete merge conflict resolution in WiseBusinessService.cs and other files)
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

                _logger.LogInformation("Creating Wise recipient for GBP transfer to {AccountHolder} for {Amount} {Currency}",
                    req.AccountHolder, req.Amount, req.Currency);

                var recipientId = await CreateWiseRecipientAsync(req, ct);
                if (recipientId == null)
                {
                    return new WiseBusinessTransferResult { Success = false, Error = "Failed to create Wise recipient" };
                }

                var quote = await GetGbpTransferQuoteAsync(req.Amount, ct);
                if (!quote.Success)
                {
                    return new WiseBusinessTransferResult { Success = false, Error = $"Failed to get transfer quote: {quote.Error}" };
                }

                var transferId = await CreateWiseTransferAsync(recipientId, quote.QuoteId, req, ct);
                if (transferId == null)
                {
                    return new WiseBusinessTransferResult { Success = false, Error = "Failed to create Wise transfer" };
                }

                var fundingResult = await FundWiseTransferAsync(transferId, ct);
                if (!fundingResult)
                {
                    return new WiseBusinessTransferResult { Success = false, Error = "Failed to fund Wise transfer" };
                }

                await _auditTrail.LogAsync("WiseGbpTransferExecuted", new
                {
                    recipientId,
                    transferId,
                    quoteId = quote.QuoteId,
                    accountHolder = req.AccountHolder,
                    amount = req.Amount,
                    currency = req.Currency,
                    sourceBridge = req.SourceBridge,
                    payoutRoute = req.PayoutRoute
                });

                _logger.LogInformation("Wise GBP transfer completed successfully: Transfer ID {TransferId}, Recipient ID {RecipientId}",
                    transferId, recipientId);

                return new WiseBusinessTransferResult
                {
                    Success = true,
                    TransferId = transferId,
                    QuoteId = quote.QuoteId,
                    Status = "transfer_executed",
                    Amount = req.Amount,
                    Currency = req.Currency
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error in TransferToBeneficiaryAsync");
                await _auditTrail.LogAsync("WiseGbpTransferError", new
                {
                    accountHolder = req?.AccountHolder,
                    amount = req?.Amount,
                    currency = req?.Currency,
                    error = ex.Message
                });
                return new WiseBusinessTransferResult { Success = false, Error = ex.Message };
            }
        }

        private async Task<string?> CreateWiseRecipientAsync(WiseBeneficiaryRequest req, CancellationToken ct)
        {
            try
            {
                var hasIban = !string.IsNullOrWhiteSpace(req.Iban);
                
                object recipientPayload;
                
                if (hasIban)
                {
                    recipientPayload = new
                    {
                        currency = req.Currency.ToUpper(),
                        type = "iban",
                        profile = _profileId,
                        accountHolderName = req.AccountHolder,
                        ownedByCustomer = false,
                        details = new
                        {
                            legalType = "PRIVATE",
                            iban = req.Iban
                        }
                    };
                }
                else
                {
                    recipientPayload = new
                    {
                        currency = req.Currency.ToUpper(),
                        type = "sort_code",
                        profile = _profileId,
                        accountHolderName = req.AccountHolder,
                        ownedByCustomer = false,
                        details = new
                        {
                            legalType = "PRIVATE",
                            sortCode = req.SortCode,
                            accountNumber = req.AccountNumber
                        }
                    };
                }

                var jsonPayload = JsonSerializer.Serialize(recipientPayload);
                var content = new StringContent(jsonPayload, Encoding.UTF8, "application/json");

                var response = await _httpClient.PostAsync($"{_baseUrl}/v1/accounts", content);
                var responseContent = await response.Content.ReadAsStringAsync();

                if (!response.IsSuccessStatusCode)
                {
                    _logger.LogError("Wise recipient creation failed: {StatusCode} - {Content}", response.StatusCode, responseContent);
                    return null;
                }

                var recipientResponse = JsonSerializer.Deserialize<JsonElement>(responseContent);
                var recipientId = recipientResponse.GetProperty("id").GetInt32().ToString();

                _logger.LogInformation("Wise recipient created successfully: ID {RecipientId}", recipientId);
                return recipientId;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error creating Wise recipient");
                return null;
            }
        }

        private async Task<WiseTransferQuote> GetGbpTransferQuoteAsync(decimal amount, CancellationToken ct)
        {
            try
            {
                var quotePayload = new
                {
                    sourceCurrency = "GBP",
                    targetCurrency = "GBP",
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
                    SourceCurrency = "GBP",
                    TargetCurrency = "GBP"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting GBP transfer quote");
                return new WiseTransferQuote { Success = false, Error = ex.Message };
            }
        }

        private async Task<string?> CreateWiseTransferAsync(string recipientId, string quoteId, WiseBeneficiaryRequest req, CancellationToken ct)
        {
            try
            {
                var transferPayload = new
                {
                    targetAccount = int.Parse(recipientId),
                    quoteUuid = quoteId,
                    customerTransactionId = Guid.NewGuid().ToString(),
                    details = new
                    {
                        reference = req.Reference ?? $"Vale-Wise Bridge Transfer - {req.AccountHolder}",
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
                    _logger.LogError("Wise transfer creation failed: {StatusCode} - {Content}", response.StatusCode, responseContent);
                    return null;
                }

                var transferResponse = JsonSerializer.Deserialize<JsonElement>(responseContent);
                var transferId = transferResponse.GetProperty("id").GetInt32().ToString();

                _logger.LogInformation("Wise transfer created successfully: ID {TransferId}", transferId);
                return transferId;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error creating Wise transfer");
                return null;
            }
        }

        private async Task<bool> FundWiseTransferAsync(string transferId, CancellationToken ct)
        {
            try
            {
                var fundingPayload = new
                {
                    type = "BALANCE"
                };

                var fundingContent = new StringContent(JsonSerializer.Serialize(fundingPayload), Encoding.UTF8, "application/json");
                var fundingResponse = await _httpClient.PostAsync($"{_baseUrl}/v3/profiles/{_profileId}/transfers/{transferId}/payments", fundingContent);

                if (!fundingResponse.IsSuccessStatusCode)
                {
                    var fundingError = await fundingResponse.Content.ReadAsStringAsync();
                    _logger.LogError("Wise transfer funding failed: {StatusCode} - {Content}", fundingResponse.StatusCode, fundingError);
                    return false;
                }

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
<<<<<<< HEAD
}
<<<<<<< HEAD
>>>>>>> origin/main
=======
>>>>>>> a8d20ecd (feat: Register HSBC/First Swiss PID codes for Sasfin treasury dissolution enforcement with 500B EUR limit)
||||||| parent of 39da58d1 (fix: Complete merge conflict resolution in WiseBusinessService.cs and other files)
=======
>>>>>>> origin/main
=======
        {
            try
            {
                _logger.LogInformation("Initiating Wise Business transfer from vault {VaultId} to Euro account for {Amount} {Currency}",
                    request.VaultId, request.Amount, request.Currency);
||||||| parent of 18bd6eb1 (fix: Resolve LICK.Module interface implementation and WiseBusinessService syntax errors for CI build)
}
        {
            try
            {
                _logger.LogInformation("Initiating Wise Business transfer from vault {VaultId} to Euro account for {Amount} {Currency}",
                    request.VaultId, request.Amount, request.Currency);
=======
>>>>>>> 18bd6eb1 (fix: Resolve LICK.Module interface implementation and WiseBusinessService syntax errors for CI build)
||||||| parent of 022d8f8b (fix: Clean up merge conflict markers and resolve build syntax errors)
}
>>>>>>> origin/main
=======
        {
            try
            {
                _logger.LogInformation("Initiating Wise Business transfer from vault {VaultId} to Euro account for {Amount} {Currency}",
                    request.VaultId, request.Amount, request.Currency);
||||||| parent of 18bd6eb1 (fix: Resolve LICK.Module interface implementation and WiseBusinessService syntax errors for CI build)
}
        {
            try
            {
                _logger.LogInformation("Initiating Wise Business transfer from vault {VaultId} to Euro account for {Amount} {Currency}",
                    request.VaultId, request.Amount, request.Currency);
=======
>>>>>>> 18bd6eb1 (fix: Resolve LICK.Module interface implementation and WiseBusinessService syntax errors for CI build)
=======
>>>>>>> 022d8f8b (fix: Clean up merge conflict markers and resolve build syntax errors)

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

        public WiseBusinessService(HttpClient httpClient, IConfiguration configuration, IAuditTrail auditTrail, ILogger<WiseBusinessService> logger)
        {
            _httpClient = httpClient;
            _configuration = configuration;
            _auditTrail = auditTrail;
            _logger = logger;
            _apiToken = _configuration["Wise:ApiToken"] ?? throw new InvalidOperationException("Wise API token not configured");
            _profileId = _configuration["Wise:ProfileId"] ?? throw new InvalidOperationException("Wise Profile ID not configured");
            _euroAccountId = _configuration["Wise:EuroAccountId"] ?? throw new InvalidOperationException("Wise Euro Account ID not configured");
            _baseUrl = _configuration["Wise:BaseUrl"] ?? "https://api.wise.com";

            _httpClient.DefaultRequestHeaders.Add("Authorization", $"Bearer {_apiToken}");
            _httpClient.DefaultRequestHeaders.Add("User-Agent", "KoreNet-Enterprise/1.0");
        }

        public async Task<WiseBusinessTransferResult> TransferToEuroAccountAsync(WiseBusinessTransferRequest request)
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

                return new WiseBusinessTransferResult
                {
                    Success = true,
                    TransferId = "transfer_completed",
                    QuoteId = quote.QuoteId,
                    Status = "completed",
                    Amount = request.Amount,
                    Currency = request.Currency
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error in TransferToEuroAccountAsync");
                return new WiseBusinessTransferResult { Success = false, Error = ex.Message };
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

                _logger.LogInformation("Creating Wise recipient for GBP transfer to {AccountHolder} for {Amount} {Currency}",
                    req.AccountHolder, req.Amount, req.Currency);

                var recipientId = await CreateWiseRecipientAsync(req, ct);
                if (recipientId == null)
                {
                    return new WiseBusinessTransferResult { Success = false, Error = "Failed to create Wise recipient" };
                }

                var quote = await GetGbpTransferQuoteAsync(req.Amount, ct);
                if (!quote.Success)
                {
                    return new WiseBusinessTransferResult { Success = false, Error = $"Failed to get transfer quote: {quote.Error}" };
                }

                var transferId = await CreateWiseTransferAsync(recipientId, quote.QuoteId, req, ct);
                if (transferId == null)
                {
                    return new WiseBusinessTransferResult { Success = false, Error = "Failed to create Wise transfer" };
                }

                var fundingResult = await FundWiseTransferAsync(transferId, ct);
                if (!fundingResult)
                {
                    return new WiseBusinessTransferResult { Success = false, Error = "Failed to fund Wise transfer" };
                }

                await _auditTrail.LogAsync("WiseGbpTransferExecuted", new
                {
                    recipientId,
                    transferId,
                    quoteId = quote.QuoteId,
                    accountHolder = req.AccountHolder,
                    amount = req.Amount,
                    currency = req.Currency,
                    sourceBridge = req.SourceBridge,
                    payoutRoute = req.PayoutRoute
                });

                _logger.LogInformation("Wise GBP transfer completed successfully: Transfer ID {TransferId}, Recipient ID {RecipientId}",
                    transferId, recipientId);

                return new WiseBusinessTransferResult
                {
                    Success = true,
                    TransferId = transferId,
                    QuoteId = quote.QuoteId,
                    Status = "transfer_executed",
                    Amount = req.Amount,
                    Currency = req.Currency
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error in TransferToBeneficiaryAsync");
                await _auditTrail.LogAsync("WiseGbpTransferError", new
                {
                    accountHolder = req?.AccountHolder,
                    amount = req?.Amount,
                    currency = req?.Currency,
                    error = ex.Message
                });
                return new WiseBusinessTransferResult { Success = false, Error = ex.Message };
            }
        }

        private async Task<string?> CreateWiseRecipientAsync(WiseBeneficiaryRequest req, CancellationToken ct)
        {
            try
            {
                var hasIban = !string.IsNullOrWhiteSpace(req.Iban);
                
                object recipientPayload;
                
                if (hasIban)
                {
                    recipientPayload = new
                    {
                        currency = req.Currency.ToUpper(),
                        type = "iban",
                        profile = _profileId,
                        accountHolderName = req.AccountHolder,
                        ownedByCustomer = false,
                        details = new
                        {
                            legalType = "PRIVATE",
                            iban = req.Iban
                        }
                    };
                }
                else
                {
                    recipientPayload = new
                    {
                        currency = req.Currency.ToUpper(),
                        type = "sort_code",
                        profile = _profileId,
                        accountHolderName = req.AccountHolder,
                        ownedByCustomer = false,
                        details = new
                        {
                            legalType = "PRIVATE",
                            sortCode = req.SortCode,
                            accountNumber = req.AccountNumber
                        }
                    };
                }

                var jsonPayload = JsonSerializer.Serialize(recipientPayload);
                var content = new StringContent(jsonPayload, Encoding.UTF8, "application/json");

                var response = await _httpClient.PostAsync($"{_baseUrl}/v1/accounts", content);
                var responseContent = await response.Content.ReadAsStringAsync();

                if (!response.IsSuccessStatusCode)
                {
                    _logger.LogError("Wise recipient creation failed: {StatusCode} - {Content}", response.StatusCode, responseContent);
                    return null;
                }

                var recipientResponse = JsonSerializer.Deserialize<JsonElement>(responseContent);
                var recipientId = recipientResponse.GetProperty("id").GetInt32().ToString();

                _logger.LogInformation("Wise recipient created successfully: ID {RecipientId}", recipientId);
                return recipientId;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error creating Wise recipient");
                return null;
            }
        }

        private async Task<WiseTransferQuote> GetGbpTransferQuoteAsync(decimal amount, CancellationToken ct)
        {
            try
            {
                var quotePayload = new
                {
                    sourceCurrency = "GBP",
                    targetCurrency = "GBP",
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
                    SourceCurrency = "GBP",
                    TargetCurrency = "GBP"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting GBP transfer quote");
                return new WiseTransferQuote { Success = false, Error = ex.Message };
            }
        }

        private async Task<string?> CreateWiseTransferAsync(string recipientId, string quoteId, WiseBeneficiaryRequest req, CancellationToken ct)
        {
            try
            {
                var transferPayload = new
                {
                    targetAccount = int.Parse(recipientId),
                    quoteUuid = quoteId,
                    customerTransactionId = Guid.NewGuid().ToString(),
                    details = new
                    {
                        reference = req.Reference ?? $"Vale-Wise Bridge Transfer - {req.AccountHolder}",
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
                    _logger.LogError("Wise transfer creation failed: {StatusCode} - {Content}", response.StatusCode, responseContent);
                    return null;
                }

                var transferResponse = JsonSerializer.Deserialize<JsonElement>(responseContent);
                var transferId = transferResponse.GetProperty("id").GetInt32().ToString();

                _logger.LogInformation("Wise transfer created successfully: ID {TransferId}", transferId);
                return transferId;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error creating Wise transfer");
                return null;
            }
        }

        private async Task<bool> FundWiseTransferAsync(string transferId, CancellationToken ct)
        {
            try
            {
                var fundingPayload = new
                {
                    type = "BALANCE"
                };

                var fundingContent = new StringContent(JsonSerializer.Serialize(fundingPayload), Encoding.UTF8, "application/json");
                var fundingResponse = await _httpClient.PostAsync($"{_baseUrl}/v3/profiles/{_profileId}/transfers/{transferId}/payments", fundingContent);

                if (!fundingResponse.IsSuccessStatusCode)
                {
                    var fundingError = await fundingResponse.Content.ReadAsStringAsync();
                    _logger.LogError("Wise transfer funding failed: {StatusCode} - {Content}", fundingResponse.StatusCode, fundingError);
                    return false;
                }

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
<<<<<<< HEAD
>>>>>>> 19cb9f30 (fix: Complete merge conflict resolution in WiseBusinessService.cs and other files)
>>>>>>> 39da58d1 (fix: Complete merge conflict resolution in WiseBusinessService.cs and other files)
||||||| parent of 022d8f8b (fix: Clean up merge conflict markers and resolve build syntax errors)
>>>>>>> 19cb9f30 (fix: Complete merge conflict resolution in WiseBusinessService.cs and other files)
=======
>>>>>>> 022d8f8b (fix: Clean up merge conflict markers and resolve build syntax errors)
