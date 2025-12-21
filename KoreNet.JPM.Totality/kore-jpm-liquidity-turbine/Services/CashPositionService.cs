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
        Task<CashPositionResult> GetCashPositionAsync(string accountId, string currency, CancellationToken ct = default);
        Task<List<CashPositionResult>> GetAllCashPositionsAsync(string portfolioId, CancellationToken ct = default);
        Task<bool> UpdateCashPositionAsync(string accountId, string currency, decimal amount, CancellationToken ct = default);
        Task<CashForecastResult> GetCashForecastAsync(string portfolioId, int daysAhead = 30, CancellationToken ct = default);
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

        public async Task<CashPositionResult> GetCashPositionAsync(string accountId, string currency, CancellationToken ct = default)
        {
            try
            {
                var key = $"cashposition:{accountId}:{currency}";
                var data = await _db.StringGetAsync(key);
                
                if (data.IsNullOrEmpty)
                {
                    return new CashPositionResult
                    {
                        Success = true,
                        AccountId = accountId,
                        Currency = currency,
                        CurrentBalance = 0m,
                        AvailableBalance = 0m,
                        ProjectedBalance = 0m,
                        LastUpdated = DateTime.UtcNow
                    };
                }

                var position = JsonSerializer.Deserialize<CashPositionData>(data!);
                return new CashPositionResult
                {
                    Success = true,
                    AccountId = accountId,
                    Currency = currency,
                    CurrentBalance = position?.CurrentBalance ?? 0m,
                    AvailableBalance = position?.AvailableBalance ?? 0m,
                    ProjectedBalance = position?.ProjectedBalance ?? 0m,
                    PendingInflows = position?.PendingInflows ?? 0m,
                    PendingOutflows = position?.PendingOutflows ?? 0m,
                    LastUpdated = position?.LastUpdated ?? DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get cash position for account {AccountId} currency {Currency}", accountId, currency);
                return new CashPositionResult
                {
                    Success = false,
                    AccountId = accountId,
                    Currency = currency,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<List<CashPositionResult>> GetAllCashPositionsAsync(string portfolioId, CancellationToken ct = default)
        {
            try
            {
                var key = $"cashpositions:{portfolioId}";
                var data = await _db.StringGetAsync(key);
                
                if (data.IsNullOrEmpty)
                    return new List<CashPositionResult>();

                var positions = JsonSerializer.Deserialize<List<CashPositionData>>(data!);
                var results = new List<CashPositionResult>();
                
                if (positions != null)
                {
                    foreach (var p in positions)
                    {
                        results.Add(new CashPositionResult
                        {
                            Success = true,
                            AccountId = p.AccountId,
                            Currency = p.Currency,
                            CurrentBalance = p.CurrentBalance,
                            AvailableBalance = p.AvailableBalance,
                            ProjectedBalance = p.ProjectedBalance,
                            PendingInflows = p.PendingInflows,
                            PendingOutflows = p.PendingOutflows,
                            LastUpdated = p.LastUpdated
                        });
                    }
                }
                
                return results;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get all cash positions for portfolio {PortfolioId}", portfolioId);
                return new List<CashPositionResult>();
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
                
                var position = new CashPositionData
                {
                    AccountId = accountId,
                    Currency = currency,
                    CurrentBalance = currentPosition.CurrentBalance + amount,
                    AvailableBalance = currentPosition.AvailableBalance + amount,
                    ProjectedBalance = currentPosition.ProjectedBalance + amount,
                    PendingInflows = currentPosition.PendingInflows,
                    PendingOutflows = currentPosition.PendingOutflows,
                    LastUpdated = DateTime.UtcNow
                };

                await _db.StringSetAsync(key, JsonSerializer.Serialize(position));
                return true;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to update cash position for account {AccountId}", accountId);
                return false;
            }
        }

        public async Task<CashForecastResult> GetCashForecastAsync(string portfolioId, int daysAhead = 30, CancellationToken ct = default)
        {
            try
            {
                var key = $"cashforecast:{portfolioId}";
                var data = await _db.StringGetAsync(key);
                
                var forecast = new CashForecastResult
                {
                    Success = true,
                    PortfolioId = portfolioId,
                    ForecastDate = DateTime.UtcNow,
                    DaysAhead = daysAhead,
                    DailyForecasts = new List<DailyForecastEntry>()
                };

                if (!data.IsNullOrEmpty)
                {
                    var stored = JsonSerializer.Deserialize<CashForecastData>(data!);
                    if (stored != null)
                    {
                        forecast.DailyForecasts = stored.DailyForecasts ?? new List<DailyForecastEntry>();
                    }
                }

                return forecast;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get cash forecast for portfolio {PortfolioId}", portfolioId);
                return new CashForecastResult
                {
                    Success = false,
                    PortfolioId = portfolioId,
                    ErrorMessage = ex.Message
                };
            }
        }
    }

    // Internal data classes for Redis storage
    internal class CashPositionData
    {
        public string AccountId { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public decimal CurrentBalance { get; set; }
        public decimal AvailableBalance { get; set; }
        public decimal ProjectedBalance { get; set; }
        public decimal PendingInflows { get; set; }
        public decimal PendingOutflows { get; set; }
        public DateTime LastUpdated { get; set; }
    }

    internal class CashForecastData
    {
        public string PortfolioId { get; set; } = string.Empty;
        public List<DailyForecastEntry>? DailyForecasts { get; set; }
    }

    public class CashPositionResult
    {
        public bool Success { get; set; }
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

    public class CashForecastResult
    {
        public bool Success { get; set; }
        public string PortfolioId { get; set; } = string.Empty;
        public DateTime ForecastDate { get; set; }
        public int DaysAhead { get; set; }
        public List<DailyForecastEntry> DailyForecasts { get; set; } = new();
        public string? ErrorMessage { get; set; }
    }

    public class DailyForecastEntry
    {
        public DateTime Date { get; set; }
        public decimal ProjectedBalance { get; set; }
        public decimal ExpectedInflows { get; set; }
        public decimal ExpectedOutflows { get; set; }
        public decimal NetChange { get; set; }
    }
}
