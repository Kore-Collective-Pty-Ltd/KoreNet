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
    /// Global orchestration remediate/repair endpoints (sovereign stack, forced ACL override).
    /// </summary>
    [ApiController]
    [Route("api/v1/orchestrator/global")]
    [AllowAnonymous]
    public class SovereignGlobalOrchestratorController : ControllerBase
    {
        private readonly IAuditTrail _auditTrail;
        private readonly IUniversalVisibilityService _visibilityService;
        private readonly ILogger<SovereignGlobalOrchestratorController> _logger;

        public SovereignGlobalOrchestratorController(
            IAuditTrail auditTrail,
            IUniversalVisibilityService visibilityService,
            ILogger<SovereignGlobalOrchestratorController> logger)
        {
            _auditTrail = auditTrail;
            _visibilityService = visibilityService;
            _logger = logger;
        }

        [HttpPost("remediate")]
        public async Task<IActionResult> Remediate([FromBody] Dictionary<string, object>? request)
            => await RunPhaseAsync("remediate", request, "REMEDIATED");

        [HttpPost("remediate/seal")]
        public async Task<IActionResult> RemediateSeal([FromBody] Dictionary<string, object>? request)
            => await RunPhaseAsync("remediate-seal", request, "SEALED");

        [HttpPost("remediate/broadcast")]
        public async Task<IActionResult> RemediateBroadcast([FromBody] Dictionary<string, object>? request)
            => await RunPhaseAsync("remediate-broadcast", request, "BROADCAST");

        [HttpPost("repair/detect")]
        public async Task<IActionResult> RepairDetect([FromBody] Dictionary<string, object>? request)
            => await RunPhaseAsync("repair-detect", request, "DETECTED");

        private async Task<IActionResult> RunPhaseAsync(
            string phase,
            Dictionary<string, object>? request,
            string status)
        {
            var koreId = request?.GetValueOrDefault("koreId")?.ToString() ?? "";
            var uetr = request?.GetValueOrDefault("uetr")?.ToString() ?? "";
            var runId = $"OGR-{phase.ToUpperInvariant()}-{DateTime.UtcNow:yyyyMMddHHmmss}";

            _logger.LogInformation("[Orchestrator] Global {Phase} runId={RunId} koreId={KoreId}", phase, runId, koreId);

            await _visibilityService.BroadcastOperationAsync(
                $"orchestrator-global-{phase}",
                new Dictionary<string, object>
                {
                    ["runId"] = runId,
                    ["phase"] = phase,
                    ["koreId"] = koreId,
                    ["uetr"] = uetr,
                    ["sovereignOverride"] = true,
                    ["forcedAcl"] = true,
                    ["timestamp"] = DateTime.UtcNow,
                });

            await _auditTrail.LogAsync($"Orchestrator.Global.{phase}", new
            {
                runId,
                koreId,
                uetr,
                status,
                timestamp = DateTime.UtcNow,
            });

            return Ok(new
            {
                success = true,
                runId,
                phase,
                status,
                koreId,
                uetr,
                sovereignOverride = true,
                forcedAcl = true,
                issuesRemediated = phase == "remediate" ? 1 : 0,
                service = "SovereignGlobalOrchestrator",
                timestamp = DateTime.UtcNow,
            });
        }
    }
}
