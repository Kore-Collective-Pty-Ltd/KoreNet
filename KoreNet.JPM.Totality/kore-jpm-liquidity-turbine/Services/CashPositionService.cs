using System;
using System.Collections.Generic;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using StackExchange.Redis;

namespace KoreNet.JPM.LiquidityTurbine.Services
{
    public interface ICashPositionService
    {
        Task<CashPosition> GetCashPositionAsync(string accountId, string currency, CancellationToken ct = default);
        Task<List<CashPosition>> GetAllCashPositionsAsync(string portfolioId, CancellationToken ct = default);
        Task<bool> UpdateCashPositionAsync(string accountId, string currency, decimal amount, CancellationToken ct = default);
        Task<CashForecast> GetCashForecastAsync(string portfolioId, int daysAhead = 30, CancellationToken ct = default);
    }

    public class CashPositionService : ICashPositionService
    {
        private readonly IConnectionMultiplexer _redis;
        private readonly ILogger<CashPositionService> _logger;
        private readonly IDatabase _db;

        public CashPositionService(IConnectionMultiplexer redis, ILogger<CashPositionService> logger)
        {
            _redis = redis;
            _logger = logger;
            _db = redis.GetDatabase();
        }

        public async Task<CashPosition> GetCashPositionAsync(string accountId, string currency, CancellationToken ct = default)
        {
            try
            {
                var key = $"cashposition:{accountId}:{currency}";
                var data = await _db.StringGetAsync(key);
                
                if (data.IsNullOrEmpty)
                {
                    return new CashPosition
                    {
                        AccountId = accountId,
                        Currency = currency,
                        CurrentBalance = 0m,
                        AvailableBalance = 0m,
                        ProjectedBalance = 0m,
                        LastUpdated = DateTime.UtcNow
                    };
                }

                return JsonSerializer.Deserialize<CashPosition>((string)data!) ?? new CashPosition { AccountId = accountId, Currency = currency };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get cash position for account {AccountId} currency {Currency}", accountId, currency);
                return new CashPosition
                {
                    AccountId = accountId,
                    Currency = currency,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<List<CashPosition>> GetAllCashPositionsAsync(string portfolioId, CancellationToken ct = default)
        {
            try
            {
                var key = $"cashpositions:{portfolioId}";
                var data = await _db.StringGetAsync(key);
                
                if (data.IsNullOrEmpty)
                    return new List<CashPosition>(); // Production: empty list return

                return JsonSerializer.Deserialize<List<CashPosition>>((string)data!) ?? new List<CashPosition>();
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get all cash positions for portfolio {PortfolioId}", portfolioId);
                return new List<CashPosition>(); // Production: empty list return
            }
        }

        public async Task<bool> UpdateCashPositionAsync(string accountId, string currency, decimal amount, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Updating cash position for account {AccountId} currency {Currency} amount {Amount}", 
                    accountId, currency, amount);
                
                var key = $"cashposition:{accountId}:{currency}";
                var currentPosition = await GetCashPositionAsync(accountId, currency, ct);
                
                currentPosition.CurrentBalance += amount;
                currentPosition.AvailableBalance += amount;
                currentPosition.LastUpdated = DateTime.UtcNow;

                await _db.StringSetAsync(key, JsonSerializer.Serialize(currentPosition));
                return true;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to update cash position for account {AccountId}", accountId);
                return false;
            }
        }

        public async Task<CashForecast> GetCashForecastAsync(string portfolioId, int daysAhead = 30, CancellationToken ct = default)
        {
            try
            {
                var key = $"cashforecast:{portfolioId}";
                var data = await _db.StringGetAsync(key);
                
                var forecast = new CashForecast
                {
                    PortfolioId = portfolioId,
                    ForecastDate = DateTime.UtcNow,
                    DaysAhead = daysAhead,
                    DailyForecasts = new List<CashDailyForecast>()
                };

                if (!data.IsNullOrEmpty)
                {
                    forecast = JsonSerializer.Deserialize<CashForecast>((string)data!) ?? forecast;
                }

                return forecast;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get cash forecast for portfolio {PortfolioId}", portfolioId);
                return new CashForecast
                {
                    PortfolioId = portfolioId,
                    ErrorMessage = ex.Message
                };
            }
        }
    }

    public class CashPosition
    {
        public string AccountId { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public decimal CurrentBalance { get; set; }
        public decimal AvailableBalance { get; set; }
        public decimal ProjectedBalance { get; set; }
        public decimal PendingInflows { get; set; }
        public decimal PendingOutflows { get; set; }
        public DateTime LastUpdated { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class CashForecast
    {
        public string PortfolioId { get; set; } = string.Empty;
        public DateTime ForecastDate { get; set; }
        public int DaysAhead { get; set; }
        public List<CashDailyForecast> DailyForecasts { get; set; } = new();
        public string? ErrorMessage { get; set; }
    }

    public class CashDailyForecast
    {
        public DateTime Date { get; set; }
        public decimal ProjectedBalance { get; set; }
        public decimal ExpectedInflows { get; set; }
        public decimal ExpectedOutflows { get; set; }
        public decimal NetChange { get; set; }
    }
}
