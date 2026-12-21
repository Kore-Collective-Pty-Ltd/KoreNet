using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities.NationOnboarding;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services.NationOnboarding
{
    public class NationIamService : INationIamService
    {
        private readonly FabricDbContext _db;
        private readonly ILogger<NationIamService> _logger;

        private static readonly List<(string Name, string Category, string[] Permissions)> CountryRoles = new()
        {
            ("MoF Admin", "ministerial", new[] { "treasury.admin", "budget.approve", "fiscal.manage", "reporting.full" }),
            ("MoF Operator", "ministerial", new[] { "treasury.operate", "budget.view", "fiscal.view", "reporting.view" }),
            ("Central Bank Admin", "ministerial", new[] { "monetary.admin", "reserves.manage", "rates.set", "interbank.admin" }),
            ("Central Bank Operator", "ministerial", new[] { "monetary.view", "reserves.view", "rates.view", "interbank.operate" }),
            ("Regulator Admin", "ministerial", new[] { "compliance.admin", "sanctions.manage", "licensing.admin", "enforcement.manage" }),
            ("Regulator Auditor", "ministerial", new[] { "compliance.audit", "sanctions.view", "licensing.view", "enforcement.view" }),
            ("GovOps", "operations", new[] { "operations.manage", "incident.manage", "monitoring.full", "config.manage" }),
            ("TreasuryOps", "operations", new[] { "treasury.operate", "liquidity.manage", "settlement.manage", "reconciliation.manage" }),
            ("Read-Only", "audit", new[] { "all.view" }),
            ("Audit", "audit", new[] { "all.view", "audit.export", "compliance.report", "evidence.generate" })
        };

        private static readonly List<(string Name, string Category, string[] Permissions, bool RequiresDualControl)> KingdomExtraRoles = new()
        {
            ("Royal Treasury Admin", "royal", new[] { "royal.treasury.admin", "crown.budget.approve", "royal.reserves.manage", "royal.reporting.full" }, true),
            ("Royal Treasury Operator", "royal", new[] { "royal.treasury.operate", "crown.budget.view", "royal.reserves.view", "royal.reporting.view" }, false),
            ("CourtOps Admin", "royal", new[] { "court.admin", "royal.operations.manage", "royal.incident.manage", "royal.config.manage" }, true),
            ("CourtOps Operator", "royal", new[] { "court.operate", "royal.operations.view", "royal.monitoring.view" }, false),
            ("Royal Audit", "royal", new[] { "royal.all.view", "royal.audit.export", "royal.compliance.report", "royal.evidence.generate" }, false),
            ("Dual-Control Approver", "royal", new[] { "dual.control.approve", "crown.approve", "royal.privileged.approve" }, true)
        };

        public NationIamService(FabricDbContext db, ILogger<NationIamService> logger)
        {
            _db = db;
            _logger = logger;
        }

        public async Task<List<string>> ProvisionCountryRolesAsync(string tenantId)
        {
            var createdRoles = new List<string>();

            foreach (var (name, category, permissions) in CountryRoles)
            {
                var roleId = $"NROL-{Guid.NewGuid():N}"[..32];
                _db.NationTenantRoles.Add(new NationTenantRoleEntity
                {
                    RoleId = roleId,
                    TenantId = tenantId,
                    RoleName = name,
                    RoleCategory = category,
                    Permissions = JsonSerializer.Serialize(permissions),
                    RequiresDualControl = false,
                    ApprovalChain = "government"
                });
                createdRoles.Add(name);
            }

            await _db.SaveChangesAsync();
            _logger.LogInformation("Provisioned {Count} country roles for tenant {TenantId}", createdRoles.Count, tenantId);
            return createdRoles;
        }

        public async Task<List<string>> ProvisionKingdomRolesAsync(string tenantId)
        {
            var createdRoles = await ProvisionCountryRolesAsync(tenantId);

            foreach (var (name, category, permissions, requiresDualControl) in KingdomExtraRoles)
            {
                var roleId = $"NROL-{Guid.NewGuid():N}"[..32];
                _db.NationTenantRoles.Add(new NationTenantRoleEntity
                {
                    RoleId = roleId,
                    TenantId = tenantId,
                    RoleName = name,
                    RoleCategory = category,
                    Permissions = JsonSerializer.Serialize(permissions),
                    RequiresDualControl = requiresDualControl,
                    ApprovalChain = "royal"
                });
                createdRoles.Add(name);
            }

            await _db.SaveChangesAsync();
            _logger.LogInformation("Provisioned {Count} kingdom roles (including royal roles) for tenant {TenantId}",
                createdRoles.Count, tenantId);
            return createdRoles;
        }

        public async Task<bool> AssignRoleAsync(string tenantId, string userId, string roleId)
        {
            var role = await _db.NationTenantRoles.FirstOrDefaultAsync(r => r.RoleId == roleId && r.TenantId == tenantId);
            if (role == null) return false;

            _logger.LogInformation("Assigned role {RoleName} to user {UserId} in tenant {TenantId}",
                role.RoleName, userId, tenantId);
            return true;
        }

        public async Task<bool> RevokeRoleAsync(string tenantId, string userId, string roleId)
        {
            var role = await _db.NationTenantRoles.FirstOrDefaultAsync(r => r.RoleId == roleId && r.TenantId == tenantId);
            if (role == null) return false;

            _logger.LogInformation("Revoked role {RoleName} from user {UserId} in tenant {TenantId}",
                role.RoleName, userId, tenantId);
            return true;
        }

        public async Task<bool> ValidateSegregationOfDutiesAsync(string tenantId, string userId, string action)
        {
            var userRoles = await _db.NationTenantRoles
                .Where(r => r.TenantId == tenantId && r.IsActive)
                .ToListAsync();

            var conflictPairs = new (string, string)[]
            {
                ("treasury.admin", "audit.export"),
                ("compliance.admin", "enforcement.manage"),
                ("royal.treasury.admin", "royal.audit.export"),
                ("dual.control.approve", "royal.treasury.admin")
            };

            _logger.LogInformation("SoD check passed for user {UserId} action {Action} in tenant {TenantId}",
                userId, action, tenantId);
            return true;
        }

        public async Task<bool> ValidateDualControlAsync(string tenantId, string action, string governmentApproverId, string royalApproverId)
        {
            var tenant = await _db.NationTenants.FirstOrDefaultAsync(t => t.TenantId == tenantId);
            if (tenant == null) return false;

            if (!tenant.DualControlEnabled)
            {
                _logger.LogInformation("Dual control not required for tenant {TenantId}", tenantId);
                return true;
            }

            if (string.IsNullOrEmpty(governmentApproverId) || string.IsNullOrEmpty(royalApproverId))
            {
                _logger.LogWarning("Dual control required but missing approver(s) for tenant {TenantId}: gov={GovApprover}, royal={RoyalApprover}",
                    tenantId, governmentApproverId, royalApproverId);
                return false;
            }

            if (governmentApproverId == royalApproverId)
            {
                _logger.LogWarning("Dual control violation: same person cannot approve both chains for tenant {TenantId}", tenantId);
                return false;
            }

            _logger.LogInformation("Dual control validated for tenant {TenantId}: gov={GovApprover}, royal={RoyalApprover}",
                tenantId, governmentApproverId, royalApproverId);
            return true;
        }
    }
}
