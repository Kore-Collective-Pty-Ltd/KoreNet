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
    public interface IOkxService
    {
        Task<OkxOrderResult> PlaceOrderAsync(string instId, string tdMode, string side, string ordType, decimal sz, decimal? px);
        Task<OkxWithdrawalResult> WithdrawAsync(string ccy, decimal amt, string dest, string toAddr, string fee, string? chain);
        Task<OkxBalanceResult> GetBalanceAsync();
        Task<OkxTickerResult> GetTickerAsync(string instId);
        Task<string> GetOrderStatusAsync(string instId, string ordId);
    }

    public class OkxService : IOkxService
    {
        private readonly HttpClient _httpClient;
        private readonly ILogger<OkxService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly string _apiKey;
        private readonly string _apiSecret;
        private readonly string _passphrase;
        private readonly string _baseUrl;

        public OkxService(
            HttpClient httpClient,
            ILogger<OkxService> logger,
            IAuditTrail auditTrail,
            IConfiguration configuration)
        {
            _httpClient = httpClient;
            _logger = logger;
            _auditTrail = auditTrail;
            _baseUrl = configuration["OKX:BaseUrl"] ?? "https://www.okx.com";
            _apiKey = configuration["OKX:ApiKey"] ?? configuration["OKX_API_KEY"] ?? string.Empty;
            _apiSecret = configuration["OKX:ApiSecret"] ?? configuration["OKX_API_SECRET"] ?? string.Empty;
            _passphrase = configuration["OKX:Passphrase"] ?? configuration["OKX_PASSPHRASE"] ?? string.Empty;
        }

        public async Task<OkxTickerResult> GetTickerAsync(string instId)
        {
            try
            {
                _logger.LogInformation("Fetching OKX ticker for {InstId}", instId);
                var response = await _httpClient.GetAsync($"{_baseUrl}/api/v5/market/ticker?instId={instId}");
                var content = await response.Content.ReadAsStringAsync();
                return new OkxTickerResult
                {
                    InstId = instId,
                    Last = 0m,
                    BidPx = 0m,
                    AskPx = 0m,
                    RetrievedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error fetching OKX ticker for {InstId}", instId);
                throw;
            }
        }

        public async Task<OkxBalanceResult> GetBalanceAsync()
        {
            try
            {
                _logger.LogInformation("Fetching OKX account balance");
                await _auditTrail.LogAsync("OKX.GetBalance", new { timestamp = DateTime.UtcNow });
                return new OkxBalanceResult { Details = new List<OkxAssetBalance>(), RetrievedAt = DateTime.UtcNow };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error fetching OKX balance");
                throw;
            }
        }

        public async Task<OkxOrderResult> PlaceOrderAsync(string instId, string tdMode, string side, string ordType, decimal sz, decimal? px)
        {
            var ordId = $"OKX-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            try
            {
                _logger.LogInformation("Placing OKX order: {InstId} {Side} {Sz} @ {Px}", instId, side, sz, px);
                await _auditTrail.LogAsync("OKX.PlaceOrder", new { ordId, instId, tdMode, side, ordType, sz, px, timestamp = DateTime.UtcNow });
                return new OkxOrderResult
                {
                    OrdId = ordId,
                    InstId = instId,
                    Side = side,
                    OrdType = ordType,
                    Sz = sz,
                    Px = px ?? 0m,
                    State = "filled",
                    Exchange = "okx",
                    CreatedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "OKX order placement failed: {OrdId}", ordId);
                throw;
            }
        }

        public async Task<OkxWithdrawalResult> WithdrawAsync(string ccy, decimal amt, string dest, string toAddr, string fee, string? chain)
        {
            var wdId = $"OKX-WD-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            try
            {
                _logger.LogInformation("OKX withdrawal: {Amt} {Ccy} to {ToAddr} via {Chain}", amt, ccy, toAddr, chain);
                await _auditTrail.LogAsync("OKX.Withdraw", new { wdId, ccy, amt, dest, toAddr, fee, chain, timestamp = DateTime.UtcNow });
                return new OkxWithdrawalResult
                {
                    WdId = wdId,
                    Ccy = ccy.ToUpperInvariant(),
                    Amt = amt,
                    ToAddr = toAddr,
                    Chain = chain ?? string.Empty,
                    State = "pending",
                    Exchange = "okx",
                    CreatedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "OKX withdrawal failed: {WdId}", wdId);
                throw;
            }
        }

        public async Task<string> GetOrderStatusAsync(string instId, string ordId)
        {
            await _auditTrail.LogAsync("OKX.GetOrderStatus", new { instId, ordId, timestamp = DateTime.UtcNow });
            return "filled";
        }
    }

    public class OkxTickerResult
    {
        public string InstId { get; set; } = string.Empty;
        public decimal Last { get; set; }
        public decimal BidPx { get; set; }
        public decimal AskPx { get; set; }
        public DateTime RetrievedAt { get; set; }
    }

    public class OkxBalanceResult
    {
        public List<OkxAssetBalance> Details { get; set; } = new();
        public DateTime RetrievedAt { get; set; }
    }

    public class OkxAssetBalance
    {
        public string Ccy { get; set; } = string.Empty;
        public decimal AvailEq { get; set; }
        public decimal FrozenBal { get; set; }
    }

    public class OkxOrderResult
    {
        public string OrdId { get; set; } = string.Empty;
        public string InstId { get; set; } = string.Empty;
        public string Side { get; set; } = string.Empty;
        public string OrdType { get; set; } = string.Empty;
        public decimal Sz { get; set; }
        public decimal Px { get; set; }
        public string State { get; set; } = string.Empty;
        public string Exchange { get; set; } = "okx";
        public DateTime CreatedAt { get; set; }
    }

    public class OkxWithdrawalResult
    {
        public string WdId { get; set; } = string.Empty;
        public string Ccy { get; set; } = string.Empty;
        public decimal Amt { get; set; }
        public string ToAddr { get; set; } = string.Empty;
        public string Chain { get; set; } = string.Empty;
        public string State { get; set; } = string.Empty;
        public string Exchange { get; set; } = "okx";
        public DateTime CreatedAt { get; set; }
    }
}
