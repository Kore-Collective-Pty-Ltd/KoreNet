using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Services;
using global::Common.Fabric.Audit;

namespace KoreNet.API.Services.EntityIntegration
{
    public interface IEntityReportingService
    {
        Task<EntityReport> GenerateHealthReportAsync(string entityId, DateTime? fromDate, DateTime? toDate);
        Task<EntityReport> GenerateUsageReportAsync(string entityId, DateTime? fromDate, DateTime? toDate);
        Task<EntityReport> GenerateComplianceReportAsync(string entityId, DateTime? fromDate, DateTime? toDate);
        Task<EntityReport> GenerateRiskPostureReportAsync(string entityId, DateTime? fromDate, DateTime? toDate);
    }

    public class EntityReport
    {
        public string ReportId { get; set; } = string.Empty;
        public string ReportType { get; set; } = string.Empty;
        public string EntityId { get; set; } = string.Empty;
        public Dictionary<string, object> ReportData { get; set; } = new();
        public DateTime GeneratedAt { get; set; }
    }

    public class EntityReportingService : IEntityReportingService
    {
        private readonly FabricDbContext _db;
        private readonly IKoreIdService _koreIdService;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<EntityReportingService> _logger;

        public EntityReportingService(
            FabricDbContext db,
            IKoreIdService koreIdService,
            IAuditTrail auditTrail,
            ILogger<EntityReportingService> logger)
        {
            _db = db;
            _koreIdService = koreIdService;
            _auditTrail = auditTrail;
            _logger = logger;
        }

        public async Task<EntityReport> GenerateHealthReportAsync(string entityId, DateTime? fromDate, DateTime? toDate)
        {
            var from = fromDate ?? DateTime.UtcNow.AddDays(-30);
            var to = toDate ?? DateTime.UtcNow;

            var entity = await _db.Entities.FirstOrDefaultAsync(e => e.EntityId == entityId);
            if (entity == null)
                throw new InvalidOperationException($"Entity {entityId} not found");

            var metrics = await _db.EntityMetricsSnapshots
                .Where(m => m.EntityId == entityId && m.RecordedAt >= from && m.RecordedAt <= to)
                .ToListAsync();

            var integrations = await _db.EntityIntegrations
                .Where(i => i.EntityId == entityId)
                .ToListAsync();

            var reportData = new Dictionary<string, object>
            {
                ["entityName"] = entity.EntityName,
                ["entityClass"] = entity.EntityClass,
                ["status"] = entity.Status,
                ["reportPeriod"] = new { from, to },
                ["metricsCount"] = metrics.Count,
                ["avgLatencyMs"] = metrics.Count > 0 ? (object)metrics.Average(m => (double)m.LatencyMs) : 0,
                ["avgErrorRate"] = metrics.Count > 0 ? (object)metrics.Average(m => (double)m.ErrorRate) : 0,
                ["avgThroughputRpm"] = metrics.Count > 0 ? (object)metrics.Average(m => m.ThroughputRpm) : 0,
                ["integrationsTotal"] = integrations.Count,
                ["integrationsActive"] = integrations.Count(i => i.Status == "active"),
                ["integrationsError"] = integrations.Count(i => i.Status == "error"),
                ["overallHealth"] = entity.Status == "active" ? "healthy" : entity.Status
            };

            var reportId = _koreIdService.GenerateEntityKoreId();

            await _auditTrail.LogAsync("entity_health_report_generated", new { reportId, entityId, from, to });

            return new EntityReport
            {
                ReportId = reportId,
                ReportType = "health",
                EntityId = entityId,
                ReportData = reportData,
                GeneratedAt = DateTime.UtcNow
            };
        }

        public async Task<EntityReport> GenerateUsageReportAsync(string entityId, DateTime? fromDate, DateTime? toDate)
        {
            var from = fromDate ?? DateTime.UtcNow.AddDays(-30);
            var to = toDate ?? DateTime.UtcNow;

            var entity = await _db.Entities.FirstOrDefaultAsync(e => e.EntityId == entityId);
            if (entity == null)
                throw new InvalidOperationException($"Entity {entityId} not found");

            var metrics = await _db.EntityMetricsSnapshots
                .Where(m => m.EntityId == entityId && m.RecordedAt >= from && m.RecordedAt <= to)
                .ToListAsync();

            var auditEvents = await _db.EntityAuditTrail
                .Where(a => a.EntityId == entityId && a.OccurredAt >= from && a.OccurredAt <= to)
                .CountAsync();

            var reportData = new Dictionary<string, object>
            {
                ["entityName"] = entity.EntityName,
                ["entityClass"] = entity.EntityClass,
                ["reportPeriod"] = new { from, to },
                ["totalApiCalls"] = metrics.Sum(m => m.ThroughputRpm),
                ["totalAuditEvents"] = auditEvents,
                ["peakThroughputRpm"] = metrics.Count > 0 ? metrics.Max(m => m.ThroughputRpm) : 0,
                ["avgDailyRequests"] = metrics.Count > 0 ? metrics.Sum(m => m.ThroughputRpm) / Math.Max(1, (to - from).Days) : 0,
                ["credentialUsage"] = await GetCredentialUsageAsync(entityId)
            };

            var reportId = _koreIdService.GenerateEntityKoreId();

            await _auditTrail.LogAsync("entity_usage_report_generated", new { reportId, entityId, from, to });

            return new EntityReport
            {
                ReportId = reportId,
                ReportType = "usage",
                EntityId = entityId,
                ReportData = reportData,
                GeneratedAt = DateTime.UtcNow
            };
        }

        public async Task<EntityReport> GenerateComplianceReportAsync(string entityId, DateTime? fromDate, DateTime? toDate)
        {
            var entity = await _db.Entities.FirstOrDefaultAsync(e => e.EntityId == entityId);
            if (entity == null)
                throw new InvalidOperationException($"Entity {entityId} not found");

            var complianceMappings = await _db.EntityComplianceMappings
                .Where(c => c.EntityId == entityId)
                .ToListAsync();

            var policies = await _db.EntityGovernancePolicies
                .Where(p => p.EntityId == entityId && p.IsActive)
                .ToListAsync();

            var reportData = new Dictionary<string, object>
            {
                ["entityName"] = entity.EntityName,
                ["entityClass"] = entity.EntityClass,
                ["totalControls"] = complianceMappings.Count,
                ["compliantControls"] = complianceMappings.Count(c => c.ComplianceStatus == "compliant"),
                ["pendingControls"] = complianceMappings.Count(c => c.ComplianceStatus == "pending"),
                ["nonCompliantControls"] = complianceMappings.Count(c => c.ComplianceStatus == "non_compliant"),
                ["overallComplianceScore"] = complianceMappings.Count > 0
                    ? Math.Round((decimal)complianceMappings.Count(c => c.ComplianceStatus == "compliant") / complianceMappings.Count * 100, 2)
                    : 100m,
                ["activePolicies"] = policies.Count,
                ["policyTypes"] = policies.Select(p => p.PolicyType).Distinct().ToList()
            };

            var reportId = _koreIdService.GenerateEntityKoreId();

            await _auditTrail.LogAsync("entity_compliance_report_generated", new { reportId, entityId });

            return new EntityReport
            {
                ReportId = reportId,
                ReportType = "compliance",
                EntityId = entityId,
                ReportData = reportData,
                GeneratedAt = DateTime.UtcNow
            };
        }

        public async Task<EntityReport> GenerateRiskPostureReportAsync(string entityId, DateTime? fromDate, DateTime? toDate)
        {
            var entity = await _db.Entities.FirstOrDefaultAsync(e => e.EntityId == entityId);
            if (entity == null)
                throw new InvalidOperationException($"Entity {entityId} not found");

            var riskAssessments = await _db.EntityRiskAssessments
                .Where(r => r.EntityId == entityId)
                .OrderByDescending(r => r.AssessedAt)
                .Take(10)
                .ToListAsync();

            var securityEvents = await _db.EntitySecurityEvents
                .Where(s => s.EntityId == entityId)
                .OrderByDescending(s => s.OccurredAt)
                .Take(50)
                .ToListAsync();

            var latestAssessment = riskAssessments.FirstOrDefault();

            var reportData = new Dictionary<string, object>
            {
                ["entityName"] = entity.EntityName,
                ["entityClass"] = entity.EntityClass,
                ["currentRiskScore"] = entity.RiskScore,
                ["currentRiskLevel"] = latestAssessment?.RiskLevel ?? "unknown",
                ["assessmentsInPeriod"] = riskAssessments.Count,
                ["securityEventsTotal"] = securityEvents.Count,
                ["criticalEvents"] = securityEvents.Count(e => e.Severity == "critical"),
                ["warningEvents"] = securityEvents.Count(e => e.Severity == "warning"),
                ["riskTrend"] = riskAssessments.Count >= 2
                    ? (riskAssessments[0].OverallRiskScore > riskAssessments[1].OverallRiskScore ? "improving" : "declining")
                    : "stable",
                ["lastAssessedAt"] = latestAssessment?.AssessedAt.ToString("O") ?? "never",
                ["nextAssessmentAt"] = latestAssessment?.NextAssessmentAt?.ToString("O") ?? "unscheduled"
            };

            var reportId = _koreIdService.GenerateEntityKoreId();

            await _auditTrail.LogAsync("entity_risk_posture_report_generated", new { reportId, entityId });

            return new EntityReport
            {
                ReportId = reportId,
                ReportType = "risk_posture",
                EntityId = entityId,
                ReportData = reportData,
                GeneratedAt = DateTime.UtcNow
            };
        }

        private async Task<object> GetCredentialUsageAsync(string entityId)
        {
            var credentials = await _db.EntityCredentials
                .Where(c => c.EntityId == entityId)
                .ToListAsync();

            return new
            {
                totalCredentials = credentials.Count,
                activeCredentials = credentials.Count(c => c.Status == "active"),
                expiredCredentials = credentials.Count(c => c.ExpiresAt.HasValue && c.ExpiresAt < DateTime.UtcNow),
                totalUsage = credentials.Sum(c => c.UsageCount)
            };
        }
    }
}
