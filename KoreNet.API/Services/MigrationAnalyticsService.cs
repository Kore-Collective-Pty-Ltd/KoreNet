using System;
using System.Collections.Generic;
using System.Diagnostics.CodeAnalysis;
using System.Linq;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Caching.Distributed;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Audit;

namespace KoreNet.API.Services
{
    public interface IMigrationAnalyticsService
    {
        Task<MigrationDashboardMetrics> GetDashboardMetricsAsync(DateTime startDate, DateTime endDate, CancellationToken ct = default);
        Task<List<MigrationTrend>> GetMigrationTrendsAsync(int days, CancellationToken ct = default);
        Task<MigrationPerformanceReport> GeneratePerformanceReportAsync(string migrationId, CancellationToken ct = default);
        Task TrackMigrationEventAsync(string migrationId, string eventType, Dictionary<string, object> metadata, CancellationToken ct = default);
    }

    public class MigrationAnalyticsService : IMigrationAnalyticsService
    {
        private readonly ILogger<MigrationAnalyticsService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IDistributedCache _cache;

        private static readonly DistributedCacheEntryOptions EventsTtl =
            new() { AbsoluteExpirationRelativeToNow = TimeSpan.FromDays(30) };
        private static readonly DistributedCacheEntryOptions StageTtl =
            new() { AbsoluteExpirationRelativeToNow = TimeSpan.FromDays(7) };

        private const string EventsKey = "analytics:migration:events";
        private static string StageKey(string migrationId) => $"analytics:migration:stages:{migrationId}";

        public MigrationAnalyticsService(
            ILogger<MigrationAnalyticsService> logger,
            IAuditTrail auditTrail,
            IDistributedCache cache)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _cache = cache;
        }

        private async Task<List<MigrationEventRecord>> GetEventsAsync()
        {
            var raw = await _cache.GetStringAsync(EventsKey);
            return raw != null ? JsonSerializer.Deserialize<List<MigrationEventRecord>>(raw) ?? new() : new();
        }

        private async Task SaveEventsAsync(List<MigrationEventRecord> events)
            => await _cache.SetStringAsync(EventsKey, JsonSerializer.Serialize(events), EventsTtl);

        [SuppressMessage("Security", "CA2254:Template should be a static expression", Justification = "Using structured logging with parameterized values prevents log injection")]
        public async Task<MigrationDashboardMetrics> GetDashboardMetricsAsync(
            DateTime startDate,
            DateTime endDate,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Getting dashboard metrics from {StartDate} to {EndDate}", startDate, endDate);

            var events = await GetEventsAsync();
            var period = events.Where(e => e.Timestamp >= startDate && e.Timestamp <= endDate).ToList();

            var migrations = period.Where(e => e.EventType == "MIGRATION_STARTED").Select(e => e.MigrationId).Distinct().ToList();
            var completed = period.Where(e => e.EventType == "MIGRATION_COMPLETED").Select(e => e.MigrationId).Distinct().ToHashSet();
            var failed = period.Where(e => e.EventType == "MIGRATION_FAILED").Select(e => e.MigrationId).Distinct().ToHashSet();
            var rollbacks = period.Count(e => e.EventType == "MIGRATION_ROLLBACK_STARTED");

            var durations = new List<double>();
            foreach (var id in completed)
            {
                var start = period.FirstOrDefault(e => e.MigrationId == id && e.EventType == "MIGRATION_STARTED");
                var end = period.FirstOrDefault(e => e.MigrationId == id && e.EventType == "MIGRATION_COMPLETED");
                if (start != null && end != null)
                    durations.Add((end.Timestamp - start.Timestamp).TotalMinutes);
            }

            return new MigrationDashboardMetrics
            {
                TotalMigrations = migrations.Count,
                SuccessfulMigrations = completed.Count,
                FailedMigrations = failed.Count,
                SuccessRate = migrations.Count > 0 ? (double)completed.Count / migrations.Count * 100 : 0,
                AverageDurationMinutes = durations.Count > 0 ? durations.Average() : 0,
                TotalUsersProcessed = migrations.Count,
                BiometricVerifications = period.Count(e => e.EventType == "BIOMETRIC_VERIFIED"),
                FraudDetectionBlocks = period.Count(e => e.EventType == "FRAUD_BLOCKED"),
                RollbacksExecuted = rollbacks,
                ComplianceDocumentsGenerated = period.Count(e => e.EventType == "COMPLIANCE_DOCUMENT_GENERATED"),
                PeriodStart = startDate,
                PeriodEnd = endDate,
                GeneratedAt = DateTime.UtcNow
            };
        }

        [SuppressMessage("Security", "CA2254:Template should be a static expression", Justification = "Using structured logging with parameterized values prevents log injection")]
        public async Task<List<MigrationTrend>> GetMigrationTrendsAsync(int days, CancellationToken ct = default)
        {
            _logger.LogInformation("Getting migration trends for {Days} days", days);

            var events = await GetEventsAsync();
            var cutoff = DateTime.UtcNow.AddDays(-days);
            var recent = events.Where(e => e.Timestamp >= cutoff).ToList();

            var trends = new List<MigrationTrend>();
            for (int i = 0; i < days; i++)
            {
                var day = DateTime.UtcNow.Date.AddDays(-i);
                var dayEvents = recent.Where(e => e.Timestamp.Date == day).ToList();
                var started = dayEvents.Where(e => e.EventType == "MIGRATION_STARTED").Select(e => e.MigrationId).Distinct().ToList();
                var completed = dayEvents.Where(e => e.EventType == "MIGRATION_COMPLETED").Select(e => e.MigrationId).Distinct().ToHashSet();
                var failed = dayEvents.Where(e => e.EventType == "MIGRATION_FAILED").Select(e => e.MigrationId).Distinct().ToHashSet();

                var durations = new List<double>();
                foreach (var id in completed)
                {
                    var s = dayEvents.FirstOrDefault(e => e.MigrationId == id && e.EventType == "MIGRATION_STARTED");
                    var f = dayEvents.FirstOrDefault(e => e.MigrationId == id && e.EventType == "MIGRATION_COMPLETED");
                    if (s != null && f != null) durations.Add((f.Timestamp - s.Timestamp).TotalMinutes);
                }

                trends.Add(new MigrationTrend
                {
                    Date = day,
                    TotalMigrations = started.Count,
                    SuccessfulMigrations = completed.Count,
                    FailedMigrations = failed.Count,
                    AverageDurationMinutes = durations.Count > 0 ? durations.Average() : 0
                });
            }

            return trends.OrderBy(t => t.Date).ToList();
        }

        [SuppressMessage("Security", "CA2254:Template should be a static expression", Justification = "Using structured logging with parameterized values prevents log injection")]
        public async Task<MigrationPerformanceReport> GeneratePerformanceReportAsync(
            string migrationId,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Generating performance report for migration {MigrationId}", migrationId);

            var raw = await _cache.GetStringAsync(StageKey(migrationId));
            var stages = raw != null ? JsonSerializer.Deserialize<List<StagePerformance>>(raw) ?? new() : new List<StagePerformance>();
            var totalSeconds = stages.Sum(s => s.DurationSeconds);

            foreach (var stage in stages)
                stage.PercentageOfTotal = totalSeconds > 0 ? (double)stage.DurationSeconds / totalSeconds * 100 : 0;

            var bottlenecks = stages
                .Where(s => s.PercentageOfTotal > 30)
                .Select(s => s.Stage)
                .ToList();

            var recommendations = new List<string>();
            if (bottlenecks.Any())
                recommendations.Add($"Optimize stages: {string.Join(", ", bottlenecks)} which consume >30% of total time");
            if (totalSeconds > 600)
                recommendations.Add("Migration duration exceeds 10 minutes — consider parallelizing independent stages");

            return new MigrationPerformanceReport
            {
                MigrationId = migrationId,
                TotalDurationSeconds = totalSeconds,
                StageBreakdown = stages,
                BottleneckStages = bottlenecks,
                Recommendations = recommendations,
                GeneratedAt = DateTime.UtcNow
            };
        }

        [SuppressMessage("Security", "CA2254:Template should be a static expression", Justification = "Using structured logging with parameterized values prevents log injection")]
        public async Task TrackMigrationEventAsync(
            string migrationId,
            string eventType,
            Dictionary<string, object> metadata,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Tracking analytics event {EventType} for migration {MigrationId}", eventType, migrationId);

            var events = await GetEventsAsync();
            events.Add(new MigrationEventRecord
            {
                MigrationId = migrationId,
                EventType = eventType,
                Timestamp = DateTime.UtcNow,
                Metadata = metadata
            });
            // Keep rolling 90-day window — cap at 50 000 events
            if (events.Count > 50_000)
                events = events.Skip(events.Count - 50_000).ToList();
            await SaveEventsAsync(events);

            // Track stage timing when start/end events are recorded
            if (eventType.EndsWith("_STAGE_COMPLETED", StringComparison.OrdinalIgnoreCase))
            {
                var stageName = eventType.Replace("_STAGE_COMPLETED", "", StringComparison.OrdinalIgnoreCase);
                if (metadata.TryGetValue("durationSeconds", out var dur) && dur is JsonElement je && je.TryGetInt32(out var durationSec))
                {
                    var stageRaw = await _cache.GetStringAsync(StageKey(migrationId));
                    var stages = stageRaw != null ? JsonSerializer.Deserialize<List<StagePerformance>>(stageRaw) ?? new() : new List<StagePerformance>();
                    stages.Add(new StagePerformance { Stage = stageName, DurationSeconds = durationSec });
                    await _cache.SetStringAsync(StageKey(migrationId), JsonSerializer.Serialize(stages), StageTtl);
                }
            }

            await _auditTrail.LogAsync("MIGRATION_ANALYTICS_EVENT", new
            {
                migrationId,
                eventType,
                metadata,
                timestamp = DateTime.UtcNow
            });
        }
    }

    public class MigrationDashboardMetrics
    {
        public int TotalMigrations { get; set; }
        public int SuccessfulMigrations { get; set; }
        public int FailedMigrations { get; set; }
        public double SuccessRate { get; set; }
        public double AverageDurationMinutes { get; set; }
        public int TotalUsersProcessed { get; set; }
        public int BiometricVerifications { get; set; }
        public int FraudDetectionBlocks { get; set; }
        public int RollbacksExecuted { get; set; }
        public int ComplianceDocumentsGenerated { get; set; }
        public DateTime PeriodStart { get; set; }
        public DateTime PeriodEnd { get; set; }
        public DateTime GeneratedAt { get; set; }
    }

    public class MigrationTrend
    {
        public DateTime Date { get; set; }
        public int TotalMigrations { get; set; }
        public int SuccessfulMigrations { get; set; }
        public int FailedMigrations { get; set; }
        public double AverageDurationMinutes { get; set; }
    }

    public class MigrationPerformanceReport
    {
        public string MigrationId { get; set; } = string.Empty;
        public int TotalDurationSeconds { get; set; }
        public List<StagePerformance> StageBreakdown { get; set; } = new();
        public List<string> BottleneckStages { get; set; } = new();
        public List<string> Recommendations { get; set; } = new();
        public DateTime GeneratedAt { get; set; }
    }

    public class StagePerformance
    {
        public string Stage { get; set; } = string.Empty;
        public int DurationSeconds { get; set; }
        public double PercentageOfTotal { get; set; }
    }

    public class MigrationEventRecord
    {
        public string MigrationId { get; set; } = string.Empty;
        public string EventType { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public Dictionary<string, object> Metadata { get; set; } = new();
    }
}
