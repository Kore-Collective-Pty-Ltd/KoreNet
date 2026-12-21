using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Net.Http.Headers;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    public interface ISpectraCoinService
    {
        Task<string> GetAccessTokenAsync(CancellationToken ct = default);
        Task<SpectraCoinOrderResult> CreateOrderAsync(string payCurrency, decimal payAmount, string receiveCurrency, string callbackUrl, string description, CancellationToken ct = default);
        Task<SpectraCoinOrderStatus> GetOrderStatusAsync(string merchantApiId, string orderId, CancellationToken ct = default);
        Task<SpectraCoinWithdrawalResult> WithdrawCryptoAsync(string accountId, string currencyCode, string networkCode, string toAddress, decimal amount, string? approvalRequestId = null, string? transactionId = null, CancellationToken ct = default);
        Task<SpectraCoinAccount[]> GetAccountsAsync(CancellationToken ct = default);
        Task<SpectraCoinExchangeRate> GetExchangeRateAsync(string fromCurrency, string toCurrency, CancellationToken ct = default);
    }

    /// <summary>
    /// Production SpectraCoin service.
    /// Authentication: OAuth2 client_credentials → Bearer token (preferred) OR HMAC-SHA256 API-key fallback.
    /// Base URL: https://spectrocoin.com/api/public
    /// Docs: https://spectrocoin.com/en/api
    /// Config keys: Blockchain:Spectrocoin:BaseUrl, Blockchain:Spectrocoin:ClientId,
    ///              Blockchain:Spectrocoin:ClientSecret, Blockchain:Spectrocoin:AccountId,
    ///              Blockchain:Spectrocoin:MerchantApiId, Blockchain:Spectrocoin:ApiKey,
    ///              Blockchain:Spectrocoin:ApiSecret
    /// </summary>
    public sealed class SpectraCoinService : ISpectraCoinService
    {
        private readonly HttpClient _httpClient;
        private readonly ILogger<SpectraCoinService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly string _baseUrl;
        private readonly string? _clientId;
        private readonly string? _clientSecret;
        private readonly string? _accountId;
        private readonly string? _merchantApiId;
        private readonly string? _apiKey;
        private readonly string? _apiSecret;
        private readonly ICryptoWithdrawalApprovalGate _approvalGate;

        // Simple in-memory token cache
        private string? _cachedToken;
        private DateTime _tokenExpiry = DateTime.MinValue;
        private readonly SemaphoreSlim _tokenLock = new(1, 1);

        private const int TokenRefreshBufferSeconds = 60;

        public SpectraCoinService(HttpClient httpClient, ILogger<SpectraCoinService> logger,
            IAuditTrail auditTrail, IConfiguration configuration,
            ICryptoWithdrawalApprovalGate approvalGate)
        {
            _httpClient = httpClient;
            _logger = logger;
            _auditTrail = auditTrail;
            _approvalGate = approvalGate;
            _baseUrl = (configuration["Blockchain:Spectrocoin:BaseUrl"]
                ?? Environment.GetEnvironmentVariable("SPECTROCOIN_BASE_URL")
                ?? "https://spectrocoin.com/api/public").TrimEnd('/');
            _clientId = configuration["Blockchain:Spectrocoin:ClientId"]
                ?? Environment.GetEnvironmentVariable("SPECTROCOIN_CLIENT_ID");
            _clientSecret = configuration["Blockchain:Spectrocoin:ClientSecret"]
                ?? Environment.GetEnvironmentVariable("SPECTROCOIN_CLIENT_SECRET");
            _accountId = configuration["Blockchain:Spectrocoin:AccountId"]
                ?? Environment.GetEnvironmentVariable("SPECTROCOIN_ACCOUNT_ID");
            _merchantApiId = configuration["Blockchain:Spectrocoin:MerchantApiId"]
                ?? Environment.GetEnvironmentVariable("SPECTROCOIN_MERCHANT_API_ID");
            _apiKey = configuration["Blockchain:Spectrocoin:ApiKey"]
                ?? Environment.GetEnvironmentVariable("SPECTROCOIN_API_KEY");
            _apiSecret = configuration["Blockchain:Spectrocoin:ApiSecret"]
                ?? Environment.GetEnvironmentVariable("SPECTROCOIN_API_SECRET");
        }

        /// <summary>Obtain or return cached OAuth2 Bearer token.</summary>
        public async Task<string> GetAccessTokenAsync(CancellationToken ct = default)
        {
            await _tokenLock.WaitAsync(ct);
            try
            {
                if (!string.IsNullOrEmpty(_cachedToken) && DateTime.UtcNow < _tokenExpiry)
                    return _cachedToken;

                if (string.IsNullOrEmpty(_clientId) || string.IsNullOrEmpty(_clientSecret))
                    throw new InvalidOperationException(
                        "SpectraCoin ClientId/ClientSecret not configured. Set Blockchain:Spectrocoin:ClientId and Blockchain:Spectrocoin:ClientSecret.");

                _logger.LogInformation("SpectraCoin: requesting OAuth2 access token");

                var tokenUrl = $"{_baseUrl}/oauth/token";
                using var req = new HttpRequestMessage(HttpMethod.Post, tokenUrl);
                req.Content = new FormUrlEncodedContent(new Dictionary<string, string>
                {
                    ["grant_type"] = "client_credentials",
                    ["client_id"] = _clientId,
                    ["client_secret"] = _clientSecret
                });

                var resp = await _httpClient.SendAsync(req, ct);
                var body = await resp.Content.ReadAsStringAsync(ct);

                if (!resp.IsSuccessStatusCode)
                {
                    await _auditTrail.LogAsync("SpectraCoin.TokenError",
                        new { statusCode = (int)resp.StatusCode, body });
                    throw new HttpRequestException(
                        $"SpectraCoin token request failed {(int)resp.StatusCode}: {body}");
                }

                var json = JsonSerializer.Deserialize<JsonElement>(body);
                var token = json.GetProperty("access_token").GetString()
                    ?? throw new InvalidOperationException("SpectraCoin: access_token missing in response");
                var expiresIn = json.TryGetProperty("expires_in", out var ex) ? ex.GetInt32() : 3600;

                _cachedToken = token;
                _tokenExpiry = DateTime.UtcNow.AddSeconds(expiresIn - TokenRefreshBufferSeconds);

                _logger.LogInformation("SpectraCoin: access token obtained, expires in {ExpiresIn}s", expiresIn);
                await _auditTrail.LogAsync("SpectraCoin.TokenObtained",
                    new { expiresIn, expiry = _tokenExpiry });

                return token;
            }
            finally
            {
                _tokenLock.Release();
            }
        }

        /// <summary>Create a merchant payment order (invoice).</summary>
        public async Task<SpectraCoinOrderResult> CreateOrderAsync(string payCurrency, decimal payAmount,
            string receiveCurrency, string callbackUrl, string description,
            CancellationToken ct = default)
        {
            var orderId = $"SC-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            _logger.LogInformation("SpectraCoin: creating order {OrderId} — {Amount} {Pay} → {Receive}",
                orderId, payAmount, payCurrency, receiveCurrency);

            try
            {
                var token = await GetAccessTokenAsync(ct);
                var merchantApiId = _merchantApiId
                    ?? throw new InvalidOperationException(
                        "SpectraCoin MerchantApiId not configured. Set Blockchain:Spectrocoin:MerchantApiId.");

                var payload = JsonSerializer.Serialize(new
                {
                    orderId,
                    payCurrency = payCurrency.ToUpperInvariant(),
                    payAmount,
                    receiveCurrency = receiveCurrency.ToUpperInvariant(),
                    description,
                    callbackUrl,
                    successUrl = callbackUrl,
                    failureUrl = callbackUrl
                });

                using var req = new HttpRequestMessage(HttpMethod.Post,
                    $"{_baseUrl}/{merchantApiId}/create-order");
                req.Headers.Authorization = new AuthenticationHeaderValue("Bearer", token);
                req.Content = new StringContent(payload, Encoding.UTF8, "application/json");

                var resp = await _httpClient.SendAsync(req, ct);
                var body = await resp.Content.ReadAsStringAsync(ct);

                await _auditTrail.LogAsync("SpectraCoin.CreateOrder",
                    new { orderId, payCurrency, payAmount, receiveCurrency,
                          statusCode = (int)resp.StatusCode });

                if (!resp.IsSuccessStatusCode)
                    throw new HttpRequestException(
                        $"SpectraCoin CreateOrder failed {(int)resp.StatusCode}: {body}");

                var json = JsonSerializer.Deserialize<JsonElement>(body);
                return new SpectraCoinOrderResult
                {
                    OrderId = json.TryGetProperty("orderId", out var oid) ? oid.GetString() ?? orderId : orderId,
                    DepositAddress = json.TryGetProperty("depositAddress", out var da) ? da.GetString() ?? string.Empty : string.Empty,
                    PayAmount = payAmount,
                    PayCurrency = payCurrency.ToUpperInvariant(),
                    ReceiveCurrency = receiveCurrency.ToUpperInvariant(),
                    PaymentUrl = json.TryGetProperty("redirectUrl", out var ru) ? ru.GetString() ?? string.Empty : string.Empty,
                    Status = json.TryGetProperty("status", out var st) ? st.GetString() ?? "PENDING" : "PENDING",
                    CreatedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "SpectraCoin CreateOrder failed: {OrderId}", orderId);
                throw;
            }
        }

        /// <summary>Get merchant order status.</summary>
        public async Task<SpectraCoinOrderStatus> GetOrderStatusAsync(string merchantApiId,
            string orderId, CancellationToken ct = default)
        {
            _logger.LogInformation("SpectraCoin: fetching order status {OrderId}", orderId);
            var token = await GetAccessTokenAsync(ct);
            var apiId = merchantApiId ?? _merchantApiId
                ?? throw new InvalidOperationException("SpectraCoin MerchantApiId not configured.");

            using var req = new HttpRequestMessage(HttpMethod.Get,
                $"{_baseUrl}/{apiId}/order/{orderId}");
            req.Headers.Authorization = new AuthenticationHeaderValue("Bearer", token);

            var resp = await _httpClient.SendAsync(req, ct);
            var body = await resp.Content.ReadAsStringAsync(ct);

            if (!resp.IsSuccessStatusCode)
                throw new HttpRequestException(
                    $"SpectraCoin GetOrderStatus failed {(int)resp.StatusCode}: {body}");

            var json = JsonSerializer.Deserialize<JsonElement>(body);
            await _auditTrail.LogAsync("SpectraCoin.GetOrderStatus",
                new { orderId, statusCode = (int)resp.StatusCode });

            return new SpectraCoinOrderStatus
            {
                OrderId = orderId,
                Status = json.TryGetProperty("status", out var s) ? s.GetString() ?? "UNKNOWN" : "UNKNOWN",
                PaidAmount = json.TryGetProperty("receivedAmount", out var ra) ? ra.GetDecimal() : 0m,
                RetrievedAt = DateTime.UtcNow
            };
        }

        /// <summary>
        /// Withdraw crypto from a SpectraCoin account to an on-chain address.
        /// Sits behind the same maker-checker gate as the vault relay: the
        /// approval must match account, asset, network, amount and destination
        /// exactly and is consumed before SpectraCoin is contacted. A refused
        /// gate throws <see cref="CryptoWithdrawalApprovalRefusedException"/> —
        /// nothing is sent.
        /// </summary>
        public async Task<SpectraCoinWithdrawalResult> WithdrawCryptoAsync(string accountId,
            string currencyCode, string networkCode, string toAddress, decimal amount,
            string? approvalRequestId = null, string? transactionId = null,
            CancellationToken ct = default)
        {
            _logger.LogInformation("SpectraCoin: withdrawal {Amount} {Currency}/{Network} → {Address}",
                amount, currencyCode, networkCode, toAddress);

            var acctId = accountId ?? _accountId
                ?? throw new InvalidOperationException("SpectraCoin AccountId not configured.");

            // Exchange credentials are validated before an approval is consumed —
            // a misconfigured deployment must not burn a maker-checker approval.
            if (string.IsNullOrEmpty(_clientId) || string.IsNullOrEmpty(_clientSecret))
                throw new InvalidOperationException(
                    "SpectraCoin ClientId/ClientSecret not configured. Set Blockchain:Spectrocoin:ClientId and Blockchain:Spectrocoin:ClientSecret.");

            var gateDecision = await _approvalGate.AuthorizeAndConsumeAsync(
                new CryptoWithdrawalApprovalClaim(
                    approvalRequestId,
                    acctId,
                    CryptoWithdrawalApprovalGate.NormalizeAsset(currencyCode),
                    amount,
                    toAddress,
                    transactionId ?? string.Empty,
                    CryptoWithdrawalApprovalGate.NormalizeNetwork(networkCode),
                    CryptoWithdrawalApprovalGate.SpectraCoinVenue),
                ct);
            if (!gateDecision.Authorized)
            {
                await _auditTrail.LogAsync("SpectraCoin.WithdrawalApprovalRefused", new
                {
                    approvalRequestId = gateDecision.ApprovalRequestId,
                    code = gateDecision.Code,
                    accountId = acctId,
                    currencyCode,
                    networkCode,
                    amount
                });
                throw new CryptoWithdrawalApprovalRefusedException(gateDecision);
            }

            var token = await GetAccessTokenAsync(ct);

            var payload = JsonSerializer.Serialize(new
            {
                accountId = acctId,
                currencyCode = currencyCode.ToUpperInvariant(),
                networkCode = networkCode.ToUpperInvariant(),
                receivers = new[] { new { address = toAddress, amount } }
            });

            using var req = new HttpRequestMessage(HttpMethod.Post, $"{_baseUrl}/withdrawals/crypto");
            req.Headers.Authorization = new AuthenticationHeaderValue("Bearer", token);
            req.Content = new StringContent(payload, Encoding.UTF8, "application/json");

            var resp = await _httpClient.SendAsync(req, ct);
            var body = await resp.Content.ReadAsStringAsync(ct);

            await _auditTrail.LogAsync("SpectraCoin.WithdrawCrypto",
                new { accountId = acctId, currencyCode, networkCode, toAddress, amount,
                      statusCode = (int)resp.StatusCode });

            if (!resp.IsSuccessStatusCode)
                throw new HttpRequestException(
                    $"SpectraCoin withdrawal failed {(int)resp.StatusCode}: {body}");

            var json = JsonSerializer.Deserialize<JsonElement>(body);
            var txId = (json.TryGetProperty("transactionHash", out var h1) ? h1.GetString() : null)
                    ?? (json.TryGetProperty("withdrawalId", out var h2) ? h2.GetString() : null)
                    ?? (json.TryGetProperty("id", out var h3) ? h3.GetString() : null)
                    ?? throw new InvalidOperationException("SpectraCoin withdrawal: no transaction ID in response");

            _logger.LogInformation("SpectraCoin withdrawal submitted: {TxId}", txId);
            return new SpectraCoinWithdrawalResult
            {
                WithdrawalId = txId,
                Currency = currencyCode.ToUpperInvariant(),
                Network = networkCode.ToUpperInvariant(),
                ToAddress = toAddress,
                Amount = amount,
                Status = json.TryGetProperty("status", out var st) ? st.GetString() ?? "PENDING" : "PENDING",
                CreatedAt = DateTime.UtcNow
            };
        }

        /// <summary>List SpectraCoin accounts / wallets.</summary>
        public async Task<SpectraCoinAccount[]> GetAccountsAsync(CancellationToken ct = default)
        {
            var token = await GetAccessTokenAsync(ct);
            using var req = new HttpRequestMessage(HttpMethod.Get, $"{_baseUrl}/accounts");
            req.Headers.Authorization = new AuthenticationHeaderValue("Bearer", token);

            var resp = await _httpClient.SendAsync(req, ct);
            var body = await resp.Content.ReadAsStringAsync(ct);

            if (!resp.IsSuccessStatusCode)
                throw new HttpRequestException($"SpectraCoin GetAccounts failed {(int)resp.StatusCode}: {body}");

            var json = JsonSerializer.Deserialize<JsonElement>(body);
            var list = new List<SpectraCoinAccount>();
            var arr = json.ValueKind == JsonValueKind.Array ? json : (json.TryGetProperty("data", out var d) ? d : json);
            if (arr.ValueKind == JsonValueKind.Array)
            {
                foreach (var item in arr.EnumerateArray())
                {
                    list.Add(new SpectraCoinAccount
                    {
                        AccountId = item.TryGetProperty("id", out var id) ? id.GetString() ?? string.Empty : string.Empty,
                        Currency = item.TryGetProperty("currencyCode", out var cc) ? cc.GetString() ?? string.Empty : string.Empty,
                        Balance = item.TryGetProperty("balance", out var bal) ? bal.GetDecimal() : 0m,
                        AvailableBalance = item.TryGetProperty("availableBalance", out var ab) ? ab.GetDecimal() : 0m
                    });
                }
            }

            await _auditTrail.LogAsync("SpectraCoin.GetAccounts", new { count = list.Count });
            return list.ToArray();
        }

        /// <summary>Get exchange rate between two currencies.</summary>
        public async Task<SpectraCoinExchangeRate> GetExchangeRateAsync(string fromCurrency,
            string toCurrency, CancellationToken ct = default)
        {
            var token = await GetAccessTokenAsync(ct);
            var from = fromCurrency.ToUpperInvariant();
            var to = toCurrency.ToUpperInvariant();

            using var req = new HttpRequestMessage(HttpMethod.Get,
                $"{_baseUrl}/exchange-rates?fromCurrency={from}&toCurrency={to}");
            req.Headers.Authorization = new AuthenticationHeaderValue("Bearer", token);

            var resp = await _httpClient.SendAsync(req, ct);
            var body = await resp.Content.ReadAsStringAsync(ct);

            if (!resp.IsSuccessStatusCode)
                throw new HttpRequestException(
                    $"SpectraCoin GetExchangeRate failed {(int)resp.StatusCode}: {body}");

            var json = JsonSerializer.Deserialize<JsonElement>(body);
            var rate = json.TryGetProperty("rate", out var r) ? r.GetDecimal() :
                       json.TryGetProperty("exchangeRate", out var er) ? er.GetDecimal() : 0m;

            return new SpectraCoinExchangeRate
            {
                FromCurrency = from,
                ToCurrency = to,
                Rate = rate,
                RetrievedAt = DateTime.UtcNow
            };
        }
    }

    // ──────────── Result / model types ────────────

    public sealed class SpectraCoinOrderResult
    {
        public string OrderId { get; set; } = string.Empty;
        public string DepositAddress { get; set; } = string.Empty;
        public decimal PayAmount { get; set; }
        public string PayCurrency { get; set; } = string.Empty;
        public string ReceiveCurrency { get; set; } = string.Empty;
        public string PaymentUrl { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
    }

    public sealed class SpectraCoinOrderStatus
    {
        public string OrderId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public decimal PaidAmount { get; set; }
        public DateTime RetrievedAt { get; set; }
    }

    public sealed class SpectraCoinWithdrawalResult
    {
        public string WithdrawalId { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public string Network { get; set; } = string.Empty;
        public string ToAddress { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Status { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
    }

    public sealed class SpectraCoinAccount
    {
        public string AccountId { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public decimal Balance { get; set; }
        public decimal AvailableBalance { get; set; }
    }

    public sealed class SpectraCoinExchangeRate
    {
        public string FromCurrency { get; set; } = string.Empty;
        public string ToCurrency { get; set; } = string.Empty;
        public decimal Rate { get; set; }
        public DateTime RetrievedAt { get; set; }
    }
}
