using System.Text;
using System.Text.Json;
using global::Common.Fabric.Audit;

namespace KoreNet.API.Services
{
    public interface ICurrencyCloudService
    {
        Task<CurrencyCloudAuthResult> AuthenticateAsync();
        Task<CurrencyCloudBalanceResult> GetBalancesAsync();
        Task<CurrencyCloudBalanceResult> GetBalanceAsync(string currency);
        Task<CurrencyCloudTransferResult> CreatePaymentAsync(CurrencyCloudPaymentRequest request);
        Task<CurrencyCloudConversionResult> CreateConversionAsync(CurrencyCloudConversionRequest request);
        Task<CurrencyCloudBeneficiaryResult> CreateBeneficiaryAsync(CurrencyCloudBeneficiaryRequest request);
        Task<CurrencyCloudQuoteResult> GetQuoteAsync(string buyCurrency, string sellCurrency, decimal amount, string fixedSide);
    }

    public class CurrencyCloudService : ICurrencyCloudService
    {
        private readonly HttpClient _httpClient;
        private readonly IConfiguration _configuration;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<CurrencyCloudService> _logger;
        private readonly string _loginId;
        private readonly string _apiKey;
        private readonly string _baseUrl;
        private readonly string _fallbackUrl;
        private readonly string? _fallbackLoginId;
        private readonly string? _fallbackApiKey;
        private readonly string _environment;
        private readonly bool _allowSandboxFallback;
        private string? _authToken;
        private string _activeBaseUrl;
        private string _resolvedEnvironment = "production";
        private DateTime _tokenExpiry = DateTime.MinValue;

        public CurrencyCloudService(
            HttpClient httpClient,
            IConfiguration configuration,
            IAuditTrail auditTrail,
            ILogger<CurrencyCloudService> logger)
        {
            _httpClient = httpClient;
            _configuration = configuration;
            _auditTrail = auditTrail;
            _logger = logger;

            _loginId = _configuration["CurrencyCloud:LoginId"] ?? throw new InvalidOperationException("Currency Cloud Login ID not configured"); // Production: operation guard
            _apiKey = _configuration["CurrencyCloud:ApiKey"] ?? throw new InvalidOperationException("Currency Cloud API Key not configured"); // Production: operation guard
            _environment = _configuration["CurrencyCloud:Environment"] ?? "production";
            _baseUrl = _configuration["CurrencyCloud:BaseUrl"] ?? "https://api.currencycloud.com";
            _fallbackUrl = _configuration["CurrencyCloud:FallbackUrl"] ?? "https://devapi.currencycloud.com";
            _fallbackLoginId = _configuration["CurrencyCloud:FallbackLoginId"];
            _fallbackApiKey = _configuration["CurrencyCloud:FallbackApiKey"];
            _allowSandboxFallback = _configuration.GetValue<bool>("CurrencyCloud:AllowSandboxFallback", false);
            _activeBaseUrl = _baseUrl;

            _httpClient.DefaultRequestHeaders.Add("User-Agent", "korenet/1.0");
        }

        private async Task EnsureAuthenticatedAsync()
        {
            if (_authToken != null && DateTime.UtcNow < _tokenExpiry)
            {
                return;
            }

            var authResult = await AuthenticateAsync();
            if (!authResult.Success)
            {
                throw new InvalidOperationException($"Currency Cloud authentication failed: {authResult.Error}");
            }
        }

        public async Task<CurrencyCloudAuthResult> AuthenticateAsync()
        {
            try
            {
                _logger.LogInformation("Authenticating with Currency Cloud API");

                var urlsToTry = _allowSandboxFallback
                    ? new[] { _baseUrl, _fallbackUrl }
                    : new[] { _baseUrl };

                foreach (var baseUrl in urlsToTry)
                {
                    try
                    {
                        var isFallback = baseUrl != _baseUrl;

                        // Use separate credentials for fallback/sandbox to avoid leaking production secrets
                        var loginId = isFallback && !string.IsNullOrEmpty(_fallbackLoginId) ? _fallbackLoginId : _loginId;
                        var apiKey = isFallback && !string.IsNullOrEmpty(_fallbackApiKey) ? _fallbackApiKey : _apiKey;

                        if (isFallback && string.IsNullOrEmpty(_fallbackLoginId))
                        {
                            _logger.LogWarning("No separate FallbackLoginId configured — using primary credentials for sandbox endpoint. " +
                                "Configure CurrencyCloud:FallbackLoginId and CurrencyCloud:FallbackApiKey to avoid sending production credentials to sandbox.");
                        }

                        var authPayload = new Dictionary<string, string>
                        {
                            { "login_id", loginId },
                            { "api_key", apiKey }
                        };

                        _logger.LogInformation("Trying Currency Cloud authentication at {BaseUrl}", baseUrl);
                        var content = new FormUrlEncodedContent(authPayload);
                        var response = await _httpClient.PostAsync($"{baseUrl}/v2/authenticate/api", content);
                        var responseContent = await response.Content.ReadAsStringAsync();

                        if (response.IsSuccessStatusCode)
                        {
                            var authResponse = JsonSerializer.Deserialize<JsonElement>(responseContent);
                            _authToken = authResponse.GetProperty("auth_token").GetString();
                            _tokenExpiry = DateTime.UtcNow.AddMinutes(25);
                            _activeBaseUrl = baseUrl;

                            _httpClient.DefaultRequestHeaders.Remove("X-Auth-Token");
                            _httpClient.DefaultRequestHeaders.Add("X-Auth-Token", _authToken);

                            _resolvedEnvironment = baseUrl == _baseUrl ? "production" : "demo";
                            var isSandbox = _resolvedEnvironment != "production";

                            await _auditTrail.LogAsync("CurrencyCloudAuthentication", new
                            {
                                loginId = _loginId,
                                environment = _resolvedEnvironment,
                                isSandbox,
                                baseUrl,
                                timestamp = DateTime.UtcNow
                            });

                            if (isSandbox)
                            {
                                _logger.LogWarning("Currency Cloud authenticated on SANDBOX/DEMO ({BaseUrl}) - financial operations will NOT move real funds", baseUrl);
                            }
                            else
                            {
                                _logger.LogInformation("Currency Cloud authentication successful on PRODUCTION ({BaseUrl})", baseUrl);
                            }

                            return new CurrencyCloudAuthResult
                            {
                                Success = true,
                                AuthToken = _authToken,
                                ExpiresAt = _tokenExpiry,
                                ResolvedEnvironment = _resolvedEnvironment,
                                IsSandbox = isSandbox
                            };
                        }

                        _logger.LogWarning("Currency Cloud authentication failed at {BaseUrl}: {StatusCode} - {Content}", baseUrl, response.StatusCode, responseContent);
                    }
                    catch (Exception urlEx)
                    {
                        _logger.LogWarning(urlEx, "Currency Cloud connection error at {BaseUrl}", baseUrl);
                    }
                }

                _logger.LogError("Currency Cloud authentication failed on all environments");
                return new CurrencyCloudAuthResult { Success = false, Error = "Authentication failed on all environments (production and fallback)" };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error authenticating with Currency Cloud");
                return new CurrencyCloudAuthResult { Success = false, Error = ex.Message };
            }
        }

        public async Task<CurrencyCloudBalanceResult> GetBalancesAsync()
        {
            try
            {
                await EnsureAuthenticatedAsync();

                var response = await _httpClient.GetAsync($"{_activeBaseUrl}/v2/balances/find");
                var responseContent = await response.Content.ReadAsStringAsync();

                if (!response.IsSuccessStatusCode)
                {
                    _logger.LogError("Currency Cloud get balances failed: {StatusCode} - {Content}", response.StatusCode, responseContent);
                    return new CurrencyCloudBalanceResult { Success = false, Error = $"Get balances failed: {response.StatusCode}" };
                }

                var balancesResponse = JsonSerializer.Deserialize<JsonElement>(responseContent);
                var balances = new List<CurrencyCloudBalance>();

                if (balancesResponse.TryGetProperty("balances", out var balancesArray))
                {
                    foreach (var balance in balancesArray.EnumerateArray())
                    {
                        balances.Add(new CurrencyCloudBalance
                        {
                            Id = balance.GetProperty("id").GetString() ?? "",
                            Currency = balance.GetProperty("currency").GetString() ?? "",
                            Amount = balance.GetProperty("amount").GetDecimal()
                        });
                    }
                }

                return new CurrencyCloudBalanceResult
                {
                    Success = true,
                    Balances = balances
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting Currency Cloud balances");
                return new CurrencyCloudBalanceResult { Success = false, Error = ex.Message };
            }
        }

        public async Task<CurrencyCloudBalanceResult> GetBalanceAsync(string currency)
        {
            try
            {
                await EnsureAuthenticatedAsync();

                var response = await _httpClient.GetAsync($"{_activeBaseUrl}/v2/balances/{currency}");
                var responseContent = await response.Content.ReadAsStringAsync();

                if (!response.IsSuccessStatusCode)
                {
                    _logger.LogError("Currency Cloud get balance failed: {StatusCode} - {Content}", response.StatusCode, responseContent);
                    return new CurrencyCloudBalanceResult { Success = false, Error = $"Get balance failed: {response.StatusCode}" };
                }

                var balanceResponse = JsonSerializer.Deserialize<JsonElement>(responseContent);
                var balance = new CurrencyCloudBalance
                {
                    Id = balanceResponse.GetProperty("id").GetString() ?? "",
                    Currency = balanceResponse.GetProperty("currency").GetString() ?? "",
                    Amount = balanceResponse.GetProperty("amount").GetDecimal()
                };

                return new CurrencyCloudBalanceResult
                {
                    Success = true,
                    Balances = new List<CurrencyCloudBalance> { balance }
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting Currency Cloud balance for {Currency}", currency);
                return new CurrencyCloudBalanceResult { Success = false, Error = ex.Message };
            }
        }

        public async Task<CurrencyCloudQuoteResult> GetQuoteAsync(string buyCurrency, string sellCurrency, decimal amount, string fixedSide)
        {
            try
            {
                await EnsureAuthenticatedAsync();

                var quotePayload = new Dictionary<string, string>
                {
                    { "buy_currency", buyCurrency },
                    { "sell_currency", sellCurrency },
                    { "amount", amount.ToString("F2") },
                    { "fixed_side", fixedSide }
                };

                var content = new FormUrlEncodedContent(quotePayload);
                var response = await _httpClient.PostAsync($"{_activeBaseUrl}/v2/rates/detailed", content);
                var responseContent = await response.Content.ReadAsStringAsync();

                if (!response.IsSuccessStatusCode)
                {
                    _logger.LogError("Currency Cloud quote failed: {StatusCode} - {Content}", response.StatusCode, responseContent);
                    return new CurrencyCloudQuoteResult { Success = false, Error = $"Quote failed: {response.StatusCode}" };
                }

                var quoteResponse = JsonSerializer.Deserialize<JsonElement>(responseContent);

                return new CurrencyCloudQuoteResult
                {
                    Success = true,
                    BuyCurrency = buyCurrency,
                    SellCurrency = sellCurrency,
                    ClientBuyAmount = quoteResponse.TryGetProperty("client_buy_amount", out var buyAmt) ? buyAmt.GetDecimal() : 0,
                    ClientSellAmount = quoteResponse.TryGetProperty("client_sell_amount", out var sellAmt) ? sellAmt.GetDecimal() : 0,
                    CoreRate = quoteResponse.TryGetProperty("core_rate", out var coreRate) ? coreRate.GetDecimal() : 0,
                    ClientRate = quoteResponse.TryGetProperty("client_rate", out var clientRate) ? clientRate.GetDecimal() : 0
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting Currency Cloud quote");
                return new CurrencyCloudQuoteResult { Success = false, Error = ex.Message };
            }
        }

        public async Task<CurrencyCloudConversionResult> CreateConversionAsync(CurrencyCloudConversionRequest request)
        {
            try
            {
                await EnsureAuthenticatedAsync();

                if (_resolvedEnvironment != "production")
                {
                    _logger.LogError("Refusing to create conversion on sandbox environment ({Environment}). " +
                        "Sandbox conversions do not move real funds. Fix production credentials or set AllowSandboxFallback to false.",
                        _resolvedEnvironment);
                    return new CurrencyCloudConversionResult
                    {
                        Success = false,
                        Error = $"Conversion rejected: authenticated against sandbox environment ({_resolvedEnvironment}). No real funds would be converted."
                    };
                }

                _logger.LogInformation("Creating Currency Cloud conversion: {SellCurrency} to {BuyCurrency} for {Amount}",
                    request.SellCurrency, request.BuyCurrency, request.Amount);

                var conversionPayload = new Dictionary<string, string>
                {
                    { "buy_currency", request.BuyCurrency },
                    { "sell_currency", request.SellCurrency },
                    { "amount", request.Amount.ToString("F2") },
                    { "fixed_side", request.FixedSide },
                    { "term_agreement", "true" }
                };

                if (!string.IsNullOrEmpty(request.Reason))
                {
                    conversionPayload["reason"] = request.Reason;
                }

                var content = new FormUrlEncodedContent(conversionPayload);
                var response = await _httpClient.PostAsync($"{_activeBaseUrl}/v2/conversions/create", content);
                var responseContent = await response.Content.ReadAsStringAsync();

                if (!response.IsSuccessStatusCode)
                {
                    _logger.LogError("Currency Cloud conversion failed: {StatusCode} - {Content}", response.StatusCode, responseContent);
                    return new CurrencyCloudConversionResult { Success = false, Error = $"Conversion failed: {response.StatusCode} - {responseContent}" };
                }

                var conversionResponse = JsonSerializer.Deserialize<JsonElement>(responseContent);
                var conversionId = conversionResponse.GetProperty("id").GetString();

                await _auditTrail.LogAsync("CurrencyCloudConversion", new
                {
                    conversionId,
                    buyCurrency = request.BuyCurrency,
                    sellCurrency = request.SellCurrency,
                    amount = request.Amount,
                    fixedSide = request.FixedSide
                });

                _logger.LogInformation("Currency Cloud conversion created successfully: {ConversionId}", conversionId);

                return new CurrencyCloudConversionResult
                {
                    Success = true,
                    ConversionId = conversionId ?? "",
                    BuyCurrency = request.BuyCurrency,
                    SellCurrency = request.SellCurrency,
                    BuyAmount = conversionResponse.TryGetProperty("client_buy_amount", out var buyAmt) ? buyAmt.GetDecimal() : 0,
                    SellAmount = conversionResponse.TryGetProperty("client_sell_amount", out var sellAmt) ? sellAmt.GetDecimal() : 0,
                    Status = conversionResponse.TryGetProperty("status", out var status) ? status.GetString() ?? "" : ""
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error creating Currency Cloud conversion");
                return new CurrencyCloudConversionResult { Success = false, Error = ex.Message };
            }
        }

        public async Task<CurrencyCloudBeneficiaryResult> CreateBeneficiaryAsync(CurrencyCloudBeneficiaryRequest request)
        {
            try
            {
                await EnsureAuthenticatedAsync();

                if (_resolvedEnvironment != "production")
                {
                    _logger.LogError("Refusing to create beneficiary on sandbox environment ({Environment}). " +
                        "Sandbox beneficiaries are not usable for real payments.",
                        _resolvedEnvironment);
                    return new CurrencyCloudBeneficiaryResult
                    {
                        Success = false,
                        Error = $"Beneficiary creation rejected: authenticated against sandbox environment ({_resolvedEnvironment})."
                    };
                }

                _logger.LogInformation("Creating Currency Cloud beneficiary: {Name} in {Currency}",
                    request.BeneficiaryName, request.Currency);

                var beneficiaryPayload = new Dictionary<string, string>
                {
                    { "bank_account_holder_name", request.BeneficiaryName },
                    { "bank_country", request.BankCountry },
                    { "currency", request.Currency },
                    { "name", request.BeneficiaryName }
                };

                if (!string.IsNullOrEmpty(request.Iban))
                {
                    beneficiaryPayload["iban"] = request.Iban;
                }

                if (!string.IsNullOrEmpty(request.BicSwift))
                {
                    beneficiaryPayload["bic_swift"] = request.BicSwift;
                }

                if (!string.IsNullOrEmpty(request.AccountNumber))
                {
                    beneficiaryPayload["account_number"] = request.AccountNumber;
                }

                if (!string.IsNullOrEmpty(request.RoutingCodeType1))
                {
                    beneficiaryPayload["routing_code_type_1"] = request.RoutingCodeType1;
                    beneficiaryPayload["routing_code_value_1"] = request.RoutingCodeValue1 ?? "";
                }

                if (!string.IsNullOrEmpty(request.BeneficiaryAddress))
                {
                    beneficiaryPayload["beneficiary_address"] = request.BeneficiaryAddress;
                }

                if (!string.IsNullOrEmpty(request.BeneficiaryCity))
                {
                    beneficiaryPayload["beneficiary_city"] = request.BeneficiaryCity;
                }

                if (!string.IsNullOrEmpty(request.BeneficiaryCountry))
                {
                    beneficiaryPayload["beneficiary_country"] = request.BeneficiaryCountry;
                }

                var content = new FormUrlEncodedContent(beneficiaryPayload);
                var response = await _httpClient.PostAsync($"{_activeBaseUrl}/v2/beneficiaries/create", content);
                var responseContent = await response.Content.ReadAsStringAsync();

                if (!response.IsSuccessStatusCode)
                {
                    _logger.LogError("Currency Cloud beneficiary creation failed: {StatusCode} - {Content}", response.StatusCode, responseContent);
                    return new CurrencyCloudBeneficiaryResult { Success = false, Error = $"Beneficiary creation failed: {response.StatusCode} - {responseContent}" };
                }

                var beneficiaryResponse = JsonSerializer.Deserialize<JsonElement>(responseContent);
                var beneficiaryId = beneficiaryResponse.GetProperty("id").GetString();

                await _auditTrail.LogAsync("CurrencyCloudBeneficiaryCreated", new
                {
                    beneficiaryId,
                    beneficiaryName = request.BeneficiaryName,
                    currency = request.Currency,
                    bankCountry = request.BankCountry
                });

                _logger.LogInformation("Currency Cloud beneficiary created successfully: {BeneficiaryId}", beneficiaryId);

                return new CurrencyCloudBeneficiaryResult
                {
                    Success = true,
                    BeneficiaryId = beneficiaryId ?? "",
                    BeneficiaryName = request.BeneficiaryName,
                    Currency = request.Currency
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error creating Currency Cloud beneficiary");
                return new CurrencyCloudBeneficiaryResult { Success = false, Error = ex.Message };
            }
        }

        public async Task<CurrencyCloudTransferResult> CreatePaymentAsync(CurrencyCloudPaymentRequest request)
        {
            try
            {
                await EnsureAuthenticatedAsync();

                if (_resolvedEnvironment != "production")
                {
                    _logger.LogError("Refusing to create payment on sandbox environment ({Environment}). " +
                        "Sandbox payments do not move real funds. Fix production credentials or set AllowSandboxFallback to false.",
                        _resolvedEnvironment);
                    return new CurrencyCloudTransferResult
                    {
                        Success = false,
                        Error = $"Payment rejected: authenticated against sandbox environment ({_resolvedEnvironment}). No real funds would be transferred.",
                        Environment = _resolvedEnvironment,
                        IsSandbox = true
                    };
                }

                _logger.LogInformation("Creating Currency Cloud payment: {Amount} {Currency} to {BeneficiaryId}",
                    request.Amount, request.Currency, request.BeneficiaryId);

                var paymentPayload = new Dictionary<string, string>
                {
                    { "currency", request.Currency },
                    { "beneficiary_id", request.BeneficiaryId },
                    { "amount", request.Amount.ToString("F2") },
                    { "reason", request.Reason ?? "Payment" },
                    { "reference", request.Reference ?? $"KORENET-{DateTime.UtcNow:yyyyMMddHHmmss}" }
                };

                if (!string.IsNullOrEmpty(request.PaymentType))
                {
                    paymentPayload["payment_type"] = request.PaymentType;
                }

                if (request.PaymentDate.HasValue)
                {
                    paymentPayload["payment_date"] = request.PaymentDate.Value.ToString("yyyy-MM-dd");
                }

                var content = new FormUrlEncodedContent(paymentPayload);
                var response = await _httpClient.PostAsync($"{_activeBaseUrl}/v2/payments/create", content);
                var responseContent = await response.Content.ReadAsStringAsync();

                if (!response.IsSuccessStatusCode)
                {
                    _logger.LogError("Currency Cloud payment failed: {StatusCode} - {Content}", response.StatusCode, responseContent);
                    return new CurrencyCloudTransferResult { Success = false, Error = $"Payment failed: {response.StatusCode} - {responseContent}" };
                }

                var paymentResponse = JsonSerializer.Deserialize<JsonElement>(responseContent);
                var paymentId = paymentResponse.GetProperty("id").GetString();

                await _auditTrail.LogAsync("CurrencyCloudPayment", new
                {
                    paymentId,
                    beneficiaryId = request.BeneficiaryId,
                    amount = request.Amount,
                    currency = request.Currency,
                    reference = request.Reference
                });

                _logger.LogInformation("Currency Cloud payment created successfully: {PaymentId}", paymentId);

                return new CurrencyCloudTransferResult
                {
                    Success = true,
                    PaymentId = paymentId ?? "",
                    Amount = request.Amount,
                    Currency = request.Currency,
                    Status = paymentResponse.TryGetProperty("status", out var status) ? status.GetString() ?? "" : "",
                    Reference = request.Reference ?? "",
                    Environment = _resolvedEnvironment,
                    IsSandbox = _resolvedEnvironment != "production"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error creating Currency Cloud payment");

                await _auditTrail.LogAsync("CurrencyCloudPaymentError", new
                {
                    beneficiaryId = request.BeneficiaryId,
                    amount = request.Amount,
                    currency = request.Currency,
                    error = ex.Message
                });

                return new CurrencyCloudTransferResult { Success = false, Error = ex.Message };
            }
        }
    }

    public class CurrencyCloudAuthResult
    {
        public bool Success { get; set; }
        public string AuthToken { get; set; } = string.Empty;
        public DateTime ExpiresAt { get; set; }
        public string ResolvedEnvironment { get; set; } = "production";
        public bool IsSandbox { get; set; }
        public string Error { get; set; } = string.Empty;
    }

    public class CurrencyCloudBalance
    {
        public string Id { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public decimal Amount { get; set; }
    }

    public class CurrencyCloudBalanceResult
    {
        public bool Success { get; set; }
        public List<CurrencyCloudBalance> Balances { get; set; } = new();
        public string Error { get; set; } = string.Empty;
    }

    public class CurrencyCloudQuoteResult
    {
        public bool Success { get; set; }
        public string BuyCurrency { get; set; } = string.Empty;
        public string SellCurrency { get; set; } = string.Empty;
        public decimal ClientBuyAmount { get; set; }
        public decimal ClientSellAmount { get; set; }
        public decimal CoreRate { get; set; }
        public decimal ClientRate { get; set; }
        public string Error { get; set; } = string.Empty;
    }

    public class CurrencyCloudConversionRequest
    {
        public string BuyCurrency { get; set; } = string.Empty;
        public string SellCurrency { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string FixedSide { get; set; } = "buy";
        public string? Reason { get; set; }
    }

    public class CurrencyCloudConversionResult
    {
        public bool Success { get; set; }
        public string ConversionId { get; set; } = string.Empty;
        public string BuyCurrency { get; set; } = string.Empty;
        public string SellCurrency { get; set; } = string.Empty;
        public decimal BuyAmount { get; set; }
        public decimal SellAmount { get; set; }
        public string Status { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
    }

    public class CurrencyCloudBeneficiaryRequest
    {
        public string BeneficiaryName { get; set; } = string.Empty;
        public string BankCountry { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public string? Iban { get; set; }
        public string? BicSwift { get; set; }
        public string? AccountNumber { get; set; }
        public string? RoutingCodeType1 { get; set; }
        public string? RoutingCodeValue1 { get; set; }
        public string? BeneficiaryAddress { get; set; }
        public string? BeneficiaryCity { get; set; }
        public string? BeneficiaryCountry { get; set; }
    }

    public class CurrencyCloudBeneficiaryResult
    {
        public bool Success { get; set; }
        public string BeneficiaryId { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public string Error { get; set; } = string.Empty;
    }

    public class CurrencyCloudPaymentRequest
    {
        public string BeneficiaryId { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string? Reason { get; set; }
        public string? Reference { get; set; }
        public string? PaymentType { get; set; }
        public DateTime? PaymentDate { get; set; }
    }

    public class CurrencyCloudTransferResult
    {
        public bool Success { get; set; }
        public string PaymentId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Reference { get; set; } = string.Empty;
        public string Environment { get; set; } = "production";
        public bool IsSandbox { get; set; }
        public string Error { get; set; } = string.Empty;
    }
}
