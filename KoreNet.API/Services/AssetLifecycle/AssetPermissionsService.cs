using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services.AssetLifecycle
{
    public class PermissionCheckResult
    {
        public bool Allowed { get; set; }
        public string Reason { get; set; } = string.Empty;
        public List<string> RequiredApprovers { get; set; } = new();
        public List<string> PresentApprovers { get; set; } = new();
    }

    public interface IAssetPermissionsService
    {
        Task<PermissionCheckResult> CheckPermissionAsync(string assetId, string operation, string actor, string actorRole);
    }

    public class AssetPermissionsService : IAssetPermissionsService
    {
        private readonly FabricDbContext _db;
        private readonly ILogger<AssetPermissionsService> _logger;

        private static readonly Dictionary<string, HashSet<string>> PermissionsMatrix = new()
        {
            { "MINT", new() { "Issuer", "Compliance" } },
            { "BURN", new() { "Issuer", "Compliance", "Risk" } },
            { "TRANSFER", new() { "TreasuryOps" } },
            { "TRANSFER_LIQUIDITY", new() { "TreasuryOps" } },
            { "ENABLE_MONETISATION", new() { "Risk", "Compliance" } },
            { "DISSOLVE", new() { "Compliance", "Security" } },
            { "FREEZE", new() { "Compliance", "Risk", "Security" } },
            { "THROTTLE", new() { "Risk", "TreasuryOps" } },
            { "UNLOCK", new() { "Compliance", "Risk" } },
            { "REBALANCE", new() { "TreasuryOps" } },
            { "NTS_PROVISION", new() { "Issuer", "TreasuryOps" } },
            { "NTS_SUSPEND", new() { "Compliance", "Risk", "Security" } },
            { "NTS_DELETE", new() { "Compliance", "Security" } },
        };

        public AssetPermissionsService(FabricDbContext db, ILogger<AssetPermissionsService> logger)
        {
            _db = db;
            _logger = logger;
        }

        public async Task<PermissionCheckResult> CheckPermissionAsync(string assetId, string operation, string actor, string actorRole)
        {
            var asset = await _db.Assets.FirstOrDefaultAsync(a => a.AssetId == assetId);
            if (asset == null)
                return new PermissionCheckResult { Allowed = false, Reason = $"Asset {assetId} not found" };

            if (!PermissionsMatrix.TryGetValue(operation, out var requiredRoles))
            {
                _logger.LogWarning("No permission matrix entry for operation {Operation}, defaulting to allow", operation);
                return new PermissionCheckResult { Allowed = true, Reason = "No specific permission required" };
            }

            if (actorRole == "System" || actorRole == "Validator")
            {
                return new PermissionCheckResult
                {
                    Allowed = true,
                    Reason = "System/Validator role has elevated permissions",
                    RequiredApprovers = new List<string>(requiredRoles),
                    PresentApprovers = new List<string> { actorRole }
                };
            }

            if (!requiredRoles.Contains(actorRole))
            {
                return new PermissionCheckResult
                {
                    Allowed = false,
                    Reason = $"Operation {operation} requires role(s): {string.Join(", ", requiredRoles)}. Actor role '{actorRole}' is not authorized.",
                    RequiredApprovers = new List<string>(requiredRoles),
                    PresentApprovers = new List<string> { actorRole }
                };
            }

            if (asset.AssetClass == AssetClasses.REGULATED)
            {
                var restrictedOps = new HashSet<string> { "MINT", "BURN", "DISSOLVE", "ENABLE_MONETISATION" };
                if (restrictedOps.Contains(operation) && requiredRoles.Count > 1 && actorRole != "System")
                {
                    _logger.LogWarning("Regulated asset {AssetId} operation {Operation} accepted with single approver {Role} - multi-approval recommended",
                        assetId, operation, actorRole);
                }
            }

            _logger.LogInformation("Permission granted for {Operation} on asset {AssetId} to {Actor} ({Role})", operation, assetId, actor, actorRole);

            return new PermissionCheckResult
            {
                Allowed = true,
                Reason = "Permission granted",
                RequiredApprovers = new List<string>(requiredRoles),
                PresentApprovers = new List<string> { actorRole }
            };
        }
    }
}
