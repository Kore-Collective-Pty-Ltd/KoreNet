using System;
using System.Linq;
using System.Text.Json;
using System.Threading.Tasks;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Fabric.Data.Data;
using Fabric.Data.Entities.CorePlatform;

namespace KoreNet.API.Services.CorePlatform
{
    public interface IValidationGateService
    {
        Task<ValidationGateResultEntity> RunValidationGateAsync(string tenantId, string gateName, string validatedBy);
        Task<ValidationGateResultEntity?> GetGateResultAsync(string resultId);
        Task<ValidationGateResultEntity[]> GetGateResultsAsync(string tenantId);
        Task<object> GetReadinessReportAsync(string tenantId);
    }

    public class ValidationGateService : IValidationGateService
    {
        private readonly FabricDbContext _db;
        private readonly ILogger<ValidationGateService> _logger;

        public ValidationGateService(FabricDbContext db, ILogger<ValidationGateService> logger)
        {
            _db = db;
            _logger = logger;
        }

        public async Task<ValidationGateResultEntity> RunValidationGateAsync(string tenantId, string gateName, string validatedBy)
        {
            var monitoringLive = await _db.Set<SreSloDefinitionEntity>().AnyAsync(s => s.TenantId == tenantId);
            var logsVerified = await _db.Set<GovernanceAuditLogEntity>().AnyAsync(l => l.TenantId == tenantId);
            var securityActive = await _db.Set<ZeroTrustPolicyEntity>().AnyAsync(p => p.TenantId == tenantId && p.Status == "active");
            var railsValidated = await _db.Set<RailProvisionEntity>().AnyAsync(r => r.TenantId == tenantId && r.Status == "active");
            var failoverTested = await _db.Set<ReliabilityEventEntity>().AnyAsync(e => e.TenantId == tenantId && e.EventType == "failover_test");
            var reportingActive = await _db.Set<ReportSubscriptionEntity>().AnyAsync(r => r.TenantId == tenantId && r.Status == "active");

            var allPassed = monitoringLive && logsVerified && securityActive && railsValidated && failoverTested && reportingActive;

            var blockers = new System.Collections.Generic.List<string>();
            if (!monitoringLive) blockers.Add("Monitoring not configured");
            if (!logsVerified) blockers.Add("No audit logs present");
            if (!securityActive) blockers.Add("No active security policies");
            if (!railsValidated) blockers.Add("No validated rails");
            if (!failoverTested) blockers.Add("Failover not tested");
            if (!reportingActive) blockers.Add("No active report subscriptions");

            var result = new ValidationGateResultEntity
            {
                ResultId = $"VGR-{Guid.NewGuid():N}"[..32],
                TenantId = tenantId,
                GateName = gateName,
                Result = allPassed ? "passed" : "blocked",
                MonitoringLive = monitoringLive,
                LogsVerified = logsVerified,
                SecurityActive = securityActive,
                RailsValidated = railsValidated,
                FailoverTested = failoverTested,
                ReportingActive = reportingActive,
                CheckDetails = JsonSerializer.Serialize(new { monitoringLive, logsVerified, securityActive, railsValidated, failoverTested, reportingActive }),
                Blockers = JsonSerializer.Serialize(blockers),
                ValidatedBy = validatedBy,
                AuditHash = ComputeHash(tenantId, gateName)
            };
            _db.Set<ValidationGateResultEntity>().Add(result);
            await _db.SaveChangesAsync();
            _logger.LogInformation("Validation gate {GateName}: {Result} for tenant {TenantId}", gateName, result.Result, tenantId);
            return result;
        }

        public async Task<ValidationGateResultEntity?> GetGateResultAsync(string resultId)
        {
            return await _db.Set<ValidationGateResultEntity>().FindAsync(resultId);
        }

        public async Task<ValidationGateResultEntity[]> GetGateResultsAsync(string tenantId)
        {
            return await _db.Set<ValidationGateResultEntity>().Where(r => r.TenantId == tenantId).OrderByDescending(r => r.ValidatedAt).ToArrayAsync();
        }

        public async Task<object> GetReadinessReportAsync(string tenantId)
        {
            var latestGate = await _db.Set<ValidationGateResultEntity>().Where(r => r.TenantId == tenantId).OrderByDescending(r => r.ValidatedAt).FirstOrDefaultAsync();

            var tenantCount = await _db.Set<TenantProvisionEntity>().CountAsync(t => t.TenantId == tenantId);
            var railCount = await _db.Set<RailProvisionEntity>().CountAsync(r => r.TenantId == tenantId);
            var moduleCount = await _db.Set<ModuleRegistrationEntity>().CountAsync(m => m.TenantId == tenantId);
            var policyCount = await _db.Set<ZeroTrustPolicyEntity>().CountAsync(p => p.TenantId == tenantId && p.Status == "active");
            var complianceCount = await _db.Set<CompliancePolicyEntity>().CountAsync(c => c.TenantId == tenantId && c.Status == "compliant");
            var auditCount = await _db.Set<GovernanceAuditLogEntity>().CountAsync(l => l.TenantId == tenantId);

            return new
            {
                tenantId,
                readinessStatus = latestGate?.Result ?? "not_validated",
                lastValidatedAt = latestGate?.ValidatedAt,
                checks = latestGate != null ? new { latestGate.MonitoringLive, latestGate.LogsVerified, latestGate.SecurityActive, latestGate.RailsValidated, latestGate.FailoverTested, latestGate.ReportingActive } : null,
                inventory = new { tenants = tenantCount, rails = railCount, modules = moduleCount, securityPolicies = policyCount, compliantControls = complianceCount, auditLogs = auditCount },
                blockers = latestGate?.Blockers ?? "[]"
            };
        }

        private static string ComputeHash(string tenantId, string gateName)
        {
            using var sha = System.Security.Cryptography.SHA256.Create();
            var input = $"{tenantId}:{gateName}:{DateTime.UtcNow:O}";
            var hash = sha.ComputeHash(System.Text.Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(hash)[..32];
        }
    }
}
