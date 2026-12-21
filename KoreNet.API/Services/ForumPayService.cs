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
    public interface IForumPayService
    {
        Task<ForumPayRateResult> GetRateAsync(string currency, string cryptoCurrency, CancellationToken ct = default);
        Task<ForumPayPaymentResult> StartPaymentAsync(string currency, decimal amount, string cryptoCurrency, string orderId, string returnUrl, string cancelUrl, CancellationToken ct = default);
        Task<ForumPayPaymentStatus> CheckPaymentAsync(string paymentId, CancellationToken ct = default);
        Task<ForumPayPaymentStatus> CancelPaymentAsync(string paymentId, CancellationToken ct = default);
        Task<ForumPayRefundResult> RequestRefundAsync(string paymentId, string reason, CancellationToken ct = default);
        Task<ForumPayCurrency[]> GetCurrenciesAsync(CancellationToken ct = default);
    }

    /// <summary>
    /// Production ForumPay service — crypto payment gateway.
    /// Authentication: HMAC-SHA256 (API key + secret) via X-API-KEY and X-SIGNATURE headers.
    /// Base URL: https://api.forumpay.com/pay/v2
    /// Docs: https://forumpay.com/docs
    /// Config keys: ForumPay:ApiKey, ForumPay:ApiSecret, ForumPay:BaseUrl, ForumPay:PosId
    /// Env vars: FORUMPAY_API_KEY, FORUMPAY_API_SECRET, FORUMPAY_BASE_URL, FORUMPAY_POS_ID
    /// </summary>
    public sealed class ForumPayService : IForumPayService
    {
        private readonly HttpClient _httpClient;
        private readonly ILogger<ForumPayService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly string _baseUrl;
        private readonly string _apiKey;
        private readonly string _apiSecret;
        private readonly string _posId;

        public ForumPayService(HttpClient httpClient, ILogger<ForumPayService> logger,
            IAuditTrail auditTrail, IConfiguration configuration)
        {
            _httpClient = httpClient;
            _logger = logger;
            _auditTrail = auditTrail;
            _baseUrl = (configuration["ForumPay:BaseUrl"]
                ?? Environment.GetEnvironmentVariable("FORUMPAY_BASE_URL")
                ?? "https://api.forumpay.com/pay/v2").TrimEnd('/');
            _apiKey = configuration["ForumPay:ApiKey"]
                ?? Environment.GetEnvironmentVariable("FORUMPAY_API_KEY")
                ?? throw new InvalidOperationException(
                    "ForumPay API key not configured. Set ForumPay:ApiKey or FORUMPAY_API_KEY.");
            _apiSecret = configuration["ForumPay:ApiSecret"]
                ?? Environment.GetEnvironmentVariable("FORUMPAY_API_SECRET")
                ?? throw new InvalidOperationException(
                    "ForumPay API secret not configured. Set ForumPay:ApiSecret or FORUMPAY_API_SECRET.");
            _posId = configuration["ForumPay:PosId"]
                ?? Environment.GetEnvironmentVariable("FORUMPAY_POS_ID")
                ?? string.Empty;
        }

        /// <summary>Get crypto exchange rate for a fiat/crypto pair.</summary>
        public async Task<ForumPayRateResult> GetRateAsync(string currency, string cryptoCurrency,
            CancellationToken ct = default)
        {
            _logger.LogInformation("ForumPay: fetching rate {Currency}/{CryptoCurrency}", currency, cryptoCurrency);

            var path = $"/getRate?currency={Uri.EscapeDataString(currency.ToUpperInvariant())}&crypto_currency={Uri.EscapeDataString(cryptoCurrency.ToUpperInvariant())}";
            using var req = BuildRequest(HttpMethod.Get, path);

            var resp = await _httpClient.SendAsync(req, ct);
            var body = await resp.Content.ReadAsStringAsync(ct);

            if (!resp.IsSuccessStatusCode)
                throw new HttpRequestException($"ForumPay GetRate failed {(int)resp.StatusCode}: {body}");

            var json = JsonSerializer.Deserialize<JsonElement>(body);
            return new ForumPayRateResult
            {
                Currency = currency.ToUpperInvariant(),
                CryptoCurrency = cryptoCurrency.ToUpperInvariant(),
                Rate = json.TryGetProperty("rate", out var r) ? r.GetDecimal() : 0m,
                ExchangeRate = json.TryGetProperty("exchange_rate", out var er) ? er.GetDecimal() : 0m,
                NetworkFee = json.TryGetProperty("network_fee", out var nf) ? nf.GetDecimal() : 0m,
                WaitTime = json.TryGetProperty("wait_time", out var wt) ? wt.GetInt32() : 0,
                RetrievedAt = DateTime.UtcNow
            };
        }

        /// <summary>Start a ForumPay payment — returns a crypto address + amount for the customer to pay.</summary>
        public async Task<ForumPayPaymentResult> StartPaymentAsync(string currency, decimal amount,
            string cryptoCurrency, string orderId, string returnUrl, string cancelUrl,
            CancellationToken ct = default)
        {
            _logger.LogInformation(
                "ForumPay: starting payment order={OrderId} {Amount} {Currency} in {CryptoCurrency}",
                orderId, amount, currency, cryptoCurrency);

            var payload = JsonSerializer.Serialize(new
            {
                currency = currency.ToUpperInvariant(),
                amount = amount.ToString("F2"),
                crypto_currency = cryptoCurrency.ToUpperInvariant(),
                pos_id = _posId,
                order_id = orderId,
                return_url = returnUrl,
                cancel_url = cancelUrl
            });

            using var req = BuildRequest(HttpMethod.Post, "/startPayment", payload);
            var resp = await _httpClient.SendAsync(req, ct);
            var body = await resp.Content.ReadAsStringAsync(ct);

            await _auditTrail.LogAsync("ForumPay.StartPayment",
                new { orderId, amount, currency, cryptoCurrency, statusCode = (int)resp.StatusCode });

            if (!resp.IsSuccessStatusCode)
                throw new HttpRequestException($"ForumPay StartPayment failed {(int)resp.StatusCode}: {body}");

            var json = JsonSerializer.Deserialize<JsonElement>(body);
            return new ForumPayPaymentResult
            {
                PaymentId = json.TryGetProperty("payment_id", out var pid) ? pid.GetString() ?? string.Empty : string.Empty,
                Address = json.TryGetProperty("address", out var addr) ? addr.GetString() ?? string.Empty : string.Empty,
                CryptoAmount = json.TryGetProperty("crypto_amount", out var ca) ? ca.GetDecimal() : 0m,
                CryptoCurrency = cryptoCurrency.ToUpperInvariant(),
                FiatAmount = amount,
                FiatCurrency = currency.ToUpperInvariant(),
                OrderId = orderId,
                Status = json.TryGetProperty("status", out var st) ? st.GetString() ?? "WAITING" : "WAITING",
                ExpiresAt = DateTime.UtcNow.AddMinutes(15),
                CreatedAt = DateTime.UtcNow
            };
        }

        /// <summary>Check the status of an existing ForumPay payment.</summary>
        public async Task<ForumPayPaymentStatus> CheckPaymentAsync(string paymentId,
            CancellationToken ct = default)
        {
            _logger.LogInformation("ForumPay: checking payment {PaymentId}", paymentId);

            var path = $"/checkPayment?payment_id={Uri.EscapeDataString(paymentId)}";
            using var req = BuildRequest(HttpMethod.Get, path);

            var resp = await _httpClient.SendAsync(req, ct);
            var body = await resp.Content.ReadAsStringAsync(ct);

            if (!resp.IsSuccessStatusCode)
                throw new HttpRequestException($"ForumPay CheckPayment failed {(int)resp.StatusCode}: {body}");

            await _auditTrail.LogAsync("ForumPay.CheckPayment",
                new { paymentId, statusCode = (int)resp.StatusCode });

            var json = JsonSerializer.Deserialize<JsonElement>(body);
            return ParsePaymentStatus(json, paymentId);
        }

        /// <summary>Cancel a pending ForumPay payment.</summary>
        public async Task<ForumPayPaymentStatus> CancelPaymentAsync(string paymentId,
            CancellationToken ct = default)
        {
            _logger.LogInformation("ForumPay: cancelling payment {PaymentId}", paymentId);

            var payload = JsonSerializer.Serialize(new { payment_id = paymentId });
            using var req = BuildRequest(HttpMethod.Post, "/cancelPayment", payload);

            var resp = await _httpClient.SendAsync(req, ct);
            var body = await resp.Content.ReadAsStringAsync(ct);

            await _auditTrail.LogAsync("ForumPay.CancelPayment",
                new { paymentId, statusCode = (int)resp.StatusCode });

            if (!resp.IsSuccessStatusCode)
                throw new HttpRequestException($"ForumPay CancelPayment failed {(int)resp.StatusCode}: {body}");

            var json = JsonSerializer.Deserialize<JsonElement>(body);
            return ParsePaymentStatus(json, paymentId);
        }

        /// <summary>Request a refund for a completed ForumPay payment.</summary>
        public async Task<ForumPayRefundResult> RequestRefundAsync(string paymentId, string reason,
            CancellationToken ct = default)
        {
            _logger.LogInformation("ForumPay: requesting refund for {PaymentId}", paymentId);

            var payload = JsonSerializer.Serialize(new { payment_id = paymentId, reason });
            using var req = BuildRequest(HttpMethod.Post, "/requestRefund", payload);

            var resp = await _httpClient.SendAsync(req, ct);
            var body = await resp.Content.ReadAsStringAsync(ct);

            await _auditTrail.LogAsync("ForumPay.RequestRefund",
                new { paymentId, reason, statusCode = (int)resp.StatusCode });

            if (!resp.IsSuccessStatusCode)
                throw new HttpRequestException($"ForumPay RequestRefund failed {(int)resp.StatusCode}: {body}");

            var json = JsonSerializer.Deserialize<JsonElement>(body);
            return new ForumPayRefundResult
            {
                RefundId = json.TryGetProperty("refund_id", out var rid) ? rid.GetString() ?? string.Empty : string.Empty,
                PaymentId = paymentId,
                Status = json.TryGetProperty("status", out var st) ? st.GetString() ?? "PENDING" : "PENDING",
                CreatedAt = DateTime.UtcNow
            };
        }

        /// <summary>List all supported crypto currencies on ForumPay.</summary>
        public async Task<ForumPayCurrency[]> GetCurrenciesAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("ForumPay: fetching supported currencies");

            using var req = BuildRequest(HttpMethod.Get, "/currencies");
            var resp = await _httpClient.SendAsync(req, ct);
            var body = await resp.Content.ReadAsStringAsync(ct);

            if (!resp.IsSuccessStatusCode)
                throw new HttpRequestException($"ForumPay GetCurrencies failed {(int)resp.StatusCode}: {body}");

            var json = JsonSerializer.Deserialize<JsonElement>(body);
            var list = new List<ForumPayCurrency>();
            var arr = json.ValueKind == JsonValueKind.Array ? json : (json.TryGetProperty("data", out var d) ? d : json);
            if (arr.ValueKind == JsonValueKind.Array)
            {
                foreach (var item in arr.EnumerateArray())
                    list.Add(new ForumPayCurrency
                    {
                        Code = item.TryGetProperty("code", out var c) ? c.GetString() ?? string.Empty : string.Empty,
                        Name = item.TryGetProperty("name", out var n) ? n.GetString() ?? string.Empty : string.Empty,
                        Network = item.TryGetProperty("network", out var net) ? net.GetString() ?? string.Empty : string.Empty,
                        Enabled = !item.TryGetProperty("enabled", out var en) || en.GetBoolean()
                    });
            }
            return list.ToArray();
        }

        private HttpRequestMessage BuildRequest(HttpMethod method, string path, string? jsonBody = null)
        {
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds().ToString();
            var body = jsonBody ?? string.Empty;
            var signature = Sign(method.Method.ToUpperInvariant(), path, body, timestamp);

            var req = new HttpRequestMessage(method, $"{_baseUrl}{path}");
            req.Headers.Accept.Add(new MediaTypeWithQualityHeaderValue("application/json"));
            req.Headers.Add("X-API-KEY", _apiKey);
            req.Headers.Add("X-TIMESTAMP", timestamp);
            req.Headers.Add("X-SIGNATURE", signature);

            if (!string.IsNullOrEmpty(body) && method != HttpMethod.Get)
                req.Content = new StringContent(body, Encoding.UTF8, "application/json");

            return req;
        }

        private string Sign(string method, string path, string body, string timestamp)
        {
            var message = $"{method}{path}{body}{timestamp}";
            using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(_apiSecret));
            return Convert.ToHexString(hmac.ComputeHash(Encoding.UTF8.GetBytes(message))).ToLowerInvariant();
        }

        private static ForumPayPaymentStatus ParsePaymentStatus(JsonElement json, string paymentId) =>
            new()
            {
                PaymentId = paymentId,
                Status = json.TryGetProperty("status", out var st) ? st.GetString() ?? "UNKNOWN" : "UNKNOWN",
                Confirmed = json.TryGetProperty("confirmed", out var c) && c.GetBoolean(),
                Confirmations = json.TryGetProperty("confirmations", out var conf) ? conf.GetInt32() : 0,
                CryptoAmount = json.TryGetProperty("crypto_amount", out var ca) ? ca.GetDecimal() : 0m,
                TxHash = json.TryGetProperty("tx_hash", out var tx) ? tx.GetString() ?? string.Empty : string.Empty,
                RetrievedAt = DateTime.UtcNow
            };
    }

    // ──────────── Result / model types ────────────

    public sealed class ForumPayRateResult
    {
        public string Currency { get; set; } = string.Empty;
        public string CryptoCurrency { get; set; } = string.Empty;
        public decimal Rate { get; set; }
        public decimal ExchangeRate { get; set; }
        public decimal NetworkFee { get; set; }
        public int WaitTime { get; set; }
        public DateTime RetrievedAt { get; set; }
    }

    public sealed class ForumPayPaymentResult
    {
        public string PaymentId { get; set; } = string.Empty;
        public string Address { get; set; } = string.Empty;
        public decimal CryptoAmount { get; set; }
        public string CryptoCurrency { get; set; } = string.Empty;
        public decimal FiatAmount { get; set; }
        public string FiatCurrency { get; set; } = string.Empty;
        public string OrderId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime ExpiresAt { get; set; }
        public DateTime CreatedAt { get; set; }
    }

    public sealed class ForumPayPaymentStatus
    {
        public string PaymentId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public bool Confirmed { get; set; }
        public int Confirmations { get; set; }
        public decimal CryptoAmount { get; set; }
        public string TxHash { get; set; } = string.Empty;
        public DateTime RetrievedAt { get; set; }
    }

    public sealed class ForumPayRefundResult
    {
        public string RefundId { get; set; } = string.Empty;
        public string PaymentId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
    }

    public sealed class ForumPayCurrency
    {
        public string Code { get; set; } = string.Empty;
        public string Name { get; set; } = string.Empty;
        public string Network { get; set; } = string.Empty;
        public bool Enabled { get; set; }
    }
}
