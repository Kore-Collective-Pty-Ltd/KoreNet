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
    public interface ICompliancePolicyService
    {
        Task<CompliancePolicyEntity> CreatePolicyAsync(string tenantId, string framework, string controlId, string controlName, string description);
        Task<CompliancePolicyEntity?> GetPolicyAsync(string policyId);
        Task<CompliancePolicyEntity[]> ListPoliciesAsync(string tenantId, string? framework = null, string? status = null);
        Task<CompliancePolicyEntity> AssessPolicyAsync(string policyId, string status, string evidence, string assessor);
        Task<object> GetComplianceDashboardAsync(string tenantId);
        Task<object> GetComplianceMappingAsync(string tenantId);
    }

    public class CompliancePolicyService : ICompliancePolicyService
    {
        private readonly FabricDbContext _db;
        private readonly ILogger<CompliancePolicyService> _logger;

        public CompliancePolicyService(FabricDbContext db, ILogger<CompliancePolicyService> logger)
        {
            _db = db;
            _logger = logger;
        }

        public async Task<CompliancePolicyEntity> CreatePolicyAsync(string tenantId, string framework, string controlId, string controlName, string description)
        {
            var mappedControls = framework switch
            {
                "SOC2" => JsonSerializer.Serialize(new { iso27001 = MapSoc2ToIso(controlId), pci = MapSoc2ToPci(controlId), banking = MapSoc2ToBanking(controlId) }),
                "ISO27001" => JsonSerializer.Serialize(new { soc2 = MapIsoToSoc2(controlId), pci = "mapped", banking = "mapped" }),
                "PCI" => JsonSerializer.Serialize(new { soc2 = "mapped", iso27001 = "mapped", banking = "mapped" }),
                "BANKING" => JsonSerializer.Serialize(new { soc2 = "mapped", iso27001 = "mapped", pci = "mapped" }),
                _ => "{}"
            };

            var policy = new CompliancePolicyEntity
            {
                PolicyId = $"CMP-{Guid.NewGuid():N}"[..32],
                TenantId = tenantId,
                Framework = framework,
                ControlId = controlId,
                ControlName = controlName,
                Description = description,
                MappedControls = mappedControls,
                NextAssessmentAt = DateTime.UtcNow.AddDays(90),
                AuditHash = ComputeHash(tenantId, controlId)
            };
            _db.Set<CompliancePolicyEntity>().Add(policy);
            await _db.SaveChangesAsync();
            _logger.LogInformation("Compliance policy created: {PolicyId} framework={Framework} control={ControlId}", policy.PolicyId, framework, controlId);
            return policy;
        }

        public async Task<CompliancePolicyEntity?> GetPolicyAsync(string policyId)
        {
            return await _db.Set<CompliancePolicyEntity>().FindAsync(policyId);
        }

        public async Task<CompliancePolicyEntity[]> ListPoliciesAsync(string tenantId, string? framework = null, string? status = null)
        {
            var query = _db.Set<CompliancePolicyEntity>().Where(p => p.TenantId == tenantId);
            if (!string.IsNullOrEmpty(framework)) query = query.Where(p => p.Framework == framework);
            if (!string.IsNullOrEmpty(status)) query = query.Where(p => p.Status == status);
            return await query.OrderBy(p => p.Framework).ThenBy(p => p.ControlId).ToArrayAsync();
        }

        public async Task<CompliancePolicyEntity> AssessPolicyAsync(string policyId, string status, string evidence, string assessor)
        {
            var policy = await _db.Set<CompliancePolicyEntity>().FindAsync(policyId)
                ?? throw new InvalidOperationException($"Policy {policyId} not found");
            policy.Status = status;
            policy.Evidence = evidence;
            policy.Assessor = assessor;
            policy.LastAssessedAt = DateTime.UtcNow;
            policy.NextAssessmentAt = DateTime.UtcNow.AddDays(90);
            policy.Version++;
            policy.UpdatedAt = DateTime.UtcNow;
            policy.AuditHash = ComputeHash(policy.TenantId, policy.ControlId);
            await _db.SaveChangesAsync();
            return policy;
        }

        public async Task<object> GetComplianceDashboardAsync(string tenantId)
        {
            var policies = await _db.Set<CompliancePolicyEntity>().Where(p => p.TenantId == tenantId).ToArrayAsync();
            var byFramework = policies.GroupBy(p => p.Framework).Select(g => new
            {
                framework = g.Key,
                total = g.Count(),
                compliant = g.Count(p => p.Status == "compliant"),
                nonCompliant = g.Count(p => p.Status == "non_compliant"),
                notAssessed = g.Count(p => p.Status == "not_assessed")
            }).ToArray();
            return new { totalPolicies = policies.Length, byFramework, overallCompliance = policies.Length > 0 ? Math.Round((decimal)policies.Count(p => p.Status == "compliant") / policies.Length * 100, 1) : 0 };
        }

        public async Task<object> GetComplianceMappingAsync(string tenantId)
        {
            var policies = await _db.Set<CompliancePolicyEntity>().Where(p => p.TenantId == tenantId).ToArrayAsync();
            return new
            {
                frameworks = new[] { "SOC2", "ISO27001", "PCI", "BANKING" },
                mappings = policies.Select(p => new { p.PolicyId, p.Framework, p.ControlId, p.ControlName, p.Status, p.MappedControls }).ToArray()
            };
        }

        private static string MapSoc2ToIso(string controlId) => controlId.StartsWith("CC") ? $"A.{controlId[2..]}" : "A.12";
        private static string MapSoc2ToPci(string controlId) => controlId.StartsWith("CC") ? $"Req.{controlId[2..]}" : "Req.1";
        private static string MapSoc2ToBanking(string controlId) => $"BG-{controlId}";
        private static string MapIsoToSoc2(string controlId) => controlId.StartsWith("A.") ? $"CC{controlId[2..]}" : "CC1.0";

        private static string ComputeHash(string tenantId, string controlId)
        {
            using var sha = System.Security.Cryptography.SHA256.Create();
            var input = $"{tenantId}:{controlId}:{DateTime.UtcNow:O}";
            var hash = sha.ComputeHash(System.Text.Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(hash)[..32];
        }
    }
}
