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
    public interface ISecurityEnforcementService
    {
        Task<ZeroTrustPolicyEntity> CreatePolicyAsync(string tenantId, string policyName, string policyType, string rules);
        Task<ZeroTrustPolicyEntity?> GetPolicyAsync(string policyId);
        Task<ZeroTrustPolicyEntity[]> ListPoliciesAsync(string tenantId, string? status = null);
        Task<ZeroTrustPolicyEntity> UpdatePolicyAsync(string policyId, string rules, string updatedBy);
        Task<SecurityEventEntity> RecordSecurityEventAsync(string tenantId, string eventType, string severity, string actorId, string sourceIp, string deviceFingerprint, string geoLocation, string eventData);
        Task<SecurityEventEntity[]> GetSecurityEventsAsync(string tenantId, string? severity = null, int limit = 100);
        Task<object> GetSecurityDashboardAsync(string tenantId);
    }

    public class SecurityEnforcementService : ISecurityEnforcementService
    {
        private readonly FabricDbContext _db;
        private readonly ILogger<SecurityEnforcementService> _logger;

        public SecurityEnforcementService(FabricDbContext db, ILogger<SecurityEnforcementService> logger)
        {
            _db = db;
            _logger = logger;
        }

        public async Task<ZeroTrustPolicyEntity> CreatePolicyAsync(string tenantId, string policyName, string policyType, string rules)
        {
            var policy = new ZeroTrustPolicyEntity
            {
                PolicyId = $"ZTP-{Guid.NewGuid():N}"[..32],
                TenantId = tenantId,
                PolicyName = policyName,
                PolicyType = policyType,
                Rules = rules,
                DeviceFingerprints = "[]",
                GeoVelocityConfig = JsonSerializer.Serialize(new { maxVelocityKmh = 900, windowMinutes = 60, blockOnViolation = true }),
                BehavioralBaseline = JsonSerializer.Serialize(new { loginHours = "06:00-22:00", typicalCountries = new[] { "ZA", "US", "GB" }, sessionDurationMinutes = 60 }),
                PrivilegeAnomalyConfig = JsonSerializer.Serialize(new { monitorEscalation = true, alertOnNewRole = true, blockUnusualAccess = true }),
                ContinuousAuthEnabled = true,
                ReauthIntervalMinutes = 15,
                AuditHash = ComputeHash(tenantId, policyName)
            };

            _db.Set<ZeroTrustPolicyEntity>().Add(policy);
            await _db.SaveChangesAsync();
            _logger.LogInformation("Zero trust policy created: {PolicyId} for tenant {TenantId}", policy.PolicyId, tenantId);
            return policy;
        }

        public async Task<ZeroTrustPolicyEntity?> GetPolicyAsync(string policyId)
        {
            return await _db.Set<ZeroTrustPolicyEntity>().FindAsync(policyId);
        }

        public async Task<ZeroTrustPolicyEntity[]> ListPoliciesAsync(string tenantId, string? status = null)
        {
            var query = _db.Set<ZeroTrustPolicyEntity>().Where(p => p.TenantId == tenantId);
            if (!string.IsNullOrEmpty(status)) query = query.Where(p => p.Status == status);
            return await query.OrderByDescending(p => p.CreatedAt).ToArrayAsync();
        }

        public async Task<ZeroTrustPolicyEntity> UpdatePolicyAsync(string policyId, string rules, string updatedBy)
        {
            var policy = await _db.Set<ZeroTrustPolicyEntity>().FindAsync(policyId)
                ?? throw new InvalidOperationException($"Policy {policyId} not found");
            policy.Rules = rules;
            policy.Version++;
            policy.UpdatedAt = DateTime.UtcNow;
            policy.AuditHash = ComputeHash(policy.TenantId, policy.PolicyName);
            await _db.SaveChangesAsync();
            return policy;
        }

        public async Task<SecurityEventEntity> RecordSecurityEventAsync(string tenantId, string eventType, string severity, string actorId, string sourceIp, string deviceFingerprint, string geoLocation, string eventData)
        {
            var evt = new SecurityEventEntity
            {
                TenantId = tenantId,
                EventType = eventType,
                Severity = severity,
                ActorId = actorId,
                SourceIp = sourceIp,
                DeviceFingerprint = deviceFingerprint,
                GeoLocation = geoLocation,
                EventData = eventData,
                AuditHash = ComputeHash(tenantId, eventType)
            };
            _db.Set<SecurityEventEntity>().Add(evt);
            await _db.SaveChangesAsync();
            if (severity == "critical" || severity == "high")
                _logger.LogWarning("High-severity security event: {EventType} for tenant {TenantId} from {SourceIp}", eventType, tenantId, sourceIp);
            return evt;
        }

        public async Task<SecurityEventEntity[]> GetSecurityEventsAsync(string tenantId, string? severity = null, int limit = 100)
        {
            var query = _db.Set<SecurityEventEntity>().Where(e => e.TenantId == tenantId);
            if (!string.IsNullOrEmpty(severity)) query = query.Where(e => e.Severity == severity);
            return await query.OrderByDescending(e => e.OccurredAt).Take(limit).ToArrayAsync();
        }

        public async Task<object> GetSecurityDashboardAsync(string tenantId)
        {
            var policies = await _db.Set<ZeroTrustPolicyEntity>().CountAsync(p => p.TenantId == tenantId && p.Status == "active");
            var criticalEvents = await _db.Set<SecurityEventEntity>().CountAsync(e => e.TenantId == tenantId && e.Severity == "critical" && e.Resolution == "pending");
            var highEvents = await _db.Set<SecurityEventEntity>().CountAsync(e => e.TenantId == tenantId && e.Severity == "high" && e.Resolution == "pending");
            var recentEvents = await _db.Set<SecurityEventEntity>().Where(e => e.TenantId == tenantId).OrderByDescending(e => e.OccurredAt).Take(10).ToArrayAsync();

            return new
            {
                activePolicies = policies,
                pendingCritical = criticalEvents,
                pendingHigh = highEvents,
                recentEvents = recentEvents.Select(e => new { e.Id, e.EventType, e.Severity, e.SourceIp, e.Resolution, e.OccurredAt }).ToArray()
            };
        }

        private static string ComputeHash(string tenantId, string name)
        {
            using var sha = System.Security.Cryptography.SHA256.Create();
            var input = $"{tenantId}:{name}:{DateTime.UtcNow:O}";
            var hash = sha.ComputeHash(System.Text.Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(hash)[..32];
        }
    }
}
