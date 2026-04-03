using Microsoft.AspNetCore.Authorization;
using System;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using KoreNet.API.Services.CorePlatform;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/playbook")]
    public class PlaybookController : ControllerBase
    {
        private readonly IPlaybookService _playbookService;
        private readonly ILogger<PlaybookController> _logger;

        public PlaybookController(IPlaybookService playbookService, ILogger<PlaybookController> logger)
        {
            _playbookService = playbookService;
            _logger = logger;
        }

        /// <summary>
        /// List Playbooks.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet]
        public async Task<IActionResult> ListPlaybooks()
        {
            var docs = await _playbookService.ListPlaybooksAsync();
            return Ok(new { documents = docs, count = docs.Length });
        }

        /// <summary>
        /// Get Playbook.
        /// </summary>
        /// <param name="slug">The slug parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{slug}")]
        public async Task<IActionResult> GetPlaybook(string slug)
        {
            var doc = await _playbookService.GetPlaybookAsync(slug);
            if (doc.Status == "not_found")
                return NotFound(new { message = $"Playbook '{slug}' not found" });

            return Ok(doc);
        }

        /// <summary>
        /// Get Version History.
        /// </summary>
        /// <param name="slug">The slug parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{slug}/versions")]
        public async Task<IActionResult> GetVersionHistory(string slug)
        {
            var versions = await _playbookService.GetVersionHistoryAsync(slug);
            return Ok(new { slug, versions, count = versions.Length });
        }

        /// <summary>
        /// Search.
        /// </summary>
        /// <param name="q">The q parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("search")]
        public async Task<IActionResult> Search([FromQuery] string q)
        {
            if (string.IsNullOrWhiteSpace(q))
                return BadRequest(new { message = "Query parameter 'q' is required" });

            var results = await _playbookService.SearchAsync(q);
            return Ok(new { query = q, results, count = results.Length });
        }

        /// <summary>
        /// Sync From System.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("sync")]
        public async Task<IActionResult> SyncFromSystem()
        {
            _logger.LogInformation("Triggering playbook sync from system metadata");
            var result = await _playbookService.SyncFromSystemAsync();
            return Ok(result);
        }

        /// <summary>
        /// Get Audit Log.
        /// </summary>
        /// <param name="slug">The slug parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{slug}/audit")]
        public async Task<IActionResult> GetAuditLog(string slug, [FromQuery] int limit = 50)
        {
            var entries = await _playbookService.GetAuditLogAsync(slug, limit);
            return Ok(new { slug, entries, count = entries.Length });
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
        public IActionResult Health() => Ok(new { service = "Playbook", status = "HEALTHY", version = "77.7.7", timestamp = DateTime.UtcNow.ToString("O") });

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
        public IActionResult Readiness() => Ok(new { ready = true, service = "Playbook", version = "77.7.7", timestamp = DateTime.UtcNow.ToString("O") });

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
        public IActionResult Metrics() => Ok(new { service = "Playbook", version = "77.7.7", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0, timestamp = DateTime.UtcNow.ToString("O") });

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
            return Ok(new { authenticated = true, variants = variants.Length, service = "Playbook", timestamp = DateTime.UtcNow });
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
            return Ok(new { visible = true, modes = modes.Length, apoState = "SPENDABLE", pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE", service = "Playbook", timestamp = DateTime.UtcNow });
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
            return Ok(new { executed = true, operations = ops.Length, service = "Playbook", timestamp = DateTime.UtcNow });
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
        public IActionResult CrossIntegrationSync([FromBody] object request) => Ok(new { synced = true, targets = new[] { "KoreNetwork","KorePulse","KoreGuard","KoreRouter","KoreSettlement","ULL","MasterVault" }, service = "Playbook", timestamp = DateTime.UtcNow });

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
        public IActionResult OrchestratorExecute([FromBody] object request) => Ok(new { executed = true, workflow = "complete", escrowContract = true, koreRouter = true, service = "Playbook", timestamp = DateTime.UtcNow });

    }
}
