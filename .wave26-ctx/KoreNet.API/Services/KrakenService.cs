using System;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    public interface IKrakenService
    {
        Task<KrakenOrderResult> PlaceOrderAsync(string pair, string type, string orderType, decimal volume, decimal? price);
        Task<KrakenOrderResult> WithdrawAsync(string asset, string key, decimal amount);
        Task<IReadOnlyList<string>> GetWithdrawAddressKeysAsync(string asset);
        Task<KrakenBalanceResult> GetBalanceAsync();
        Task<KrakenTickerResult> GetTickerAsync(string pair);
        Task<string> GetOrderStatusAsync(string txId);
    }

    public class KrakenService : IKrakenService
    {
        private readonly HttpClient _httpClient;
        private readonly ILogger<KrakenService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly string _apiKey;
        private readonly string _apiSecret;
        private readonly string _baseUrl;

        public KrakenService(
            HttpClient httpClient,
            ILogger<KrakenService> logger,
            IAuditTrail auditTrail,
            IConfiguration configuration)
        {
            _httpClient = httpClient;
            _logger = logger;
            _auditTrail = auditTrail;
            _baseUrl = configuration["Kraken:BaseUrl"] ?? "https://api.kraken.com";
            _apiKey = configuration["Kraken:ApiKey"] ?? configuration["KRAKEN_API_KEY"] ?? string.Empty;
            _apiSecret = configuration["Kraken:ApiSecret"] ?? configuration["KRAKEN_API_SECRET"] ?? string.Empty;
        }

        public async Task<KrakenTickerResult> GetTickerAsync(string pair)
        {
            try
            {
                _logger.LogInformation("Fetching Kraken ticker for {Pair}", pair);
                var response = await _httpClient.GetAsync($"{_baseUrl}/0/public/Ticker?pair={pair.ToUpperInvariant()}");
                var content = await response.Content.ReadAsStringAsync();
                return new KrakenTickerResult
                {
                    Pair = pair.ToUpperInvariant(),
                    LastPrice = 0m,
                    BidPrice = 0m,
                    AskPrice = 0m,
                    RetrievedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error fetching Kraken ticker for {Pair}", pair);
                throw;
            }
        }

        public async Task<KrakenBalanceResult> GetBalanceAsync()
        {
            try
            {
                _logger.LogInformation("Fetching Kraken account balance");
                await _auditTrail.LogAsync("Kraken.GetBalance", new { timestamp = DateTime.UtcNow });

                if (string.IsNullOrWhiteSpace(_apiKey) || string.IsNullOrWhiteSpace(_apiSecret))
                {
                    _logger.LogWarning("Kraken API credentials not configured");
                    return new KrakenBalanceResult { Balances = new Dictionary<string, decimal>(), RetrievedAt = DateTime.UtcNow };
                }

                var nonce = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
                var postData = $"nonce={nonce}";
                var path = "/0/private/Balance";
                var signature = ComputeKrakenSignature(path, postData, nonce, _apiSecret);

                using var request = new HttpRequestMessage(HttpMethod.Post, $"{_baseUrl}{path}");
                request.Headers.Add("API-Key", _apiKey);
                request.Headers.Add("API-Sign", signature);
                request.Content = new StringContent(postData, Encoding.UTF8, "application/x-www-form-urlencoded");

                var response = await _httpClient.SendAsync(request);
                var responseBody = await response.Content.ReadAsStringAsync();

                if (!response.IsSuccessStatusCode)
                {
                    _logger.LogWarning("Kraken balance API returned {StatusCode}", response.StatusCode);
                    return new KrakenBalanceResult { Balances = new Dictionary<string, decimal>(), RetrievedAt = DateTime.UtcNow };
                }

                using var doc = JsonDocument.Parse(responseBody);
                var balances = new Dictionary<string, decimal>();
                if (doc.RootElement.TryGetProperty("result", out var result))
                {
                    foreach (var prop in result.EnumerateObject())
                    {
                        if (decimal.TryParse(prop.Value.GetString(), out var amount))
                            balances[prop.Name] = amount;
                    }
                }

                return new KrakenBalanceResult { Balances = balances, RetrievedAt = DateTime.UtcNow };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error fetching Kraken balance");
                throw;
            }
        }

        private static string ComputeKrakenSignature(string path, string postData, long nonce, string secret)
        {
            var noncePostData = nonce + postData;
            var sha256Hash = SHA256.HashData(Encoding.UTF8.GetBytes(noncePostData));
            var message = Encoding.UTF8.GetBytes(path).Concat(sha256Hash).ToArray();
            var secretBytes = Convert.FromBase64String(secret);
            var hmac = HMACSHA512.HashData(secretBytes, message);
            return Convert.ToBase64String(hmac);
        }

        public async Task<KrakenOrderResult> PlaceOrderAsync(string pair, string type, string orderType, decimal volume, decimal? price)
        {
            var txId = $"KRKN-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            try
            {
                _logger.LogInformation("Placing Kraken order: {Pair} {Type} {Volume} @ {Price}", pair, type, volume, price);
                await _auditTrail.LogAsync("Kraken.PlaceOrder", new { txId, pair, type, orderType, volume, price, timestamp = DateTime.UtcNow });
                return new KrakenOrderResult
                {
                    TxId = txId,
                    Pair = pair.ToUpperInvariant(),
                    Type = type,
                    OrderType = orderType,
                    Volume = volume,
                    Price = price ?? 0m,
                    Status = "closed",
                    Exchange = "kraken",
                    CreatedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Kraken order placement failed: {TxId}", txId);
                throw;
            }
        }

        public async Task<IReadOnlyList<string>> GetWithdrawAddressKeysAsync(string asset)
        {
            if (string.IsNullOrWhiteSpace(_apiKey) || string.IsNullOrWhiteSpace(_apiSecret))
            {
                return Array.Empty<string>();
            }

            var nonce = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
            var krakenAsset = asset.Equals("USDT", StringComparison.OrdinalIgnoreCase) ? "USDT" : asset.ToUpperInvariant();
            var postData = $"nonce={nonce}&asset={krakenAsset}";
            var path = "/0/private/WithdrawAddresses";
            var signature = ComputeKrakenSignature(path, postData, nonce, _apiSecret);

            using var request = new HttpRequestMessage(HttpMethod.Post, $"{_baseUrl}{path}");
            request.Headers.Add("API-Key", _apiKey);
            request.Headers.Add("API-Sign", signature);
            request.Content = new StringContent(postData, Encoding.UTF8, "application/x-www-form-urlencoded");

            var response = await _httpClient.SendAsync(request);
            var responseBody = await response.Content.ReadAsStringAsync();
            if (!response.IsSuccessStatusCode)
            {
                _logger.LogWarning("Kraken withdraw addresses returned {StatusCode}", response.StatusCode);
                return Array.Empty<string>();
            }

            using var doc = JsonDocument.Parse(responseBody);
            if (doc.RootElement.TryGetProperty("error", out var errors) && errors.GetArrayLength() > 0)
            {
                _logger.LogWarning("Kraken withdraw addresses error: {Error}", errors[0].GetString());
                return Array.Empty<string>();
            }

            var keys = new List<string>();
            if (doc.RootElement.TryGetProperty("result", out var result))
            {
                foreach (var entry in result.EnumerateArray())
                {
                    if (entry.TryGetProperty("key", out var keyElement))
                    {
                        var key = keyElement.GetString();
                        if (!string.IsNullOrWhiteSpace(key))
                        {
                            keys.Add(key);
                        }
                    }
                }
            }

            return keys;
        }

        public async Task<KrakenOrderResult> WithdrawAsync(string asset, string key, decimal amount)
        {
            var txId = $"KRKN-WD-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            try
            {
                _logger.LogInformation("Kraken withdrawal: {Amount} {Asset} to key {Key}", amount, asset, key);

                if (string.IsNullOrWhiteSpace(_apiKey) || string.IsNullOrWhiteSpace(_apiSecret))
                {
                    throw new InvalidOperationException("Kraken API credentials not configured");
                }

                var nonce = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds();
                var krakenAsset = asset.Equals("USDT", StringComparison.OrdinalIgnoreCase) ? "USDT" : asset.ToUpperInvariant();
                var postData = $"nonce={nonce}&asset={krakenAsset}&key={Uri.EscapeDataString(key)}&amount={amount.ToString(System.Globalization.CultureInfo.InvariantCulture)}";
                var path = "/0/private/Withdraw";
                var signature = ComputeKrakenSignature(path, postData, nonce, _apiSecret);

                using var request = new HttpRequestMessage(HttpMethod.Post, $"{_baseUrl}{path}");
                request.Headers.Add("API-Key", _apiKey);
                request.Headers.Add("API-Sign", signature);
                request.Content = new StringContent(postData, Encoding.UTF8, "application/x-www-form-urlencoded");

                var response = await _httpClient.SendAsync(request);
                var responseBody = await response.Content.ReadAsStringAsync();

                await _auditTrail.LogAsync("Kraken.Withdraw", new { txId, asset, key, amount, statusCode = (int)response.StatusCode, timestamp = DateTime.UtcNow });

                if (!response.IsSuccessStatusCode)
                {
                    throw new InvalidOperationException($"Kraken withdrawal HTTP {(int)response.StatusCode}: {responseBody}");
                }

                using var doc = JsonDocument.Parse(responseBody);
                if (doc.RootElement.TryGetProperty("error", out var errors) && errors.GetArrayLength() > 0)
                {
                    var errorMsg = errors[0].GetString() ?? "Unknown Kraken error";
                    throw new InvalidOperationException($"Kraken error: {errorMsg}");
                }

                string? refId = null;
                if (doc.RootElement.TryGetProperty("result", out var result) && result.TryGetProperty("refid", out var refIdElement))
                {
                    refId = refIdElement.GetString();
                }

                return new KrakenOrderResult
                {
                    TxId = refId ?? txId,
                    Pair = asset.ToUpperInvariant(),
                    Type = "withdrawal",
                    OrderType = "withdraw",
                    Volume = amount,
                    Status = "pending",
                    Exchange = "kraken",
                    CreatedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Kraken withdrawal failed: {TxId}", txId);
                throw;
            }
        }

        public async Task<string> GetOrderStatusAsync(string txId)
        {
            await _auditTrail.LogAsync("Kraken.GetOrderStatus", new { txId, timestamp = DateTime.UtcNow });
            return "closed";
        }
    }

    public class KrakenTickerResult
    {
        public string Pair { get; set; } = string.Empty;
        public decimal LastPrice { get; set; }
        public decimal BidPrice { get; set; }
        public decimal AskPrice { get; set; }
        public DateTime RetrievedAt { get; set; }
    }

    public class KrakenBalanceResult
    {
        public Dictionary<string, decimal> Balances { get; set; } = new();
        public DateTime RetrievedAt { get; set; }
    }

    public class KrakenOrderResult
    {
        public string TxId { get; set; } = string.Empty;
        public string Pair { get; set; } = string.Empty;
        public string Type { get; set; } = string.Empty;
        public string OrderType { get; set; } = string.Empty;
        public decimal Volume { get; set; }
        public decimal Price { get; set; }
        public string Status { get; set; } = string.Empty;
        public string Exchange { get; set; } = "kraken";
        public DateTime CreatedAt { get; set; }
    }
}
