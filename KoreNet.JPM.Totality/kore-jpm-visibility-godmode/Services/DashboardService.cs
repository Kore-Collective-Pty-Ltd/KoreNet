using System;
using System.Collections.Generic;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using StackExchange.Redis;

namespace KoreNet.JPM.VisibilityGodMode.Services
{
    public interface IDashboardService
    {
        Task<DashboardData> GetDashboardDataAsync(string userId, CancellationToken ct = default);
        Task<List<DashboardWidget>> GetWidgetsAsync(string userId, CancellationToken ct = default);
        Task<bool> UpdateWidgetConfigAsync(string userId, string widgetId, Dictionary<string, object> config, CancellationToken ct = default);
        Task<DashboardMetrics> GetMetricsAsync(DateTime fromDate, DateTime toDate, CancellationToken ct = default);
    }

    public class DashboardService : IDashboardService
    {
        private readonly IConnectionMultiplexer _redis;
        private readonly ILogger<DashboardService> _logger;
        private readonly IDatabase _db;

        public DashboardService(IConnectionMultiplexer redis, ILogger<DashboardService> logger)
        {
            _redis = redis;
            _logger = logger;
            _db = redis.GetDatabase();
        }

        public async Task<DashboardData> GetDashboardDataAsync(string userId, CancellationToken ct = default)
        {
            try
            {
                var key = $"dashboard:{userId}";
                var data = await _db.StringGetAsync(key);
                
                if (data.IsNullOrEmpty)
                {
                    return new DashboardData
                    {
                        UserId = userId,
                        Widgets = new List<DashboardWidget>(),
                        LastUpdated = DateTime.UtcNow,
                        TotalTransactions = 0,
                        PendingTransactions = 0,
                        CompletedTransactions = 0
                    };
                }

                return JsonSerializer.Deserialize<DashboardData>((string)data!) ?? new DashboardData { UserId = userId };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get dashboard data for user {UserId}", userId);
                return new DashboardData
                {
                    UserId = userId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<List<DashboardWidget>> GetWidgetsAsync(string userId, CancellationToken ct = default)
        {
            try
            {
                var key = $"dashboard:widgets:{userId}";
                var data = await _db.StringGetAsync(key);
                
                if (data.IsNullOrEmpty)
                    return GetDefaultWidgets();

                return JsonSerializer.Deserialize<List<DashboardWidget>>((string)data!) ?? GetDefaultWidgets();
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get widgets for user {UserId}", userId);
                return GetDefaultWidgets();
            }
        }

        public async Task<bool> UpdateWidgetConfigAsync(string userId, string widgetId, Dictionary<string, object> config, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Updating widget {WidgetId} config for user {UserId}", widgetId, userId);
                
                var key = $"dashboard:widget:{userId}:{widgetId}";
                await _db.StringSetAsync(key, JsonSerializer.Serialize(config), TimeSpan.FromDays(365));
                return true;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to update widget config for user {UserId}", userId);
                return false;
            }
        }

        public async Task<DashboardMetrics> GetMetricsAsync(DateTime fromDate, DateTime toDate, CancellationToken ct = default)
        {
            try
            {
                var key = $"dashboard:metrics:{fromDate:yyyyMMdd}:{toDate:yyyyMMdd}";
                var data = await _db.StringGetAsync(key);
                
                var metrics = new DashboardMetrics
                {
                    FromDate = fromDate,
                    ToDate = toDate,
                    TotalTransactions = 0,
                    TotalVolume = 0m,
                    AverageProcessingTime = TimeSpan.Zero,
                    SuccessRate = 100m
                };

                if (!data.IsNullOrEmpty)
                {
                    metrics = JsonSerializer.Deserialize<DashboardMetrics>((string)data!) ?? metrics;
                }

                return metrics;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get dashboard metrics");
                return new DashboardMetrics
                {
                    FromDate = fromDate,
                    ToDate = toDate,
                    ErrorMessage = ex.Message
                };
            }
        }

        private List<DashboardWidget> GetDefaultWidgets()
        {
            return new List<DashboardWidget>
            {
                new DashboardWidget { WidgetId = "transaction-volume", Name = "Transaction Volume", Type = "chart", Position = 1 },
                new DashboardWidget { WidgetId = "apo-pipeline", Name = "APO Pipeline", Type = "pipeline", Position = 2 },
                new DashboardWidget { WidgetId = "alerts", Name = "Active Alerts", Type = "list", Position = 3 },
                new DashboardWidget { WidgetId = "recent-transactions", Name = "Recent Transactions", Type = "table", Position = 4 }
            };
        }
    }

    public class DashboardData
    {
        public string UserId { get; set; } = string.Empty;
        public List<DashboardWidget> Widgets { get; set; } = new();
        public DateTime LastUpdated { get; set; }
        public int TotalTransactions { get; set; }
        public int PendingTransactions { get; set; }
        public int CompletedTransactions { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class DashboardWidget
    {
        public string WidgetId { get; set; } = string.Empty;
        public string Name { get; set; } = string.Empty;
        public string Type { get; set; } = string.Empty;
        public int Position { get; set; }
        public Dictionary<string, object>? Config { get; set; }
    }

    public class DashboardMetrics
    {
        public DateTime FromDate { get; set; }
        public DateTime ToDate { get; set; }
        public int TotalTransactions { get; set; }
        public decimal TotalVolume { get; set; }
        public TimeSpan AverageProcessingTime { get; set; }
        public decimal SuccessRate { get; set; }
        public string? ErrorMessage { get; set; }
    }
}
