using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Caching.Distributed;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    public interface IMonitoringService
    {
        // Metrics
        Task RecordMetricAsync(string metricName, double value);
        Task RecordMetricsBatchAsync(Dictionary<string, double> metrics);
        Task<List<MetricData>> GetMetricHistoryAsync(string metricName, TimeSpan period);
        Task<MetricSummary> GetMetricSummaryAsync(string metricName, TimeSpan period);
        Task RecordTransactionMetricAsync(string transactionType, double durationMs, bool success);
        Task<List<string>> GetTrackedMetricNamesAsync();

        // Health
        Task<ModuleHealth> GetModuleHealthAsync(string moduleName);
        Task<List<ModuleHealth>> GetAllModuleHealthAsync();
        Task RecordModuleHealthAsync(string moduleName, bool isHealthy, string errorMessage = null);
        Task<ServiceAvailability> GetServiceAvailabilityAsync(string serviceName, TimeSpan period);

        // System
        Task<SystemMetrics> GetSystemMetricsAsync();
        Task<PerformanceSnapshot> GetPerformanceSnapshotAsync();
        Task<DashboardData> GetDashboardDataAsync();

        // Alerts
        Task TriggerAlertAsync(string alertType, string message);
        Task TriggerAlertAsync(string alertType, string severity, string message, Dictionary<string, string> metadata = null);
        Task<List<Alert>> GetActiveAlertsAsync();
        Task<List<Alert>> GetAlertHistoryAsync(TimeSpan period);
        Task AcknowledgeAlertAsync(string alertId);
        Task<int> GetActiveAlertCountAsync();

        // Errors
        Task RecordErrorAsync(string errorType, string message, string stackTrace = null);
        Task<ErrorSummary> GetErrorSummaryAsync(TimeSpan period);
        Task<List<ErrorRecord>> GetRecentErrorsAsync(int maxCount = 50);
    }

    public class AdvancedMonitoringService : IMonitoringService
    {
        private readonly ILogger<AdvancedMonitoringService> _logger;
        private readonly IDistributedCache _cache;

        private static readonly DistributedCacheEntryOptions MetricTtl =
            new() { AbsoluteExpirationRelativeToNow = TimeSpan.FromHours(1) };
        private static readonly DistributedCacheEntryOptions HealthTtl =
            new() { AbsoluteExpirationRelativeToNow = TimeSpan.FromMinutes(5) };
        private static readonly DistributedCacheEntryOptions AlertTtl =
            new() { AbsoluteExpirationRelativeToNow = TimeSpan.FromHours(24) };
        private static readonly DistributedCacheEntryOptions ErrorTtl =
            new() { AbsoluteExpirationRelativeToNow = TimeSpan.FromHours(6) };

        private static string MetricKey(string name) => $"admon:metric:{name}";
        private static string HealthKey(string module) => $"admon:health:{module}";
        private const string ActiveAlertsKey = "admon:alerts:active";
        private const string AlertHistoryKey = "admon:alerts:history";
        private const string ErrorsKey = "admon:errors";
        private const string ModuleListKey = "admon:modules";
        private const string MetricNamesKey = "admon:metricnames";

        public AdvancedMonitoringService(ILogger<AdvancedMonitoringService> logger, IDistributedCache cache)
        {
            _logger = logger;
            _cache = cache;
        }

        // ── Metric helpers ──────────────────────────────────────────────────

        private async Task<List<MetricData>> GetMetricDataAsync(string name)
        {
            var raw = await _cache.GetStringAsync(MetricKey(name));
            return raw != null ? JsonSerializer.Deserialize<List<MetricData>>(raw) ?? new() : new();
        }

        private async Task SetMetricDataAsync(string name, List<MetricData> data)
            => await _cache.SetStringAsync(MetricKey(name), JsonSerializer.Serialize(data), MetricTtl);

        private async Task TrackMetricNameAsync(string name)
        {
            var raw = await _cache.GetStringAsync(MetricNamesKey);
            var names = raw != null ? JsonSerializer.Deserialize<HashSet<string>>(raw) ?? new() : new HashSet<string>();
            if (names.Add(name))
                await _cache.SetStringAsync(MetricNamesKey, JsonSerializer.Serialize(names), MetricTtl);
        }

        private async Task TrackModuleNameAsync(string name)
        {
            var raw = await _cache.GetStringAsync(ModuleListKey);
            var names = raw != null ? JsonSerializer.Deserialize<HashSet<string>>(raw) ?? new() : new HashSet<string>();
            if (names.Add(name))
                await _cache.SetStringAsync(ModuleListKey, JsonSerializer.Serialize(names), HealthTtl);
        }

        // ── Health helpers ───────────────────────────────────────────────────

        private async Task<ModuleHealth> GetCachedHealthAsync(string module)
        {
            var raw = await _cache.GetStringAsync(HealthKey(module));
            return raw != null ? JsonSerializer.Deserialize<ModuleHealth>(raw) : null;
        }

        private async Task SetCachedHealthAsync(ModuleHealth h)
            => await _cache.SetStringAsync(HealthKey(h.ModuleName), JsonSerializer.Serialize(h), HealthTtl);

        // ── Alert helpers ────────────────────────────────────────────────────

        private async Task<List<Alert>> GetActiveAlertListAsync()
        {
            var raw = await _cache.GetStringAsync(ActiveAlertsKey);
            return raw != null ? JsonSerializer.Deserialize<List<Alert>>(raw) ?? new() : new();
        }

        private async Task SaveActiveAlertsAsync(List<Alert> alerts)
            => await _cache.SetStringAsync(ActiveAlertsKey, JsonSerializer.Serialize(alerts), AlertTtl);

        private async Task<List<Alert>> GetAlertHistoryListAsync()
        {
            var raw = await _cache.GetStringAsync(AlertHistoryKey);
            return raw != null ? JsonSerializer.Deserialize<List<Alert>>(raw) ?? new() : new();
        }

        private async Task AppendAlertHistoryAsync(Alert alert)
        {
            var history = await GetAlertHistoryListAsync();
            history.Add(alert);
            if (history.Count > 5000) history = history.Skip(history.Count - 5000).ToList();
            await _cache.SetStringAsync(AlertHistoryKey, JsonSerializer.Serialize(history), AlertTtl);
        }

        // ── Error helpers ────────────────────────────────────────────────────

        private async Task<List<ErrorRecord>> GetErrorListAsync()
        {
            var raw = await _cache.GetStringAsync(ErrorsKey);
            return raw != null ? JsonSerializer.Deserialize<List<ErrorRecord>>(raw) ?? new() : new();
        }

        private async Task SaveErrorListAsync(List<ErrorRecord> errors)
            => await _cache.SetStringAsync(ErrorsKey, JsonSerializer.Serialize(errors), ErrorTtl);

        // ── IMonitoringService: Metrics ──────────────────────────────────────

        public async Task RecordMetricAsync(string metricName, double value)
        {
            var data = await GetMetricDataAsync(metricName);
            data.Add(new MetricData { Timestamp = DateTime.UtcNow, Value = value });
            if (data.Count > 1000) data = data.Skip(500).ToList();
            await SetMetricDataAsync(metricName, data);
            await TrackMetricNameAsync(metricName);
            _logger.LogDebug("Recorded metric {MetricName}: {Value}", metricName, value);
        }

        public async Task RecordMetricsBatchAsync(Dictionary<string, double> metrics)
        {
            foreach (var kv in metrics)
                await RecordMetricAsync(kv.Key, kv.Value);
            _logger.LogDebug("Recorded {Count} metrics in batch", metrics.Count);
        }

        public async Task<List<MetricData>> GetMetricHistoryAsync(string metricName, TimeSpan period)
        {
            var data = await GetMetricDataAsync(metricName);
            var cutoff = DateTime.UtcNow - period;
            return data.Where(d => d.Timestamp >= cutoff).ToList();
        }

        public async Task<MetricSummary> GetMetricSummaryAsync(string metricName, TimeSpan period)
        {
            var history = await GetMetricHistoryAsync(metricName, period);
            if (!history.Any())
                return new MetricSummary { MetricName = metricName, Period = period, Count = 0 };

            var values = history.Select(d => d.Value).ToList();
            return new MetricSummary
            {
                MetricName = metricName,
                Period = period,
                Count = values.Count,
                Min = values.Min(),
                Max = values.Max(),
                Average = values.Average(),
                Sum = values.Sum(),
                LastValue = history.Last().Value,
                LastRecorded = history.Last().Timestamp
            };
        }

        public async Task RecordTransactionMetricAsync(string transactionType, double durationMs, bool success)
        {
            await RecordMetricAsync($"txn.{transactionType}.duration_ms", durationMs);
            await RecordMetricAsync($"txn.{transactionType}.{(success ? "success" : "failure")}", 1);
            _logger.LogDebug("Transaction {Type}: {Duration}ms success={Success}", transactionType, durationMs, success);
        }

        public async Task<List<string>> GetTrackedMetricNamesAsync()
        {
            var raw = await _cache.GetStringAsync(MetricNamesKey);
            var names = raw != null ? JsonSerializer.Deserialize<HashSet<string>>(raw) ?? new() : new HashSet<string>();
            return names.OrderBy(n => n).ToList();
        }

        // ── IMonitoringService: Health ───────────────────────────────────────

        public async Task<ModuleHealth> GetModuleHealthAsync(string moduleName)
        {
            var cached = await GetCachedHealthAsync(moduleName);
            if (cached != null && (DateTime.UtcNow - cached.LastCheckTime).TotalSeconds < 30)
                return cached;
            var health = await CheckModuleHealthAsync(moduleName);
            await SetCachedHealthAsync(health);
            return health;
        }

        public async Task<List<ModuleHealth>> GetAllModuleHealthAsync()
        {
            var raw = await _cache.GetStringAsync(ModuleListKey);
            var names = raw != null ? JsonSerializer.Deserialize<HashSet<string>>(raw) ?? new() : new HashSet<string>();
            var tasks = names.Select(GetModuleHealthAsync);
            var results = await Task.WhenAll(tasks);
            return results.ToList();
        }

        public async Task RecordModuleHealthAsync(string moduleName, bool isHealthy, string errorMessage = null)
        {
            var health = new ModuleHealth
            {
                ModuleName = moduleName,
                IsHealthy = isHealthy,
                LastCheckTime = DateTime.UtcNow,
                Metrics = new Dictionary<string, double>(),
                ErrorMessage = errorMessage ?? string.Empty
            };
            await SetCachedHealthAsync(health);
            await TrackModuleNameAsync(moduleName);
            await RecordMetricAsync($"health.{moduleName}", isHealthy ? 1.0 : 0.0);
            _logger.LogInformation("Module {Module} health recorded: {Status}", moduleName, isHealthy ? "healthy" : "unhealthy");
        }

        public async Task<ServiceAvailability> GetServiceAvailabilityAsync(string serviceName, TimeSpan period)
        {
            var healthMetric = $"health.{serviceName}";
            var history = await GetMetricHistoryAsync(healthMetric, period);
            if (!history.Any())
                return new ServiceAvailability { ServiceName = serviceName, Period = period, AvailabilityPercent = 100.0, TotalChecks = 0 };

            var healthy = history.Count(d => d.Value >= 1.0);
            return new ServiceAvailability
            {
                ServiceName = serviceName,
                Period = period,
                TotalChecks = history.Count,
                HealthyChecks = healthy,
                AvailabilityPercent = (double)healthy / history.Count * 100.0,
                FirstCheck = history.First().Timestamp,
                LastCheck = history.Last().Timestamp
            };
        }

        private async Task<ModuleHealth> CheckModuleHealthAsync(string moduleName)
        {
            _logger.LogInformation("Checking health for module {ModuleName}", moduleName);

            var window = TimeSpan.FromMinutes(5);
            var latencyHistory = await GetMetricHistoryAsync($"txn.{moduleName}.duration_ms", window);
            var failureHistory = await GetMetricHistoryAsync($"txn.{moduleName}.failure", window);
            var successHistory = await GetMetricHistoryAsync($"txn.{moduleName}.success", window);
            var healthHistory = await GetMetricHistoryAsync($"health.{moduleName}", window);

            double avgLatency = latencyHistory.Any() ? latencyHistory.Average(d => d.Value) : 0;
            double totalOps = failureHistory.Count + successHistory.Count;
            double errorRate = totalOps > 0 ? (double)failureHistory.Count / totalOps : 0;

            // Derive availability from recorded health probes, or assume healthy if no data
            double availability = healthHistory.Any()
                ? healthHistory.Count(d => d.Value >= 1.0) / (double)healthHistory.Count * 100.0
                : 100.0;

            // Unhealthy thresholds: avg latency > 5 000 ms OR error rate > 10%
            bool latencyOk = avgLatency == 0 || avgLatency <= 5_000;
            bool errorOk = errorRate <= 0.10;
            bool availabilityOk = availability >= 95.0;
            bool isHealthy = latencyOk && errorOk && availabilityOk;

            // 0-100 health score: latency (40 pts) + error rate (40 pts) + availability (20 pts)
            double latencyScore = avgLatency == 0 ? 40 :
                avgLatency <= 100 ? 40 :
                avgLatency <= 500 ? 36 :
                avgLatency <= 1_000 ? 28 :
                avgLatency <= 3_000 ? 16 : 0;

            double errorScore = errorRate <= 0.001 ? 40 :
                errorRate <= 0.01 ? 36 :
                errorRate <= 0.05 ? 24 :
                errorRate <= 0.10 ? 8 : 0;

            double availScore = availability >= 99.9 ? 20 :
                availability >= 99.0 ? 18 :
                availability >= 97.0 ? 12 :
                availability >= 95.0 ? 6 : 0;

            double healthScore = Math.Round(latencyScore + errorScore + availScore, 1);

            var metrics = new Dictionary<string, double>();
            if (avgLatency > 0) metrics["latency_ms_avg_5m"] = Math.Round(avgLatency, 2);
            if (totalOps > 0) metrics["error_rate_5m"] = Math.Round(errorRate, 4);
            metrics["availability_pct_5m"] = Math.Round(availability, 2);
            metrics["health_score"] = healthScore;

            var issues = new List<string>();
            if (!latencyOk) issues.Add($"high latency {avgLatency:F0}ms");
            if (!errorOk) issues.Add($"high error rate {errorRate:P1}");
            if (!availabilityOk) issues.Add($"low availability {availability:F1}%");

            return new ModuleHealth
            {
                ModuleName = moduleName,
                IsHealthy = isHealthy,
                HealthScore = healthScore,
                LastCheckTime = DateTime.UtcNow,
                Metrics = metrics,
                ErrorMessage = issues.Count > 0 ? string.Join("; ", issues) : string.Empty
            };
        }

        // ── IMonitoringService: System ───────────────────────────────────────

        public async Task<SystemMetrics> GetSystemMetricsAsync()
        {
            var names = await GetTrackedMetricNamesAsync();
            var metrics = new Dictionary<string, double>();
            foreach (var name in names)
            {
                var summary = await GetMetricSummaryAsync(name, TimeSpan.FromMinutes(15));
                if (summary.Count > 0) metrics[name] = summary.LastValue;
            }
            return new SystemMetrics { Timestamp = DateTime.UtcNow, Metrics = metrics };
        }

        public async Task<PerformanceSnapshot> GetPerformanceSnapshotAsync()
        {
            var allHealth = await GetAllModuleHealthAsync();
            var activeAlerts = await GetActiveAlertListAsync();
            var errors = await GetErrorListAsync();
            var recentErrors = errors.Where(e => e.Timestamp >= DateTime.UtcNow.AddHours(-1)).ToList();

            return new PerformanceSnapshot
            {
                Timestamp = DateTime.UtcNow,
                TotalModules = allHealth.Count,
                HealthyModules = allHealth.Count(h => h.IsHealthy),
                UnhealthyModules = allHealth.Count(h => !h.IsHealthy),
                ActiveAlertCount = activeAlerts.Count,
                CriticalAlertCount = activeAlerts.Count(a => a.Severity == "CRITICAL"),
                ErrorsLastHour = recentErrors.Count,
                OverallHealthScore = allHealth.Any()
                    ? (double)allHealth.Count(h => h.IsHealthy) / allHealth.Count * 100.0
                    : 100.0
            };
        }

        public async Task<DashboardData> GetDashboardDataAsync()
        {
            var snapshot = await GetPerformanceSnapshotAsync();
            var allHealth = await GetAllModuleHealthAsync();
            var activeAlerts = await GetActiveAlertListAsync();
            var recentErrors = await GetRecentErrorsAsync(20);
            var metricNames = await GetTrackedMetricNamesAsync();

            return new DashboardData
            {
                GeneratedAt = DateTime.UtcNow,
                PerformanceSnapshot = snapshot,
                ModuleHealthList = allHealth,
                ActiveAlerts = activeAlerts,
                RecentErrors = recentErrors,
                TrackedMetricCount = metricNames.Count
            };
        }

        // ── IMonitoringService: Alerts ───────────────────────────────────────

        public async Task TriggerAlertAsync(string alertType, string message)
            => await TriggerAlertAsync(alertType, DetermineAlertSeverity(alertType), message);

        public async Task TriggerAlertAsync(string alertType, string severity, string message, Dictionary<string, string> metadata = null)
        {
            var alert = new Alert
            {
                Id = Guid.NewGuid().ToString("N"),
                Type = alertType,
                Message = message,
                Timestamp = DateTime.UtcNow,
                Severity = severity.ToUpperInvariant(),
                IsAcknowledged = false,
                Metadata = metadata ?? new Dictionary<string, string>()
            };

            var active = await GetActiveAlertListAsync();
            active.Add(alert);
            if (active.Count > 500) active = active.Skip(active.Count - 500).ToList();
            await SaveActiveAlertsAsync(active);
            await AppendAlertHistoryAsync(alert);
            await ProcessAlertAsync(alert);

            _logger.LogWarning("ALERT [{Severity}] {Type}: {Message}", alert.Severity, alertType, message);
        }

        public async Task<List<Alert>> GetActiveAlertsAsync()
            => await GetActiveAlertListAsync();

        public async Task<List<Alert>> GetAlertHistoryAsync(TimeSpan period)
        {
            var history = await GetAlertHistoryListAsync();
            var cutoff = DateTime.UtcNow - period;
            return history.Where(a => a.Timestamp >= cutoff).OrderByDescending(a => a.Timestamp).ToList();
        }

        public async Task AcknowledgeAlertAsync(string alertId)
        {
            var active = await GetActiveAlertListAsync();
            var alert = active.FirstOrDefault(a => a.Id == alertId);
            if (alert != null)
            {
                alert.IsAcknowledged = true;
                alert.AcknowledgedAt = DateTime.UtcNow;
                await SaveActiveAlertsAsync(active);
                _logger.LogInformation("Alert {AlertId} acknowledged", alertId);
            }
        }

        public async Task<int> GetActiveAlertCountAsync()
        {
            var active = await GetActiveAlertListAsync();
            return active.Count(a => !a.IsAcknowledged);
        }

        // ── IMonitoringService: Errors ───────────────────────────────────────

        public async Task RecordErrorAsync(string errorType, string message, string stackTrace = null)
        {
            var errors = await GetErrorListAsync();
            errors.Add(new ErrorRecord
            {
                Id = Guid.NewGuid().ToString("N"),
                ErrorType = errorType,
                Message = message,
                StackTrace = stackTrace ?? string.Empty,
                Timestamp = DateTime.UtcNow
            });
            if (errors.Count > 2000) errors = errors.Skip(errors.Count - 2000).ToList();
            await SaveErrorListAsync(errors);
            await RecordMetricAsync($"error.{errorType}", 1);
            _logger.LogError("Error recorded [{ErrorType}]: {Message}", errorType, message);
        }

        public async Task<ErrorSummary> GetErrorSummaryAsync(TimeSpan period)
        {
            var errors = await GetErrorListAsync();
            var cutoff = DateTime.UtcNow - period;
            var recent = errors.Where(e => e.Timestamp >= cutoff).ToList();
            return new ErrorSummary
            {
                Period = period,
                TotalErrors = recent.Count,
                ErrorsByType = recent.GroupBy(e => e.ErrorType)
                    .ToDictionary(g => g.Key, g => g.Count()),
                MostRecentError = recent.LastOrDefault()
            };
        }

        public async Task<List<ErrorRecord>> GetRecentErrorsAsync(int maxCount = 50)
        {
            var errors = await GetErrorListAsync();
            return errors.OrderByDescending(e => e.Timestamp).Take(maxCount).ToList();
        }

        // ── Private helpers ──────────────────────────────────────────────────

        private string DetermineAlertSeverity(string alertType) =>
            alertType.ToUpper() switch
            {
                "CRITICAL" => "CRITICAL",
                "ERROR" => "HIGH",
                "WARNING" => "MEDIUM",
                _ => "LOW"
            };

        private async Task ProcessAlertAsync(Alert alert)
        {
            _logger.LogInformation("Processing alert: {AlertType} [{Severity}]", alert.Type, alert.Severity);
            if (alert.Severity == "CRITICAL")
                await RecordMetricAsync("alerts.critical", 1);
        }
    }

    public class ModuleHealth
    {
        public string ModuleName { get; set; }
        public bool IsHealthy { get; set; }
        public double HealthScore { get; set; }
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

    public class MetricSummary
    {
        public string MetricName { get; set; }
        public TimeSpan Period { get; set; }
        public int Count { get; set; }
        public double Min { get; set; }
        public double Max { get; set; }
        public double Average { get; set; }
        public double Sum { get; set; }
        public double LastValue { get; set; }
        public DateTime LastRecorded { get; set; }
    }

    public class ServiceAvailability
    {
        public string ServiceName { get; set; }
        public TimeSpan Period { get; set; }
        public int TotalChecks { get; set; }
        public int HealthyChecks { get; set; }
        public double AvailabilityPercent { get; set; }
        public DateTime FirstCheck { get; set; }
        public DateTime LastCheck { get; set; }
    }

    public class PerformanceSnapshot
    {
        public DateTime Timestamp { get; set; }
        public int TotalModules { get; set; }
        public int HealthyModules { get; set; }
        public int UnhealthyModules { get; set; }
        public int ActiveAlertCount { get; set; }
        public int CriticalAlertCount { get; set; }
        public int ErrorsLastHour { get; set; }
        public double OverallHealthScore { get; set; }
    }

    public class DashboardData
    {
        public DateTime GeneratedAt { get; set; }
        public PerformanceSnapshot PerformanceSnapshot { get; set; }
        public List<ModuleHealth> ModuleHealthList { get; set; }
        public List<Alert> ActiveAlerts { get; set; }
        public List<ErrorRecord> RecentErrors { get; set; }
        public int TrackedMetricCount { get; set; }
    }

    public class Alert
    {
        public string Id { get; set; }
        public string Type { get; set; }
        public string Message { get; set; }
        public DateTime Timestamp { get; set; }
        public string Severity { get; set; }
        public bool IsAcknowledged { get; set; }
        public DateTime? AcknowledgedAt { get; set; }
        public Dictionary<string, string> Metadata { get; set; } = new();
    }

    public class ErrorRecord
    {
        public string Id { get; set; }
        public string ErrorType { get; set; }
        public string Message { get; set; }
        public string StackTrace { get; set; }
        public DateTime Timestamp { get; set; }
    }

    public class ErrorSummary
    {
        public TimeSpan Period { get; set; }
        public int TotalErrors { get; set; }
        public Dictionary<string, int> ErrorsByType { get; set; }
        public ErrorRecord MostRecentError { get; set; }
    }
}
