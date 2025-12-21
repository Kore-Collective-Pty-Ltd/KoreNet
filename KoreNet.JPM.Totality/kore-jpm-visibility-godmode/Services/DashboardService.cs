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
        Task<DashboardMetrics> GetMetricsAsync(string userId, CancellationToken ct = default);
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
                _logger.LogInformation("Getting dashboard data for user {UserId}", userId);
                
                var key = $"dashboard:{userId}";
                var data = await _db.StringGetAsync(key);
                
                if (!data.IsNullOrEmpty)
                {
                    return JsonSerializer.Deserialize<DashboardData>(data!) ?? CreateDefaultDashboard(userId);
                }

                return CreateDefaultDashboard(userId);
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
                
                if (!data.IsNullOrEmpty)
                {
                    return JsonSerializer.Deserialize<List<DashboardWidget>>(data!) ?? new List<DashboardWidget>();
                }

                return GetDefaultWidgets();
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get widgets for user {UserId}", userId);
                return new List<DashboardWidget>();
            }
        }

        public async Task<bool> UpdateWidgetConfigAsync(string userId, string widgetId, Dictionary<string, object> config, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Updating widget {WidgetId} config for user {UserId}", widgetId, userId);
                
                var widgets = await GetWidgetsAsync(userId, ct);
                var widget = widgets.Find(w => w.WidgetId == widgetId);
                
                if (widget != null)
                {
                    widget.Config = config;
                    widget.UpdatedAt = DateTime.UtcNow;
                    
                    var key = $"dashboard:widgets:{userId}";
                    await _db.StringSetAsync(key, JsonSerializer.Serialize(widgets));
                    return true;
                }

                return false;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to update widget config for user {UserId}", userId);
                return false;
            }
        }

        public async Task<DashboardMetrics> GetMetricsAsync(string userId, CancellationToken ct = default)
        {
            try
            {
                var key = $"dashboard:metrics:{userId}";
                var data = await _db.StringGetAsync(key);
                
                if (!data.IsNullOrEmpty)
                {
                    return JsonSerializer.Deserialize<DashboardMetrics>(data!) ?? CreateDefaultMetrics();
                }

                return CreateDefaultMetrics();
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get metrics for user {UserId}", userId);
                return new DashboardMetrics();
            }
        }

        private DashboardData CreateDefaultDashboard(string userId)
        {
            return new DashboardData
            {
                UserId = userId,
                TotalTransactions = 1000,
                PendingTransactions = 50,
                CompletedTransactions = 900,
                FailedTransactions = 50,
                TotalVolume = 100000000m,
                LastUpdated = DateTime.UtcNow
            };
        }

        private List<DashboardWidget> GetDefaultWidgets()
        {
            return new List<DashboardWidget>
            {
                new DashboardWidget
                {
                    WidgetId = "transaction-summary",
                    Title = "Transaction Summary",
                    Type = "SUMMARY",
                    Position = 1,
                    CreatedAt = DateTime.UtcNow
                },
                new DashboardWidget
                {
                    WidgetId = "volume-chart",
                    Title = "Volume Chart",
                    Type = "CHART",
                    Position = 2,
                    CreatedAt = DateTime.UtcNow
                },
                new DashboardWidget
                {
                    WidgetId = "alerts-panel",
                    Title = "Active Alerts",
                    Type = "ALERTS",
                    Position = 3,
                    CreatedAt = DateTime.UtcNow
                }
            };
        }

        private DashboardMetrics CreateDefaultMetrics()
        {
            return new DashboardMetrics
            {
                TotalUsers = 100,
                ActiveSessions = 25,
                AverageResponseTime = TimeSpan.FromMilliseconds(150),
                Uptime = 99.99m,
                GeneratedAt = DateTime.UtcNow
            };
        }
    }

    public class DashboardData
    {
        public string UserId { get; set; } = string.Empty;
        public int TotalTransactions { get; set; }
        public int PendingTransactions { get; set; }
        public int CompletedTransactions { get; set; }
        public int FailedTransactions { get; set; }
        public decimal TotalVolume { get; set; }
        public DateTime LastUpdated { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class DashboardWidget
    {
        public string WidgetId { get; set; } = string.Empty;
        public string Title { get; set; } = string.Empty;
        public string Type { get; set; } = string.Empty;
        public int Position { get; set; }
        public Dictionary<string, object>? Config { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime? UpdatedAt { get; set; }
    }

    public class DashboardMetrics
    {
        public int TotalUsers { get; set; }
        public int ActiveSessions { get; set; }
        public TimeSpan AverageResponseTime { get; set; }
        public decimal Uptime { get; set; }
        public DateTime GeneratedAt { get; set; }
    }
}
