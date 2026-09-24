using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using global::Common.Fabric.Audit;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/fleet/corridors")]
    [AllowAnonymous]
    public class FleetCorridorController : ControllerBase
    {
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<FleetCorridorController> _logger;

        public FleetCorridorController(
            IAuditTrail auditTrail,
            ILogger<FleetCorridorController> logger)
        {
            _auditTrail = auditTrail;
            _logger = logger;
        }

        [HttpPost("metrobank/handoff")]
        public async Task<IActionResult> MetrobankHandoff([FromBody] Dictionary<string, object>? request)
        {
            var edgeNodeId = request?.GetValueOrDefault("edgeNodeId")?.ToString()
                ?? "edge-metrobank-southeastasia";
            var koreId = request?.GetValueOrDefault("koreId")?.ToString() ?? "";
            var transactionId = request?.GetValueOrDefault("transactionId")?.ToString() ?? "";
            var handoffId = $"HANDOFF-MBTC-{DateTime.UtcNow:yyyyMMddHHmmss}";

            _logger.LogInformation(
                "[FleetCorridor] Metrobank APAC handoff edge={Edge} koreId={KoreId}",
                edgeNodeId,
                koreId);

            await _auditTrail.LogAsync("Fleet.Corridor.Metrobank.Handoff", new
            {
                handoffId,
                edgeNodeId,
                bankKey = request?.GetValueOrDefault("bankKey")?.ToString() ?? "METROBANK",
                currency = request?.GetValueOrDefault("currency")?.ToString(),
                transactionId,
                koreId,
                status = "HANDOFF_ACK",
                timestamp = DateTime.UtcNow,
            });

            return Ok(new
            {
                success = true,
                handoffId,
                edgeNodeId,
                bankKey = request?.GetValueOrDefault("bankKey")?.ToString() ?? "METROBANK",
                currency = request?.GetValueOrDefault("currency")?.ToString(),
                corridorVaultConfig = request?.GetValueOrDefault("corridorVaultConfig")?.ToString()
                    ?? "config/vaults/metrobank-multi-currency-corridors.yaml",
                transactionId,
                koreId,
                region = "apac",
                bic = "MBTCPHMM",
                status = "HANDOFF_ACK",
                timestamp = DateTime.UtcNow,
            });
        }
    }
}
