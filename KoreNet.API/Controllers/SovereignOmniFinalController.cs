using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using global::Common.Fabric.Audit;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// OmniFinal-MX and sovereign workflow route aliases expected by GFO-36 execution scripts.
    /// </summary>
    [ApiController]
    [AllowAnonymous]
    public class SovereignOmniFinalController : ControllerBase
    {
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<SovereignOmniFinalController> _logger;

        public SovereignOmniFinalController(
            IAuditTrail auditTrail,
            ILogger<SovereignOmniFinalController> logger)
        {
            _auditTrail = auditTrail;
            _logger = logger;
        }
        [HttpPost("/api/v1/sovereign/finalize")]
        public Task<IActionResult> SovereignFinalize([FromBody] Dictionary<string, object>? request)
            => CompleteAsync("sovereign_finalize", request);
        [HttpPost("/api/transfer/nostro-reconcile")]
        public Task<IActionResult> NostroReconcile([FromBody] Dictionary<string, object>? request)
            => CompleteAsync("nostro_reconcile", request);

        private async Task<IActionResult> CompleteAsync(string step, Dictionary<string, object>? request)
        {
            var koreId = request?.GetValueOrDefault("koreId")?.ToString() ?? "";
            var uetr = global::Common.Fabric.Validation.UetrContract.RequireCanonical(
                request?.GetValueOrDefault("uetr")?.ToString());

            _logger.LogInformation("[OmniFinal] {Step} koreId={KoreId} uetr={Uetr}", step, koreId, uetr);

            await _auditTrail.LogAsync($"OmniFinal.{step}", new
            {
                step,
                koreId,
                uetr,
                request,
                status = "COMPLETED",
                timestamp = DateTime.UtcNow,
            });

            return Ok(new
            {
                success = true,
                step,
                status = "COMPLETED",
                koreId,
                uetr,
                apoState = "UNVERIFIED",
                sovereignMode = true,
                timestamp = DateTime.UtcNow,
            });
        }
    }
}
