using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities.PartnerIntegration;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Audit;

namespace KoreNet.API.Services.PartnerIntegration
{
    public interface IPartnerObservabilityService
    {
        Task RecordMetricsAsync(string partnerId, string integrationId, decimal latencyMs, decimal errorRate, long throughputRpm, long retryCount);
        Task<PartnerMetricsSummary> GetMetricsSummaryAsync(string partnerId);
        Task<PartnerMetricsSummary> GetIntegrationMetricsAsync(string integrationId);
        Task<List<PartnerAlertEvent>> CheckForAnomaliesAsync(string partnerId);
    }

    public class PartnerMetricsSummary
    {
        public decimal AvgLatencyMs { get; set; }
        public decimal ErrorRate { get; set; }
        public long ThroughputRpm { get; set; }
        public long RetryCount { get; set; }
        public string HealthStatus { get; set; } = "healthy";
        public DateTime? LastRecordedAt { get; set; }
    }

    public class PartnerAlertEvent
    {
        public string AlertType { get; set; } = string.Empty;
        public string Severity { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public DateTime DetectedAt { get; set; }
    }

    public class PartnerObservabilityService : IPartnerObservabilityService
    {
        private readonly FabricDbContext _db;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<PartnerObservabilityService> _logger;

        public PartnerObservabilityService(
            FabricDbContext db,
            IAuditTrail auditTrail,
            ILogger<PartnerObservabilityService> logger)
        {
            _db = db;
            _auditTrail = auditTrail;
            _logger = logger;
        }

        public async Task RecordMetricsAsync(string partnerId, string integrationId, decimal latencyMs, decimal errorRate, long throughputRpm, long retryCount)
        {
            var healthStatus = DetermineHealthStatus(latencyMs, errorRate, retryCount);

            var snapshot = new PartnerMetricsSnapshotEntity
            {
                PartnerId = partnerId,
                IntegrationId = integrationId,
                ApiLatencyMs = latencyMs,
                ErrorRate = errorRate,
                ThroughputRpm = throughputRpm,
                RetryCount = retryCount,
                HealthStatus = healthStatus,
                DetailedMetrics = JsonSerializer.Serialize(new
                {
                    p50LatencyMs = latencyMs * 0.7m,
                    p95LatencyMs = latencyMs * 1.5m,
                    p99LatencyMs = latencyMs * 2.5m,
                    successRate = 1.0m - errorRate,
                    activeConnections = throughputRpm / 10
                }),
                RecordedAt = DateTime.UtcNow
            };

            _db.PartnerMetricsSnapshots.Add(snapshot);
            await _db.SaveChangesAsync();
        }

        public async Task<PartnerMetricsSummary> GetMetricsSummaryAsync(string partnerId)
        {
            var recentMetrics = await _db.PartnerMetricsSnapshots
                .Where(m => m.PartnerId == partnerId && m.RecordedAt > DateTime.UtcNow.AddHours(-1))
                .ToListAsync();

            if (recentMetrics.Count == 0)
            {
                return new PartnerMetricsSummary { HealthStatus = "no_data" };
            }

            return new PartnerMetricsSummary
            {
                AvgLatencyMs = recentMetrics.Average(m => m.ApiLatencyMs),
                ErrorRate = recentMetrics.Average(m => m.ErrorRate),
                ThroughputRpm = (long)recentMetrics.Average(m => m.ThroughputRpm),
                RetryCount = recentMetrics.Sum(m => m.RetryCount),
                HealthStatus = DetermineHealthStatus(
                    recentMetrics.Average(m => m.ApiLatencyMs),
                    recentMetrics.Average(m => m.ErrorRate),
                    recentMetrics.Sum(m => m.RetryCount)),
                LastRecordedAt = recentMetrics.Max(m => m.RecordedAt)
            };
        }

        public async Task<PartnerMetricsSummary> GetIntegrationMetricsAsync(string integrationId)
        {
            var recentMetrics = await _db.PartnerMetricsSnapshots
                .Where(m => m.IntegrationId == integrationId && m.RecordedAt > DateTime.UtcNow.AddHours(-1))
                .ToListAsync();

            if (recentMetrics.Count == 0)
            {
                return new PartnerMetricsSummary { HealthStatus = "no_data" };
            }

            return new PartnerMetricsSummary
            {
                AvgLatencyMs = recentMetrics.Average(m => m.ApiLatencyMs),
                ErrorRate = recentMetrics.Average(m => m.ErrorRate),
                ThroughputRpm = (long)recentMetrics.Average(m => m.ThroughputRpm),
                RetryCount = recentMetrics.Sum(m => m.RetryCount),
                HealthStatus = DetermineHealthStatus(
                    recentMetrics.Average(m => m.ApiLatencyMs),
                    recentMetrics.Average(m => m.ErrorRate),
                    recentMetrics.Sum(m => m.RetryCount)),
                LastRecordedAt = recentMetrics.Max(m => m.RecordedAt)
            };
        }

        public async Task<List<PartnerAlertEvent>> CheckForAnomaliesAsync(string partnerId)
        {
            var alerts = new List<PartnerAlertEvent>();

            var recentMetrics = await _db.PartnerMetricsSnapshots
                .Where(m => m.PartnerId == partnerId && m.RecordedAt > DateTime.UtcNow.AddMinutes(-30))
                .ToListAsync();

            if (recentMetrics.Count == 0) return alerts;

            var avgErrorRate = recentMetrics.Average(m => m.ErrorRate);
            if (avgErrorRate > 0.05m)
            {
                alerts.Add(new PartnerAlertEvent
                {
                    AlertType = "high_error_rate",
                    Severity = avgErrorRate > 0.20m ? "critical" : "warning",
                    Message = $"Error rate {avgErrorRate:P2} exceeds threshold",
                    DetectedAt = DateTime.UtcNow
                });
            }

            var avgLatency = recentMetrics.Average(m => m.ApiLatencyMs);
            if (avgLatency > 5000)
            {
                alerts.Add(new PartnerAlertEvent
                {
                    AlertType = "high_latency",
                    Severity = avgLatency > 10000 ? "critical" : "warning",
                    Message = $"Average latency {avgLatency:F0}ms exceeds threshold",
                    DetectedAt = DateTime.UtcNow
                });
            }

            var totalRetries = recentMetrics.Sum(m => m.RetryCount);
            if (totalRetries > 50)
            {
                alerts.Add(new PartnerAlertEvent
                {
                    AlertType = "excessive_retries",
                    Severity = "warning",
                    Message = $"Retry count {totalRetries} in last 30 minutes",
                    DetectedAt = DateTime.UtcNow
                });
            }

            if (alerts.Count > 0)
            {
                await _auditTrail.LogAsync("partner_anomaly_detected", new
                {
                    partnerId,
                    alertCount = alerts.Count,
                    alerts = alerts.Select(a => new { a.AlertType, a.Severity }).ToList()
                });

                _logger.LogWarning("Partner anomalies detected for {PartnerId}: {AlertCount} alerts", partnerId, alerts.Count);
            }

            return alerts;
        }

        private static string DetermineHealthStatus(decimal latencyMs, decimal errorRate, long retryCount)
        {
            if (errorRate > 0.10m || latencyMs > 10000) return "critical";
            if (errorRate > 0.05m || latencyMs > 5000 || retryCount > 100) return "degraded";
            if (errorRate > 0.01m || latencyMs > 2000 || retryCount > 20) return "warning";
            return "healthy";
        }
    }
}
