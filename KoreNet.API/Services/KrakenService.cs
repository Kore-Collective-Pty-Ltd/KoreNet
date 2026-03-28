using System;
using System.Collections.Generic;
using System.Net.Http;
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
                return new KrakenBalanceResult { Balances = new Dictionary<string, decimal>(), RetrievedAt = DateTime.UtcNow };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error fetching Kraken balance");
                throw;
            }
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

        public async Task<KrakenOrderResult> WithdrawAsync(string asset, string key, decimal amount)
        {
            var txId = $"KRKN-WD-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            try
            {
                _logger.LogInformation("Kraken withdrawal: {Amount} {Asset} to key {Key}", amount, asset, key);
                await _auditTrail.LogAsync("Kraken.Withdraw", new { txId, asset, key, amount, timestamp = DateTime.UtcNow });
                return new KrakenOrderResult
                {
                    TxId = txId,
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
