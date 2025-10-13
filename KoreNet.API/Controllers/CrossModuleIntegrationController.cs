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
    }
}
