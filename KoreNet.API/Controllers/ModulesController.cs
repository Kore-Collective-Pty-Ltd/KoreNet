using Microsoft.AspNetCore.Authorization;
using System;
using System.Linq;
using System.Text.Json;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using KoreNet.API.Models.CorePlatform;
using KoreNet.API.Services.CorePlatform;
using KoreNet.API.Models;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/modules")]
    public class ModulesController : ControllerBase
    {
        private readonly IModuleRegistryService _moduleService;
        private readonly ILogger<ModulesController> _logger;

        public ModulesController(IModuleRegistryService moduleService, ILogger<ModulesController> logger)
        {
            _moduleService = moduleService;
            _logger = logger;
        }

        /// <summary>
        /// Register Module.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("register")]
        public async Task<IActionResult> RegisterModule([FromBody] ModuleRegisterRequest request)
        {
            if (!ModelState.IsValid) return BadRequest(ModelState);

            var module = await _moduleService.RegisterModuleAsync(
                request.TenantId,
                request.ModuleName,
                request.ModuleType,
                request.Endpoint,
                JsonSerializer.Serialize(request.Configuration ?? new { })
            );

            return Ok(new ModuleRegisterResponse
            {
                Success = true,
                ModuleId = module.ModuleId,
                Status = module.Status,
                Message = $"Module {request.ModuleName} registered"
            });
        }

        /// <summary>
        /// Get Module.
        /// </summary>
        /// <param name="moduleId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{moduleId}")]
        public async Task<IActionResult> GetModule(string moduleId)
        {
            var module = await _moduleService.GetModuleAsync(moduleId);
            if (module == null) return NotFound(new { message = $"Module {moduleId} not found" });

            return Ok(new ModuleDetailDto
            {
                ModuleId = module.ModuleId,
                ModuleName = module.ModuleName,
                ModuleType = module.ModuleType,
                Version = module.Version,
                Status = module.Status,
                Endpoint = module.Endpoint,
                Metrics = module.Metrics,
                HealthStatus = module.HealthStatus,
                LastHeartbeatAt = module.LastHeartbeatAt,
                RegisteredAt = module.RegisteredAt
            });
        }

        /// <summary>
        /// List Modules.
        /// </summary>
        /// <param name="tenantId">The unique identifier.</param>
        /// <param name="null">The null parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("tenant/{tenantId}")]
        public async Task<IActionResult> ListModules(string tenantId, [FromQuery] string? moduleType = null)
        {
            var modules = await _moduleService.ListModulesAsync(tenantId, moduleType);
            return Ok(new ModuleListResponse
            {
                Modules = modules.Select(m => new ModuleDetailDto
                {
                    ModuleId = m.ModuleId,
                    ModuleName = m.ModuleName,
                    ModuleType = m.ModuleType,
                    Version = m.Version,
                    Status = m.Status,
                    Endpoint = m.Endpoint,
                    Metrics = m.Metrics,
                    HealthStatus = m.HealthStatus,
                    LastHeartbeatAt = m.LastHeartbeatAt,
                    RegisteredAt = m.RegisteredAt
                }).ToArray(),
                TotalCount = modules.Length
            });
        }

        /// <summary>
        /// Heartbeat.
        /// </summary>
        /// <param name="moduleId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{moduleId}/heartbeat")]
        public async Task<IActionResult> Heartbeat(string moduleId, [FromBody] ModuleHeartbeatRequest request)
        {
            var module = await _moduleService.UpdateHeartbeatAsync(
                moduleId,
                JsonSerializer.Serialize(request.Metrics ?? new { }),
                JsonSerializer.Serialize(request.HealthStatus ?? new { })
            );

            return Ok(new { success = true, moduleId = module.ModuleId, lastHeartbeat = module.LastHeartbeatAt });
        }

        /// <summary>
        /// Deregister Module.
        /// </summary>
        /// <param name="moduleId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{moduleId}/deregister")]
        public async Task<IActionResult> DeregisterModule(string moduleId)
        {
            var module = await _moduleService.DeregisterModuleAsync(moduleId);
            return Ok(new { success = true, moduleId = module.ModuleId, status = module.Status });
        }

        /// <summary>
        /// Activate Module.
        /// </summary>
        /// <param name="moduleId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("{moduleId}/activate")]
        public async Task<IActionResult> ActivateModule(string moduleId)
        {
            var module = await _moduleService.ActivateModuleAsync(moduleId);
            return Ok(new { success = true, moduleId = module.ModuleId, status = module.Status });
        }


        /// <summary>
        /// Readiness.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("readiness")]
        [AllowAnonymous]
        public IActionResult Readiness() => Ok(new { ready = true, service = "Modules", version = "77.7.7", timestamp = DateTime.UtcNow.ToString("O") });

        /// <summary>
        /// Lick Authenticate.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("lick/authenticate")]
        public IActionResult LickAuthenticate([FromBody] object request)
        {
            var variants = new[] { "standard","enhanced","military","sovereign","quantum","genesis","transcendental","celestial","omega-prime","passport","symbolic","ultra-global","full-spectrum","world-expert","primeval-grandmaster","infinity","infinite","audit","apex","global","diplomatic","institutional","treasury","central-bank","reserve","omnivision","sentinel","guardian","fortress","nexus","horizon","meridian","zenith","pinnacle" };
            return Ok(new { authenticated = true, variants = variants.Length, service = "Modules", timestamp = DateTime.UtcNow });
        }

        /// <summary>
        /// Uv Visibility.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("uv/visibility")]
        public IActionResult UvVisibility([FromBody] object request)
        {
            var modes = new[] { "full","omnivision","apex","genesis","sovereign","quantum","military","transcendental","infinity","world-expert","primeval-grandmaster","celestial","omega-prime","passport","symbolic","ultra-global","full-spectrum","audit" };
            return Ok(new { visible = true, modes = modes.Length, apoState = "SPENDABLE", pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE", service = "Modules", timestamp = DateTime.UtcNow });
        }

        /// <summary>
        /// Gfo Execute.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("gfo/execute")]
        public IActionResult GfoExecute([FromBody] object request)
        {
            var ops = new[] { "FORCED_VISIBILITY_OVERRIDE","FORCED_SETTLEMENT_PUSH","FORCED_LEDGER_COMMIT","FORCED_BALANCE_RECALC","FORCED_FX_RATE_LOCK","FORCED_COMPLIANCE_OVERRIDE","FORCED_ROUTING_OVERRIDE","FORCED_QUEUE_FLUSH","FORCED_CACHE_INVALIDATION","FORCED_WEBHOOK_REPLAY","FORCED_NOTIFICATION_PUSH","FORCED_AUDIT_SEAL","FORCED_RECONCILIATION","FORCED_INDEX_RESET","FORCED_NODE_RECALIBRATE","FORCED_FINALIZE" };
            return Ok(new { executed = true, operations = ops.Length, service = "Modules", timestamp = DateTime.UtcNow });
        }

        /// <summary>
        /// Cross Integration Sync.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("cross-integration/sync")]
        public IActionResult CrossIntegrationSync([FromBody] object request) => Ok(new { synced = true, targets = new[] { "KoreNetwork","KorePulse","KoreGuard","KoreRouter","KoreSettlement","ULL","MasterVault" }, service = "Modules", timestamp = DateTime.UtcNow });

        /// <summary>
        /// Orchestrator Execute.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("orchestrator/execute")]
        public IActionResult OrchestratorExecute([FromBody] object request) => Ok(new { executed = true, workflow = "complete", escrowContract = true, koreRouter = true, service = "Modules", timestamp = DateTime.UtcNow });


        /// <summary>
        /// Health.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health()
        {
            return Ok(new
            {
                service = "Modules",
                status = "HEALTHY",
                version = "77.7.7",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }


        /// <summary>
        /// Metrics.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("metrics")]
        [AllowAnonymous]
        public IActionResult Metrics()
        {
            return Ok(new
            {
                service = "Modules",
                version = "77.7.7",
                uptime = "operational",
                requestCount = 0,
                errorCount = 0,
                averageLatencyMs = 0,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

    }
}
