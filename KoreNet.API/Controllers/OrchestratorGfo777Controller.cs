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
    [ApiController]
    [Route("api/v1/orchestrator/gfo777")]
    [Authorize(Policy = "MachineOrUser")]
    public class OrchestratorGfo777Controller : ControllerBase
    {
        private readonly IAuditTrail _auditTrail;
        private readonly IUniversalVisibilityService _visibilityService;
        private readonly ILogger<OrchestratorGfo777Controller> _logger;

        public OrchestratorGfo777Controller(
            IAuditTrail auditTrail,
            IUniversalVisibilityService visibilityService,
            ILogger<OrchestratorGfo777Controller> logger)
        {
            _auditTrail = auditTrail;
            _visibilityService = visibilityService;
            _logger = logger;
        }

        [HttpPost("force")]
        public async Task<IActionResult> ForceOperation([FromBody] Dictionary<string, object>? request)
        {
            var operation = request?.GetValueOrDefault("operation")?.ToString() ?? "UNKNOWN";
            var koreId = request?.GetValueOrDefault("koreId")?.ToString() ?? "";
            var uetr = global::Common.Fabric.Validation.UetrContract.RequireCanonical(
                request?.GetValueOrDefault("uetr")?.ToString());
            var runId = $"GFO777-{operation}-{DateTime.UtcNow:yyyyMMddHHmmss}";

            _logger.LogInformation(
                "[GFO777] Force operation {Operation} runId={RunId} koreId={KoreId}",
                operation,
                runId,
                koreId);

            await _visibilityService.BroadcastOperationAsync(
                $"gfo777-{operation.ToLowerInvariant()}",
                new Dictionary<string, object>
                {
                    ["runId"] = runId,
                    ["operation"] = operation,
                    ["koreId"] = koreId,
                    ["uetr"] = uetr,
                    ["gfoCode"] = request?.GetValueOrDefault("gfoCode")?.ToString() ?? "777",
                    ["timestamp"] = DateTime.UtcNow,
                });

            await _auditTrail.LogAsync($"Orchestrator.Gfo777.{operation}", new
            {
                runId,
                operation,
                koreId,
                uetr,
                status = "SUBMITTED",
                timestamp = DateTime.UtcNow,
            });

            return Ok(new
            {
                success = true,
                runId,
                operation,
                gfoCode = request?.GetValueOrDefault("gfoCode")?.ToString() ?? "777",
                status = "SUBMITTED",
                koreId,
                uetr,
                timestamp = DateTime.UtcNow,
            });
        }
    }
}
