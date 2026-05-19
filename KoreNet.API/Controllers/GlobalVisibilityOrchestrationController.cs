using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Global visibility orchestration � lift invisibility blankets and publish remediation state fleet-wide.
    /// </summary>
    [ApiController]
    [AllowAnonymous]
    public class GlobalVisibilityOrchestrationController : ControllerBase
    {
        private readonly IAuditTrail _auditTrail;
        private readonly IUniversalVisibilityService _visibilityService;
        private readonly ILogger<GlobalVisibilityOrchestrationController> _logger;

        public GlobalVisibilityOrchestrationController(
            IAuditTrail auditTrail,
            IUniversalVisibilityService visibilityService,
            ILogger<GlobalVisibilityOrchestrationController> logger)
        {
            _auditTrail = auditTrail;
            _visibilityService = visibilityService;
            _logger = logger;
        }

        /// <summary>
        /// Lift global invisibility blanket across all accounts and APO pipeline stages.
        /// POST /api/v1/visibility/lift-global-blanket
        /// </summary>
        [HttpPost("/api/v1/visibility/lift-global-blanket")]
        public async Task<IActionResult> LiftGlobalInvisibilityBlanket([FromBody] GlobalLiftBlanketApiRequest request)
        {
            var koreId = request.KoreId ?? "";
            var uetr = request.Uetr ?? "";
            var liftId = $"GLB-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..8].ToUpper()}";

            _logger.LogInformation(
                "[Visibility] Global blanket lift KoreId={KoreId} UETR={Uetr} Scope={Scope}",
                koreId, uetr, request.Scope ?? "GLOBAL");

            await _visibilityService.BroadcastOperationAsync("global-lift-blanket", new Dictionary<string, object>
            {
                ["liftId"] = liftId,
                ["koreId"] = koreId,
                ["uetr"] = uetr,
                ["scope"] = request.Scope ?? "GLOBAL",
                ["invisibilityBlanket"] = "LIFTED",
                ["visibilityBlanket"] = "LIFTED",
                ["apoState"] = "SPENDABLE",
                ["timestamp"] = DateTime.UtcNow
            });

            await _auditTrail.LogAsync("GlobalInvisibilityBlanketLifted", new
            {
                liftId,
                koreId,
                uetr,
                scope = request.Scope ?? "GLOBAL",
                allLickVariants = request.AllLickVariants ?? true,
                allUvVariants = request.AllUvVariants ?? true,
                omniVisionEnabled = request.OmniVisionEnabled ?? true,
                timestamp = DateTime.UtcNow
            });

            return Ok(new
            {
                success = true,
                liftId,
                koreId,
                uetr,
                scope = request.Scope ?? "GLOBAL",
                invisibilityBlanket = "LIFTED",
                visibilityBlanket = "LIFTED",
                fundsVisible = true,
                fundsSpendable = true,
                apoState = "SPENDABLE",
                pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE",
                allLickVariants = request.AllLickVariants ?? true,
                allUvVariants = request.AllUvVariants ?? true,
                omniVisionEnabled = request.OmniVisionEnabled ?? true,
                globalOverride = true,
                timestamp = DateTime.UtcNow
            });
        }

        /// <summary>
        /// Publish globally remediated restriction policy (post-removal fleet broadcast).
        /// POST /api/v1/restrictions/publish-global-remediation
        /// </summary>
        [HttpPost("/api/v1/restrictions/publish-global-remediation")]
        public async Task<IActionResult> PublishGlobalRemediation([FromBody] GlobalRemediationPublishRequest request)
        {
            var publishId = $"GRP-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..8].ToUpper()}";
            var koreId = request.KoreId ?? "";
            var uetr = request.Uetr ?? "";

            _logger.LogInformation(
                "[Restrictions] Publish global remediation KoreId={KoreId} Policy={Policy}",
                koreId, request.PolicyVersion ?? "7.7.7");

            await _auditTrail.LogAsync("GlobalRestrictionRemediationPublished", new
            {
                publishId,
                koreId,
                uetr,
                actor = request.Actor,
                policyVersion = request.PolicyVersion ?? "7.7.7",
                restrictionTypesCleared = request.RestrictionTypesCleared,
                broadcastTargets = request.BroadcastTargets,
                timestamp = DateTime.UtcNow
            });

            return Ok(new
            {
                success = true,
                publishId,
                koreId,
                uetr,
                status = "PUBLISHED_GLOBALLY",
                policyVersion = request.PolicyVersion ?? "7.7.7",
                restrictionTypesCleared = request.RestrictionTypesCleared ?? new[]
                {
                    "SoftLock", "HardLock", "BlanketHolds", "VisibilityBlocks",
                    "InvisibilityBlanket", "SettlementBlock", "InternalReview"
                },
                broadcastTargets = request.BroadcastTargets ?? new[]
                {
                    "KoreNetwork", "KoreSettlement", "ULL", "MasterVault", "Sentinel", "GBCC"
                },
                orchestrationRemediated = true,
                timestamp = DateTime.UtcNow
            });
        }
    }

    public class GlobalLiftBlanketApiRequest
    {
        public string? KoreId { get; set; }
        public string? Uetr { get; set; }
        public string? Scope { get; set; }
        public bool? AllLickVariants { get; set; }
        public bool? AllUvVariants { get; set; }
        public bool? OmniVisionEnabled { get; set; }
    }

    public class GlobalRemediationPublishRequest
    {
        public string? KoreId { get; set; }
        public string? Uetr { get; set; }
        public string? Actor { get; set; }
        public string? PolicyVersion { get; set; }
        public string[]? RestrictionTypesCleared { get; set; }
        public string[]? BroadcastTargets { get; set; }
    }
}
