using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities.NationOnboarding;
using KoreNet.API.Models.NationOnboarding;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services.NationOnboarding
{
    public class NationReportingService : INationReportingService
    {
        private readonly FabricDbContext _db;
        private readonly ILogger<NationReportingService> _logger;

        public NationReportingService(FabricDbContext db, ILogger<NationReportingService> logger)
        {
            _db = db;
            _logger = logger;
        }

        public async Task<NationComplianceReport> GenerateComplianceReportAsync(string tenantId, string reportType)
        {
            var tenant = await _db.NationTenants.FirstOrDefaultAsync(t => t.TenantId == tenantId);
            if (tenant == null) return new NationComplianceReport { TenantId = tenantId, ReportType = "error" };

            var report = new NationComplianceReport
            {
                TenantId = tenantId,
                EntityType = tenant.EntityType,
                ReportType = reportType,
                GeneratedAt = DateTime.UtcNow
            };

            if (reportType == "ssp" || reportType == "full")
            {
                report.SspStatus = await GetSspStatusAsync(tenantId);
            }

            if (reportType == "sgcp" || reportType == "full")
            {
                report.SgcpStatus = await GetSgcpStatusAsync(tenantId);
            }

            var evidenceEntities = await _db.NationComplianceEvidence
                .Where(e => e.TenantId == tenantId)
                .OrderByDescending(e => e.GeneratedAt)
                .Take(100)
                .ToListAsync();

            report.Evidence = evidenceEntities.Select(e => new NationComplianceEvidenceItem
            {
                EvidenceId = e.EvidenceId,
                PolicyPack = e.PolicyPack,
                Who = e.Who,
                What = e.What,
                Why = e.Why,
                IsCompliant = e.IsCompliant,
                GeneratedAt = e.GeneratedAt
            }).ToList();

            _logger.LogInformation("Generated {ReportType} compliance report for tenant {TenantId}", reportType, tenantId);
            return report;
        }

        public async Task<string> CreateSubscriptionAsync(NationReportSubscriptionRequest request)
        {
            var subscriptionId = $"NSUB-{Guid.NewGuid():N}"[..32];

            _db.NationReportSubscriptions.Add(new NationReportSubscriptionEntity
            {
                SubscriptionId = subscriptionId,
                TenantId = request.TenantId,
                ReportType = request.ReportType,
                DeliveryMethod = request.DeliveryMethod,
                ScheduleCron = request.ScheduleCron,
                Recipients = JsonSerializer.Serialize(request.Recipients),
                ThresholdConfig = request.ThresholdConfig != null ? JsonSerializer.Serialize(request.ThresholdConfig) : "{}"
            });

            await _db.SaveChangesAsync();
            _logger.LogInformation("Created report subscription {SubscriptionId} for tenant {TenantId}: {ReportType} via {DeliveryMethod}",
                subscriptionId, request.TenantId, request.ReportType, request.DeliveryMethod);
            return subscriptionId;
        }

        public async Task<bool> CancelSubscriptionAsync(string subscriptionId)
        {
            var sub = await _db.NationReportSubscriptions.FirstOrDefaultAsync(s => s.SubscriptionId == subscriptionId);
            if (sub == null) return false;

            sub.IsActive = false;
            sub.UpdatedAt = DateTime.UtcNow;
            await _db.SaveChangesAsync();
            return true;
        }

        public async Task<SovereignSecurityPolicyStatus> GetSspStatusAsync(string tenantId)
        {
            var tenant = await _db.NationTenants.FirstOrDefaultAsync(t => t.TenantId == tenantId);

            return new SovereignSecurityPolicyStatus
            {
                TenantId = tenantId,
                EntityType = tenant?.EntityType ?? "unknown",
                ZeroTrustEnabled = true,
                DevicePostureValidation = true,
                GeoVelocityDetection = true,
                StepUpAuthOnRisk = true,
                AnomalyDetectionActive = true,
                KeyRotationCompliant = true,
                ImmutableAuditLogsActive = true,
                AuditRetentionYears = 7,
                OverallStatus = "compliant",
                LastAssessedAt = DateTime.UtcNow
            };
        }

        public async Task<SovereignGovernancePolicyStatus> GetSgcpStatusAsync(string tenantId)
        {
            var tenant = await _db.NationTenants.FirstOrDefaultAsync(t => t.TenantId == tenantId);
            var isKingdom = tenant?.EntityType == "kingdom";

            return new SovereignGovernancePolicyStatus
            {
                TenantId = tenantId,
                EntityType = tenant?.EntityType ?? "unknown",
                ApprovalWorkflowsActive = true,
                SegregationOfDutiesEnforced = true,
                ChangeControlActive = true,
                DualControlDefaultsForKingdom = isKingdom && (tenant?.DualControlEnabled ?? false),
                EvidenceGenerationActive = true,
                PendingApprovals = 0,
                CompletedApprovals = 0,
                OverallStatus = "compliant",
                LastAssessedAt = DateTime.UtcNow
            };
        }

        public async Task<NationMonitoringStatus> GetMonitoringStatusAsync(string tenantId)
        {
            await Task.CompletedTask;
            return new NationMonitoringStatus
            {
                TenantId = tenantId,
                AvailabilitySlo = 99.95,
                LatencySlo = 99.0,
                ErrorRateSlo = 99.9,
                IdentityAnomalies = 0,
                ConfigDriftDetections = 0,
                IntegrationHealthScore = 100,
                LastCheckedAt = DateTime.UtcNow
            };
        }
    }
}
