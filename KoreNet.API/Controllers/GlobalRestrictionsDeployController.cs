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
    /// Publishes globally deployed restriction policy changes after blanket lift / override workflows.
    /// </summary>
    [ApiController]
    [Route("api/v1/restrictions")]
    [Authorize(Policy = "MachineOrUser")]
    public class GlobalRestrictionsDeployController : ControllerBase
    {
        private readonly IAuditTrail _auditTrail;
        private readonly IUniversalVisibilityService _visibilityService;
        private readonly ILogger<GlobalRestrictionsDeployController> _logger;

        public GlobalRestrictionsDeployController(
            IAuditTrail auditTrail,
            IUniversalVisibilityService visibilityService,
            ILogger<GlobalRestrictionsDeployController> logger)
        {
            _auditTrail = auditTrail;
            _visibilityService = visibilityService;
            _logger = logger;
        }
        /// <summary>
        /// Publish globally deployed restriction overrides (post lift-blanket / GFO-36).
        /// POST /api/v1/restrictions/publish-global-deploy
        /// </summary>
        [HttpPost("publish-global-deploy")]
        public async Task<IActionResult> PublishGlobalDeploy([FromBody] Dictionary<string, object>? request)
        {
            var koreId = request?.GetValueOrDefault("koreId")?.ToString() ?? "";
            var uetr = global::Common.Fabric.Validation.UetrContract.RequireCanonical(
                request?.GetValueOrDefault("uetr")?.ToString());
            var deployId = $"GRD-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..8].ToUpper()}";

            _logger.LogInformation(
                "[Restrictions] Global deploy publish deployId={DeployId} koreId={KoreId}",
                deployId,
                koreId);

            await _visibilityService.BroadcastOperationAsync(
                "restrictions-publish-global-deploy",
                new Dictionary<string, object>
                {
                    ["deployId"] = deployId,
                    ["koreId"] = koreId,
                    ["uetr"] = uetr,
                    ["scope"] = "GLOBAL",
                    ["invisibilityBlanket"] = "LIFTED",
                    ["visibilityBlocks"] = "REVOKED",
                    ["timestamp"] = DateTime.UtcNow,
                });

            await _auditTrail.LogAsync("Restrictions.PublishGlobalDeploy", new
            {
                deployId,
                koreId,
                uetr,
                scope = "GLOBAL",
                published = true,
                timestamp = DateTime.UtcNow,
            });

            return Ok(new
            {
                success = true,
                deployId,
                koreId,
                uetr,
                status = "PUBLISHED_GLOBAL",
                scope = "GLOBAL",
                invisibilityBlanket = "LIFTED",
                restrictionsPublished = true,
                timestamp = DateTime.UtcNow,
            });
        }
    }
}
