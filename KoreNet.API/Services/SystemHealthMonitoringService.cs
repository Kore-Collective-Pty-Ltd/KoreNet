using Microsoft.Extensions.Caching.Distributed;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Audit;
using Prometheus;
using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;

namespace KoreNet.API.Services
{
    public interface ISystemHealthMonitoringService
    {
        Task<SystemHealthStatus> GetSystemHealthAsync();
        Task<ServiceHealthStatus> GetServiceHealthAsync(string serviceName);
        Task RecordServiceHealthAsync(string serviceName, bool isHealthy, double performanceScore);
        Task TriggerAlertAsync(string alertType, string severity, string message, object metadata);
        Task<List<PerformanceTrend>> AnalyzePerformanceTrendsAsync(string serviceName, TimeSpan period);
        Task<SystemHealthStatus> GetSystemHealthStatusAsync();
    }

    public class SystemHealthMonitoringService : ISystemHealthMonitoringService
    {
        private static readonly Gauge ServiceHealthStatus = Metrics
            .CreateGauge("korenet_service_health_status",
                "Service health status (1=healthy, 0=unhealthy)",
                new GaugeConfiguration { LabelNames = new[] { "service_name" } });

        private static readonly Gauge PerformanceScore = Metrics
            .CreateGauge("korenet_performance_score",
                "Service performance score (0-1)",
                new GaugeConfiguration { LabelNames = new[] { "service_name" } });

        private static readonly Counter AlertsTriggered = Metrics
            .CreateCounter("korenet_alerts_triggered_total",
                "Total alerts triggered",
                new CounterConfiguration { LabelNames = new[] { "alert_type", "severity" } });

        private readonly ILogger<SystemHealthMonitoringService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly INotificationOrchestrationService _notificationService;
        private readonly IDistributedCache _cache;

        private static readonly DistributedCacheEntryOptions HealthTtl =
            new() { AbsoluteExpirationRelativeToNow = TimeSpan.FromHours(4) };
        private static string HealthKey(string svc) => $"health:history:{svc}";

        private static readonly IReadOnlyList<string> _monitoredServices = new[]
        {
            "CardsOrchestration",
            "PaymentsOrchestration",
            "VaultsOrchestration",
            "BlockchainOrchestration",
            "NotificationOrchestration",
            "CrossModuleValidation",
            "MonitoringIntegration"
        };

        public SystemHealthMonitoringService(
            ILogger<SystemHealthMonitoringService> logger,
            IAuditTrail auditTrail,
            INotificationOrchestrationService notificationService,
            IDistributedCache cache)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _notificationService = notificationService;
            _cache = cache;
        }

        private async Task<List<HealthCheckRecord>> GetHistoryAsync(string serviceName)
        {
            var raw = await _cache.GetStringAsync(HealthKey(serviceName));
            return raw != null
                ? System.Text.Json.JsonSerializer.Deserialize<List<HealthCheckRecord>>(raw) ?? new()
                : new();
        }

        private async Task SetHistoryAsync(string serviceName, List<HealthCheckRecord> history)
            => await _cache.SetStringAsync(HealthKey(serviceName),
                System.Text.Json.JsonSerializer.Serialize(history), HealthTtl);

        public async Task<SystemHealthStatus> GetSystemHealthAsync()
        {
            try
            {
                _logger.LogInformation("Performing system-wide health check");

                var serviceHealthStatuses = new List<ServiceHealthStatus>();

                foreach (var serviceName in _monitoredServices)
                {
                    var serviceHealth = await GetServiceHealthAsync(serviceName);
                    serviceHealthStatuses.Add(serviceHealth);
                }

                var healthyCount = serviceHealthStatuses.Count(s => s.IsHealthy);
                var totalCount = serviceHealthStatuses.Count;
                var overallHealthScore = (double)healthyCount / totalCount;

                var status = new SystemHealthStatus
                {
                    IsHealthy = overallHealthScore >= 0.7,
                    OverallHealthScore = overallHealthScore,
                    HealthyServices = healthyCount,
                    TotalServices = totalCount,
                    ServiceStatuses = serviceHealthStatuses,
                    Timestamp = DateTime.UtcNow,
                    Alerts = new List<string>()
                };

                if (overallHealthScore < 0.5)
                {
                    status.Alerts.Add("CRITICAL: System health below 50%");
                    await TriggerAlertAsync("SYSTEM_HEALTH", "CRITICAL",
                        $"System health critical: {overallHealthScore:P0}", new { healthyCount, totalCount });
                }
                else if (overallHealthScore < 0.7)
                {
                    status.Alerts.Add("WARNING: System health below 70%");
                    await TriggerAlertAsync("SYSTEM_HEALTH", "WARNING",
                        $"System health degraded: {overallHealthScore:P0}", new { healthyCount, totalCount });
                }

                await _auditTrail.LogAsync("SystemHealthCheck", new
                {
                    overallHealthScore,
                    healthyCount,
                    totalCount,
                    alertsCount = status.Alerts.Count
                });

                return status;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "System health check failed");
                throw;
            }
        }

        public async Task<ServiceHealthStatus> GetServiceHealthAsync(string serviceName)
        {
            try
            {
                var recentChecks = (await GetHistoryAsync(serviceName)).TakeLast(10).ToList();
                var isHealthy = recentChecks.Any() ? recentChecks.Count(c => c.IsHealthy) > 5 : true;
                var avgPerformance = recentChecks.Any() ? recentChecks.Average(c => c.PerformanceScore) : 0.85;

                var status = new ServiceHealthStatus
                {
                    ServiceName = serviceName,
                    IsHealthy = isHealthy,
                    PerformanceScore = avgPerformance,
                    LastCheckTime = recentChecks.Any() ? recentChecks.Last().Timestamp : DateTime.UtcNow,
                    Issues = new List<string>()
                };

                if (!isHealthy)
                {
                    status.Issues.Add($"Service health degraded - {recentChecks.Count(c => !c.IsHealthy)} recent failures");
                }

                if (avgPerformance < 0.5)
                {
                    status.Issues.Add($"Performance critically low: {avgPerformance:P0}");
                }

                ServiceHealthStatus.WithLabels(serviceName).Set(isHealthy ? 1 : 0);
                PerformanceScore.WithLabels(serviceName).Set(avgPerformance);

                return await Task.FromResult(status);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get health status for {ServiceName}", serviceName);
                throw;
            }
        }

        public async Task RecordServiceHealthAsync(string serviceName, bool isHealthy, double performanceScore)
        {
            try
            {
                var history = await GetHistoryAsync(serviceName);
                history.Add(new HealthCheckRecord { ServiceName = serviceName, IsHealthy = isHealthy, PerformanceScore = performanceScore, Timestamp = DateTime.UtcNow });
                if (history.Count > 100) history = history.Skip(50).ToList();
                await SetHistoryAsync(serviceName, history);

                ServiceHealthStatus.WithLabels(serviceName).Set(isHealthy ? 1 : 0);
                PerformanceScore.WithLabels(serviceName).Set(performanceScore);

                if (!isHealthy)
                {
                    await TriggerAlertAsync("SERVICE_HEALTH", "WARNING",
                        $"Service {serviceName} reported unhealthy", new { serviceName, performanceScore });
                }

                await _auditTrail.LogAsync("ServiceHealthRecorded", new
                {
                    serviceName,
                    isHealthy,
                    performanceScore
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to record health for {ServiceName}", serviceName);
            }
        }

        public async Task TriggerAlertAsync(string alertType, string severity, string message, object metadata)
        {
            try
            {
                _logger.LogWarning("Alert triggered: [{Severity}] {AlertType} - {Message}", severity, alertType, message);

                AlertsTriggered.WithLabels(alertType, severity).Inc();

                if (severity == "CRITICAL")
                {
                    await _notificationService.NotifyCriticalAlertAsync(message, metadata);
                }
                else if (severity == "WARNING")
                {
                    await _notificationService.NotifySystemAlertAsync(alertType, message);
                }

                await _auditTrail.LogAsync("AlertTriggered", new
                {
                    alertType,
                    severity,
                    message,
                    metadata,
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to trigger alert: {AlertType}", alertType);
            }
        }

        public async Task<List<PerformanceTrend>> AnalyzePerformanceTrendsAsync(string serviceName, TimeSpan period)
        {
            try
            {
                _logger.LogInformation("Analyzing performance trends for {ServiceName} over {Period}",
                    serviceName, period);

                var allHistory = await GetHistoryAsync(serviceName);
                if (!allHistory.Any())
                {
                    return new List<PerformanceTrend>();
                }

                var cutoffTime = DateTime.UtcNow - period;
                var recentRecords = allHistory
                    .Where(r => r.Timestamp >= cutoffTime)
                    .OrderBy(r => r.Timestamp)
                    .ToList();

                var trends = new List<PerformanceTrend>();

                if (recentRecords.Count < 2)
                {
                    return trends;
                }

                var avgPerformance = recentRecords.Average(r => r.PerformanceScore);
                var firstHalf = recentRecords.Take(recentRecords.Count / 2).Average(r => r.PerformanceScore);
                var secondHalf = recentRecords.Skip(recentRecords.Count / 2).Average(r => r.PerformanceScore);

                var trend = new PerformanceTrend
                {
                    ServiceName = serviceName,
                    Period = period,
                    AveragePerformance = avgPerformance,
                    TrendDirection = secondHalf > firstHalf ? "IMPROVING" : secondHalf < firstHalf ? "DEGRADING" : "STABLE",
                    ChangeRate = Math.Abs(secondHalf - firstHalf),
                    Timestamp = DateTime.UtcNow
                };

                trends.Add(trend);

                if (trend.TrendDirection == "DEGRADING" && trend.ChangeRate > 0.1)
                {
                    await TriggerAlertAsync("PERFORMANCE_TREND", "WARNING",
                        $"Performance degradation detected for {serviceName}",
                        new { avgPerformance, changeRate = trend.ChangeRate });
                }

                await _auditTrail.LogAsync("PerformanceTrendAnalyzed", new
                {
                    serviceName,
                    trendDirection = trend.TrendDirection,
                    avgPerformance,
                    changeRate = trend.ChangeRate
                });

                return trends;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to analyze performance trends for {ServiceName}", serviceName);
                throw;
            }
        }

        public async Task<SystemHealthStatus> GetSystemHealthStatusAsync()
        {
            return await GetSystemHealthAsync();
        }
    }

    public class SystemHealthStatus
    {
        public bool IsHealthy { get; set; }
        public double OverallHealthScore { get; set; }
        public int HealthyServices { get; set; }
        public int TotalServices { get; set; }
        public List<ServiceHealthStatus> ServiceStatuses { get; set; }
        public List<string> Alerts { get; set; }
        public DateTime Timestamp { get; set; }
        public double AverageResponseTimeMs { get; set; }
        public double CpuUsagePercent { get; set; }
        public double MemoryUsagePercent { get; set; }
        public double NetworkUsagePercent { get; set; }
        public double StorageUsagePercent { get; set; }
        public int ActiveAlerts { get; set; }
        public double PerformanceScore { get; set; }
    }

    public class ServiceHealthStatus
    {
        public string ServiceName { get; set; }
        public bool IsHealthy { get; set; }
        public double PerformanceScore { get; set; }
        public DateTime LastCheckTime { get; set; }
        public List<string> Issues { get; set; }
    }

    public class HealthCheckRecord
    {
        public string ServiceName { get; set; }
        public bool IsHealthy { get; set; }
        public double PerformanceScore { get; set; }
        public DateTime Timestamp { get; set; }
    }

    public class PerformanceTrend
    {
        public string ServiceName { get; set; }
        public TimeSpan Period { get; set; }
        public double AveragePerformance { get; set; }
        public string TrendDirection { get; set; }
        public double ChangeRate { get; set; }
        public DateTime Timestamp { get; set; }
    }
}
