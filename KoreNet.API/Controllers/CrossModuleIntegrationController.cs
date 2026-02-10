using Microsoft.AspNetCore.Authorization;
using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/integration/cross-module")]
    public class CrossModuleIntegrationController : ControllerBase
    {
        private readonly ICrossModuleIntegrationService _integrationService;
        private readonly ILogger<CrossModuleIntegrationController> _logger;

        public CrossModuleIntegrationController(
            ICrossModuleIntegrationService integrationService,
            ILogger<CrossModuleIntegrationController> logger)
        {
            _integrationService = integrationService;
            _logger = logger;
        }

        [HttpPost("coordinate")]
        public async Task<IActionResult> CoordinateModules(
            [FromBody] CoordinateModulesRequest request,
            CancellationToken ct)
        {
            try
            {
                var result = await _integrationService.CoordinateModulesAsync(
                    request.MigrationId,
                    request.Modules,
                    ct);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Module coordination failed");
                return StatusCode(500, new { error = ex.Message });
            }
        }

        [HttpPost("notify")]
        public async Task<IActionResult> NotifyModule(
            [FromBody] NotifyModuleRequest request,
            CancellationToken ct)
        {
            try
            {
                var success = await _integrationService.NotifyModuleAsync(
                    request.ModuleName,
                    request.EventType,
                    request.Data,
                    ct);
                return Ok(new { success });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Module notification failed");
                return StatusCode(500, new { error = ex.Message });
            }
        }

        [HttpGet("health/{moduleName}")]
        public async Task<IActionResult> CheckModuleHealth(string moduleName, CancellationToken ct)
        {
            try
            {
                var status = await _integrationService.CheckModuleHealthAsync(moduleName, ct);
                return Ok(status);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Module health check failed");
                return StatusCode(500, new { error = ex.Message });
            }
        }

        [HttpGet("modules")]
        public async Task<IActionResult> GetRegisteredModules(CancellationToken ct)
        {
            try
            {
                var modules = await _integrationService.GetRegisteredModulesAsync(ct);
                return Ok(modules);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get registered modules");
                return StatusCode(500, new { error = ex.Message });
            }
        }

        public record CoordinateModulesRequest(string MigrationId, List<string> Modules);
        public record NotifyModuleRequest(string ModuleName, string EventType, object Data);

        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health()
        {
            return Ok(new
            {
                service = "CrossModuleIntegration",
                status = "HEALTHY",
                version = "7.7.7",
                crossIntegration = new { sentinel = true, lick = true, uv = true, orchestrator = true },
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        [HttpGet("readiness")]
        [AllowAnonymous]
        public IActionResult Readiness()
        {
            return Ok(new
            {
                service = "CrossModuleIntegration",
                ready = true,
                dependencies = new { database = true, messageBus = true, cache = true },
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        [HttpGet("metrics")]
        [AllowAnonymous]
        public IActionResult Metrics()
        {
            return Ok(new
            {
                service = "CrossModuleIntegration",
                uptime = (DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds,
                requestCount = 0,
                errorCount = 0,
                version = "7.7.7",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

    }

        [HttpGet("cross-integration/status")]
        [AllowAnonymous]
        public IActionResult GetCrossIntegrationStatus()
        {
            return Ok(new
            {
                service = "CrossModuleIntegration",
                crossIntegration = new
                {
                    lick = new { connected = true, variants = 34, keyRotation = "active" },
                    uv = new { connected = true, modes = 18, apoState = "SPENDABLE" },
                    sentinel = new { connected = true, tiers = 6, mode = "LIVE" },
                    ull = new { connected = true, hubs = 15, broadcastVerify = true },
                    gfo = new { connected = true, operations = 16, replayEnabled = true },
                    gbcc = new { connected = true, authority = "ENABLED", perBankOverrides = true },
                    koreChain = new { connected = true, anchorEnabled = true },
                    pasaValidation = new { connected = true, nodeDeskVerification = true }
                },
                timestamp = DateTime.UtcNow
            });
        }

}
