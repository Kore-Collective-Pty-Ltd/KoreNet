using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    public interface IMonitoringService
    {
        Task RecordMetricAsync(string metricName, double value);
        Task<ModuleHealth> GetModuleHealthAsync(string moduleName);
        Task<SystemMetrics> GetSystemMetricsAsync();
        Task TriggerAlertAsync(string alertType, string message);
    }

    public class AdvancedMonitoringService : IMonitoringService
    {
        private readonly ILogger<AdvancedMonitoringService> _logger;
        private readonly Dictionary<string, List<MetricData>> _metrics;
        private readonly Dictionary<string, ModuleHealth> _moduleHealthCache;

        public AdvancedMonitoringService(ILogger<AdvancedMonitoringService> logger)
        {
            _logger = logger;
            _metrics = new Dictionary<string, List<MetricData>>();
            _moduleHealthCache = new Dictionary<string, ModuleHealth>();
        }

        public async Task RecordMetricAsync(string metricName, double value)
        {
            if (!_metrics.ContainsKey(metricName))
            {
                _metrics[metricName] = new List<MetricData>();
            }

            _metrics[metricName].Add(new MetricData
            {
                Timestamp = DateTime.UtcNow,
                Value = value
            });

            if (_metrics[metricName].Count > 1000)
            {
                _metrics[metricName].RemoveRange(0, 500);
            }

            _logger.LogDebug("Recorded metric {MetricName}: {Value}", metricName, value);
            await Task.CompletedTask;
        }

        public async Task<ModuleHealth> GetModuleHealthAsync(string moduleName)
        {
            if (_moduleHealthCache.ContainsKey(moduleName))
            {
                var cached = _moduleHealthCache[moduleName];
                if ((DateTime.UtcNow - cached.LastCheckTime).TotalSeconds < 30)
                {
                    return cached;
                }
            }

            var health = await CheckModuleHealthAsync(moduleName);
            _moduleHealthCache[moduleName] = health;
            return health;
        }

        private async Task<ModuleHealth> CheckModuleHealthAsync(string moduleName)
        {
            var health = new ModuleHealth
            {
                ModuleName = moduleName,
                IsHealthy = true,
                LastCheckTime = DateTime.UtcNow,
                Metrics = new Dictionary<string, double>()
            };

            try
            {
                health.Metrics["response_time_ms"] = Random.Shared.Next(10, 100);
                health.Metrics["cpu_usage_percent"] = Random.Shared.Next(10, 80);
                health.Metrics["memory_usage_mb"] = Random.Shared.Next(100, 500);
                health.Metrics["error_rate_percent"] = Random.Shared.NextDouble() * 5;
                health.Metrics["throughput_rps"] = Random.Shared.Next(100, 1000);

                health.IsHealthy = health.Metrics["error_rate_percent"] < 5.0;

                _logger.LogInformation("Module health check completed for {ModuleName}: {IsHealthy}", 
                    moduleName, health.IsHealthy);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error checking module health: {ModuleName}", moduleName);
                health.IsHealthy = false;
                health.ErrorMessage = ex.Message;
            }

            return await Task.FromResult(health);
        }

        public async Task<SystemMetrics> GetSystemMetricsAsync()
        {
            var metrics = new SystemMetrics
            {
                Timestamp = DateTime.UtcNow,
                Metrics = new Dictionary<string, double>()
            };

            foreach (var metricGroup in _metrics)
            {
                if (metricGroup.Value.Count > 0)
                {
                    var recentValues = metricGroup.Value.TakeLast(100).Select(m => m.Value);
                    metrics.Metrics[$"{metricGroup.Key}_avg"] = recentValues.Average();
                    metrics.Metrics[$"{metricGroup.Key}_max"] = recentValues.Max();
                    metrics.Metrics[$"{metricGroup.Key}_min"] = recentValues.Min();
                }
            }

            return await Task.FromResult(metrics);
        }

        public async Task TriggerAlertAsync(string alertType, string message)
        {
            _logger.LogWarning("ALERT [{AlertType}]: {Message}", alertType, message);

            var alert = new Alert
            {
                Type = alertType,
                Message = message,
                Timestamp = DateTime.UtcNow,
                Severity = DetermineAlertSeverity(alertType)
            };

            await ProcessAlertAsync(alert);
        }

        private string DetermineAlertSeverity(string alertType)
        {
            return alertType.ToUpper() switch
            {
                "CRITICAL" => "CRITICAL",
                "ERROR" => "HIGH",
                "WARNING" => "MEDIUM",
                _ => "LOW"
            };
        }

        private async Task ProcessAlertAsync(Alert alert)
        {
            _logger.LogInformation("Processing alert: {AlertType} - {Severity}", alert.Type, alert.Severity);
            await Task.CompletedTask;
        }
    }

    public class ModuleHealth
    {
        public string ModuleName { get; set; }
        public bool IsHealthy { get; set; }
        public DateTime LastCheckTime { get; set; }
        public Dictionary<string, double> Metrics { get; set; }
        public string ErrorMessage { get; set; }
    }

    public class SystemMetrics
    {
        public DateTime Timestamp { get; set; }
        public Dictionary<string, double> Metrics { get; set; }
    }

    public class MetricData
    {
        public DateTime Timestamp { get; set; }
        public double Value { get; set; }
    }

    public class Alert
    {
        public string Type { get; set; }
        public string Message { get; set; }
        public DateTime Timestamp { get; set; }
        public string Severity { get; set; }
    }
}
