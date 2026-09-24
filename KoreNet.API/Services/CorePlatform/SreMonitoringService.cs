using System;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Fabric.Data.Data;
using Fabric.Data.Entities.CorePlatform;

namespace KoreNet.API.Services.CorePlatform
{
    public interface ISreMonitoringService
    {
        Task<SreSloDefinitionEntity> CreateSloAsync(string tenantId, string serviceName, string metricName, decimal targetValue, string targetUnit, int windowDays, string alertConfig);
        Task<SreSloDefinitionEntity?> GetSloAsync(string sloId);
        Task<SreSloDefinitionEntity[]> ListSlosAsync(string tenantId);
        Task<SreSloDefinitionEntity> UpdateSloValueAsync(string sloId, decimal currentValue);
        Task RecordMetricAsync(string tenantId, string serviceName, string metricName, decimal value, string labels);
        Task<SreMetricsSnapshotEntity[]> GetMetricsAsync(string tenantId, string serviceName, DateTime from, DateTime to);
        Task<SreDashboardData> GetDashboardDataAsync(string tenantId);
    }

    public class SreDashboardData
    {
        public SreSloDefinitionEntity[] Slos { get; set; } = Array.Empty<SreSloDefinitionEntity>();
        public RailHealthData[] RailHealth { get; set; } = Array.Empty<RailHealthData>();
        public LatencyData[] LatencyMetrics { get; set; } = Array.Empty<LatencyData>();
        public AnomalyData[] Anomalies { get; set; } = Array.Empty<AnomalyData>();
    }

    public class RailHealthData
    {
        public string RailId { get; set; } = string.Empty;
        public string RailName { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public decimal Uptime { get; set; }
        public decimal Latency { get; set; }
        public int ErrorRate { get; set; }
        public DateTime LastChecked { get; set; }
    }

    public class LatencyData
    {
        public string ServiceName { get; set; } = string.Empty;
        public decimal P50 { get; set; }
        public decimal P95 { get; set; }
        public decimal P99 { get; set; }
        public DateTime RecordedAt { get; set; }
    }

    public class AnomalyData
    {
        public string ServiceName { get; set; } = string.Empty;
        public string MetricName { get; set; } = string.Empty;
        public string Severity { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public DateTime DetectedAt { get; set; }
    }

    public class SreMonitoringService : ISreMonitoringService
    {
        private readonly FabricDbContext _db;
        private readonly ILogger<SreMonitoringService> _logger;

        public SreMonitoringService(FabricDbContext db, ILogger<SreMonitoringService> logger)
        {
            _db = db;
            _logger = logger;
        }

        public async Task<SreSloDefinitionEntity> CreateSloAsync(string tenantId, string serviceName, string metricName, decimal targetValue, string targetUnit, int windowDays, string alertConfig)
        {
            var sloId = $"SLO-{Guid.NewGuid():N}"[..32];

            var errorBudget = JsonSerializer.Serialize(new
            {
                totalBudget = 100.0m - targetValue,
                remainingBudget = 100.0m - targetValue,
                consumedPercent = 0.0m,
                windowDays,
                resetAt = DateTime.UtcNow.AddDays(windowDays)
            });

            var slo = new SreSloDefinitionEntity
            {
                SloId = sloId,
                TenantId = tenantId,
                ServiceName = serviceName,
                MetricName = metricName,
                TargetValue = targetValue,
                TargetUnit = targetUnit,
                CurrentValue = targetValue,
                Status = "healthy",
                AlertConfig = alertConfig,
                ErrorBudget = errorBudget,
                WindowDays = windowDays,
                AuditHash = ComputeAuditHash(sloId, tenantId, serviceName)
            };

            _db.Set<SreSloDefinitionEntity>().Add(slo);
            await _db.SaveChangesAsync();

            _logger.LogInformation("SLO created: {SloId} service={Service} metric={Metric} target={Target}", sloId, serviceName, metricName, targetValue);
            return slo;
        }

        public async Task<SreSloDefinitionEntity?> GetSloAsync(string sloId)
        {
            return await _db.Set<SreSloDefinitionEntity>().FindAsync(sloId);
        }

        public async Task<SreSloDefinitionEntity[]> ListSlosAsync(string tenantId)
        {
            return await _db.Set<SreSloDefinitionEntity>()
                .Where(s => s.TenantId == tenantId)
                .OrderBy(s => s.ServiceName)
                .ThenBy(s => s.MetricName)
                .ToArrayAsync();
        }

        public async Task<SreSloDefinitionEntity> UpdateSloValueAsync(string sloId, decimal currentValue)
        {
            var slo = await _db.Set<SreSloDefinitionEntity>().FindAsync(sloId)
                ?? throw new InvalidOperationException($"SLO {sloId} not found");

            slo.CurrentValue = currentValue;
            slo.Status = currentValue >= slo.TargetValue ? "healthy" : (currentValue >= slo.TargetValue * 0.95m ? "warning" : "breached");
            slo.UpdatedAt = DateTime.UtcNow;

            var errorBudget = JsonSerializer.Serialize(new
            {
                totalBudget = 100.0m - slo.TargetValue,
                remainingBudget = Math.Max(0, currentValue - slo.TargetValue + (100.0m - slo.TargetValue)),
                consumedPercent = slo.TargetValue > 0 ? Math.Max(0, (slo.TargetValue - currentValue) / (100.0m - slo.TargetValue) * 100) : 0,
                windowDays = slo.WindowDays,
                resetAt = DateTime.UtcNow.AddDays(slo.WindowDays)
            });
            slo.ErrorBudget = errorBudget;

            await _db.SaveChangesAsync();
            return slo;
        }

        public async Task RecordMetricAsync(string tenantId, string serviceName, string metricName, decimal value, string labels)
        {
            var snapshot = new SreMetricsSnapshotEntity
            {
                TenantId = tenantId,
                ServiceName = serviceName,
                MetricName = metricName,
                Value = value,
                Labels = labels,
                RecordedAt = DateTime.UtcNow
            };

            _db.Set<SreMetricsSnapshotEntity>().Add(snapshot);
            await _db.SaveChangesAsync();
        }

        public async Task<SreMetricsSnapshotEntity[]> GetMetricsAsync(string tenantId, string serviceName, DateTime from, DateTime to)
        {
            return await _db.Set<SreMetricsSnapshotEntity>()
                .Where(m => m.TenantId == tenantId && m.ServiceName == serviceName && m.RecordedAt >= from && m.RecordedAt <= to)
                .OrderByDescending(m => m.RecordedAt)
                .Take(1000)
                .ToArrayAsync();
        }

        public async Task<SreDashboardData> GetDashboardDataAsync(string tenantId)
        {
            var slos = await ListSlosAsync(tenantId);

            var rails = await _db.Set<RailProvisionEntity>()
                .Where(r => r.TenantId == tenantId)
                .ToArrayAsync();

            var railHealth = rails.Select(r => new RailHealthData
            {
                RailId = r.RailId,
                RailName = r.RailName,
                Status = r.Status,
                Uptime = 99.99m,
                Latency = 12.5m,
                ErrorRate = 0,
                LastChecked = DateTime.UtcNow
            }).ToArray();

            return new SreDashboardData
            {
                Slos = slos,
                RailHealth = railHealth,
                LatencyMetrics = Array.Empty<LatencyData>(),
                Anomalies = Array.Empty<AnomalyData>()
            };
        }

        private static string ComputeAuditHash(string id, string tenantId, string name)
        {
            using var sha = SHA256.Create();
            var input = $"{id}:{tenantId}:{name}:{DateTime.UtcNow:O}";
            var hash = sha.ComputeHash(Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(hash)[..32];
        }
    }
}
