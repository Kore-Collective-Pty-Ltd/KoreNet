using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Audit;

namespace KoreNet.API.Services
{
    public interface IRoleAssignmentService
    {
        Task<List<string>> AssignRolesAsync(string userId, List<string> requestedPermissions, CancellationToken ct = default);
    }

    public class RoleAssignmentService : IRoleAssignmentService
    {
        private readonly ILogger<RoleAssignmentService> _logger;
        private readonly IAuditTrail _auditTrail;

        private static readonly Dictionary<string, int> PermissionLevels = new()
        {
            { "vault.read", 1 },
            { "vault.write", 2 },
            { "transfer.read", 1 },
            { "transfer.write", 3 },
            { "admin", 5 },
            { "vault_admin", 4 },
            { "compliance_officer", 3 }
        };

        public RoleAssignmentService(
            ILogger<RoleAssignmentService> logger,
            IAuditTrail auditTrail)
        {
            _logger = logger;
            _auditTrail = auditTrail;
        }

        public async Task<List<string>> AssignRolesAsync(string userId, List<string> requestedPermissions, CancellationToken ct = default)
        {
            _logger.LogInformation("Assigning roles to user {UserId}, requested: {Permissions}", 
                userId, string.Join(", ", requestedPermissions));

            var assignedRoles = new List<string>();
            var deniedRoles = new List<string>();

            foreach (var permission in requestedPermissions)
            {
                if (PermissionLevels.TryGetValue(permission, out var level))
                {
                    if (level <= 3)
                    {
                        assignedRoles.Add(permission);
                    }
                    else
                    {
                        deniedRoles.Add(permission);
                        _logger.LogWarning("Permission {Permission} requires approval for user {UserId}", permission, userId);
                    }
                }
                else
                {
                    _logger.LogWarning("Unknown permission {Permission} requested by user {UserId}", permission, userId);
                }
            }

            if (assignedRoles.Count == 0)
            {
                assignedRoles.Add("vault.read");
                assignedRoles.Add("transfer.read");
            }

            await _auditTrail.LogAsync("ROLES_ASSIGNED", new
            {
                userId,
                assignedRoles,
                deniedRoles,
                requestedPermissions,
                timestamp = DateTime.UtcNow
            });

            return assignedRoles;
        }
    }
}
