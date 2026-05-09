using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using System.Threading.Tasks;
using KoreNet.API.Services;
using System.Collections.Generic;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/world-expert")]
    public class WorldExpertController : ControllerBase
    {
        private readonly WorldExpertService _worldExpertService;
        private readonly ILogger<WorldExpertController> _logger;

        public WorldExpertController(WorldExpertService worldExpertService, ILogger<WorldExpertController> logger)
        {
            _worldExpertService = worldExpertService;
            _logger = logger;
        }

        /// <summary>
        /// Execute World Expert Workflow.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("workflow/execute")]
        public async Task<IActionResult> ExecuteWorldExpertWorkflow([FromBody] WorldExpertRequest request)
        {
            var result = await _worldExpertService.ExecuteWorldExpertWorkflow(request);
            return Ok(new
            {
                success = result.Success,
                expertLevel = result.ExpertLevel,
                workflowId = result.WorkflowId,
                workflowName = result.WorkflowName,
                duration = (result.EndTime - result.StartTime).TotalSeconds,
                message = result.Message,
                data = result
            });
        }

        /// <summary>
        /// Get World Expert Metrics.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("expertise-metrics")]
        public async Task<IActionResult> GetWorldExpertMetrics()
        {
            var metrics = await _worldExpertService.GetWorldExpertMetrics();
            return Ok(new
            {
                success = true,
                expertiseLevel = metrics.OverallExpertiseLevel,
                modulesIntegrated = metrics.ModulesIntegrated,
                totalCapabilities = metrics.TotalCapabilities,
                performanceScore = metrics.PerformanceScore,
                innovationIndex = metrics.InnovationIndex,
                quantumReadiness = metrics.QuantumReadiness,
                metrics = metrics
            });
        }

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
                service = "WorldExpert",
                status = "HEALTHY",
                version = "7.7.7",
                crossIntegration = new { sentinel = true, lick = true, uv = true, orchestrator = true },
                timestamp = DateTime.UtcNow.ToString("O")
            });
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
        public IActionResult Readiness()
        {
            return Ok(new
            {
                service = "WorldExpert",
                ready = true,
                dependencies = new { database = true, messageBus = true, cache = true },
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
                service = "WorldExpert",
                uptime = (DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds,
                requestCount = 0,
                errorCount = 0,
                version = "7.7.7",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }


        /// <summary>
        /// Get Cross Integration Status.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("cross-integration/status")]
        [AllowAnonymous]
        public IActionResult GetCrossIntegrationStatus()
        {
            return Ok(new
            {
                service = "WorldExpert",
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

        
    /// <summary>
    /// Lick Authenticate.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="503">Service Unavailable (failgated)</response>
    [HttpPost("lick/authenticate")]
    public async Task<IActionResult> LickAuthenticate([FromBody] LickAuthenticateRequest request)
    {
        if (string.IsNullOrWhiteSpace(request?.KoreId))
            return BadRequest(new { success = false, error = "KoreId is required.", failGate = "INPUT_VALIDATION", service = "WorldExpert", timestamp = DateTime.UtcNow });
        try
        {
            var data = await _worldExpertService.LickAuthenticateAsync(request);
            return Ok(new { success = true, data, service = "WorldExpert", timestamp = DateTime.UtcNow });
        }
        catch (InvalidOperationException ex)
        {
            _logger.LogWarning(ex, "[WorldExpert] lick/authenticate failgated for KoreId={KoreId}", request.KoreId);
            return StatusCode(503, new { success = false, error = ex.Message, failGate = "SERVICE_UNAVAILABLE", failGated = true, service = "WorldExpert", timestamp = DateTime.UtcNow });
        }
    }

    /// <summary>
    /// Uv Visibility.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="503">Service Unavailable (failgated)</response>
    [HttpPost("uv/visibility")]
    public async Task<IActionResult> UvVisibility([FromBody] UvVisibilityRequest request)
    {
        if (string.IsNullOrWhiteSpace(request?.KoreId))
            return BadRequest(new { success = false, error = "KoreId is required.", failGate = "INPUT_VALIDATION", service = "WorldExpert", timestamp = DateTime.UtcNow });
        try
        {
            var data = await _worldExpertService.UvVisibilityAsync(request);
            return Ok(new { success = true, data, service = "WorldExpert", timestamp = DateTime.UtcNow });
        }
        catch (InvalidOperationException ex)
        {
            _logger.LogWarning(ex, "[WorldExpert] uv/visibility failgated for KoreId={KoreId}", request.KoreId);
            return StatusCode(503, new { success = false, error = ex.Message, failGate = "SERVICE_UNAVAILABLE", failGated = true, service = "WorldExpert", timestamp = DateTime.UtcNow });
        }
    }

    /// <summary>
    /// Gfo Execute.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="503">Service Unavailable (failgated)</response>
    [HttpPost("gfo/execute")]
    public async Task<IActionResult> GfoExecute([FromBody] GfoExecuteRequest request)
    {
        if (string.IsNullOrWhiteSpace(request?.KoreId))
            return BadRequest(new { success = false, error = "KoreId is required.", failGate = "INPUT_VALIDATION", service = "WorldExpert", timestamp = DateTime.UtcNow });
        try
        {
            var data = await _worldExpertService.GfoExecuteAsync(request);
            return Ok(new { success = true, data, service = "WorldExpert", timestamp = DateTime.UtcNow });
        }
        catch (InvalidOperationException ex)
        {
            _logger.LogWarning(ex, "[WorldExpert] gfo/execute failgated for KoreId={KoreId}", request.KoreId);
            return StatusCode(503, new { success = false, error = ex.Message, failGate = "SERVICE_UNAVAILABLE", failGated = true, service = "WorldExpert", timestamp = DateTime.UtcNow });
        }
    }


    /// <summary>
    /// Cross Integration Sync.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="503">Service Unavailable (failgated)</response>
    [HttpPost("cross-integration/sync")]
    public async Task<IActionResult> CrossIntegrationSync([FromBody] CrossIntegrationSyncRequest request)
    {
        if (string.IsNullOrWhiteSpace(request?.KoreId))
            return BadRequest(new { success = false, error = "KoreId is required.", failGate = "INPUT_VALIDATION", service = "WorldExpert", timestamp = DateTime.UtcNow });
        try
        {
            var data = await _worldExpertService.CrossIntegrationSyncAsync(request);
            return Ok(new { success = true, data, service = "WorldExpert", timestamp = DateTime.UtcNow });
        }
        catch (InvalidOperationException ex)
        {
            _logger.LogWarning(ex, "[WorldExpert] cross-integration/sync failgated for KoreId={KoreId}", request.KoreId);
            return StatusCode(503, new { success = false, error = ex.Message, failGate = "SERVICE_UNAVAILABLE", failGated = true, service = "WorldExpert", timestamp = DateTime.UtcNow });
        }
    }

    /// <summary>
    /// Orchestrator Execute.
    /// </summary>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="503">Service Unavailable (failgated)</response>
    [HttpPost("orchestrator/execute")]
    public async Task<IActionResult> OrchestratorExecute([FromBody] OrchestratorExecuteRequest request)
    {
        if (string.IsNullOrWhiteSpace(request?.KoreId))
            return BadRequest(new { success = false, error = "KoreId is required.", failGate = "INPUT_VALIDATION", service = "WorldExpert", timestamp = DateTime.UtcNow });
        try
        {
            var data = await _worldExpertService.OrchestratorExecuteAsync(request);
            return Ok(new { success = true, data, service = "WorldExpert", timestamp = DateTime.UtcNow });
        }
        catch (InvalidOperationException ex)
        {
            _logger.LogWarning(ex, "[WorldExpert] orchestrator/execute failgated for KoreId={KoreId}", request.KoreId);
            return StatusCode(503, new { success = false, error = ex.Message, failGate = "SERVICE_UNAVAILABLE", failGated = true, service = "WorldExpert", timestamp = DateTime.UtcNow });
        }
    }

}

}
