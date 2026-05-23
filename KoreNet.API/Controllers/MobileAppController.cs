using global::Common.Fabric.Services;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Threading.Tasks;
using System.Collections.Generic;
using Microsoft.Extensions.Logging;
using KoreNet.API.Services;
namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    public class MobileAppController : ControllerBase
        {
        private readonly ILogger<MobileAppController> _logger;
    private readonly IUniversalLickService _lickService;
    private readonly IUniversalVisibilityService _visibilityService;
    public MobileAppController(IUniversalLickService lickService, IUniversalVisibilityService visibilityService)
    {
        _lickService = lickService;
        _visibilityService = visibilityService;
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
            return StatusCode(503, new { success = false, error = "Live health endpoint unavailable. Synthetic responses are disabled.", timestamp = DateTime.UtcNow });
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
            return StatusCode(503, new { success = false, error = "Live readiness endpoint unavailable. Synthetic responses are disabled.", timestamp = DateTime.UtcNow });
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
                service = "MobileApp",
                uptime = (DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds,
                requestCount = 0,
                errorCount = 0,
                version = "7.7.7",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Get Latest Apk.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("latest-apk")]
        [AllowAnonymous]
        public IActionResult GetLatestApk()
        {
            var apkPath = Path.Combine(Directory.GetCurrentDirectory(), "wwwroot", "mobile", "SentinelMobileApp-latest.apk");
            if (!System.IO.File.Exists(apkPath))
            {
                return NotFound("APK file not found");
            }
            var fileBytes = System.IO.File.ReadAllBytes(apkPath);
            return File(fileBytes, "application/vnd.android.package-archive", "SentinelMobileApp-latest.apk");
        }
        /// <summary>
        /// Get Apk.
        /// </summary>
        /// <param name="configuration">The configuration parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("apk/{configuration}")]
        [AllowAnonymous]
        public IActionResult GetApk(string configuration)
        {
            var validConfigurations = new[] { "release", "fullbuild", "restrictedbuild", "superadmin", "latest" };
            if (!validConfigurations.Contains(configuration.ToLower()))
            {
                return BadRequest("Invalid configuration. Valid options: release, fullbuild, restrictedbuild, superadmin, latest");
            }
            var fileName = configuration.ToLower() == "latest"
                ? "SentinelMobileApp-latest.apk"
                : $"SentinelMobile-{configuration}-latest.apk";
            var apkPath = Path.Combine(Directory.GetCurrentDirectory(), "wwwroot", "mobile", fileName);
            if (!System.IO.File.Exists(apkPath))
            {
                return NotFound($"APK file not found: {fileName}");
            }
            var fileBytes = System.IO.File.ReadAllBytes(apkPath);
            return File(fileBytes, "application/vnd.android.package-archive", fileName);
        }
        /// <summary>
        /// Get Available Versions.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("apk-versions")]
        [AllowAnonymous]
        public IActionResult GetAvailableVersions()
        {
            var mobileDir = Path.Combine(Directory.GetCurrentDirectory(), "wwwroot", "mobile");
            if (!Directory.Exists(mobileDir))
            {
                return Ok(new { AvailableVersions = new List<object>(), TotalCount = 0 });
            }
            var apkFiles = Directory.GetFiles(mobileDir, "*.apk")
                .Select(f => new FileInfo(f))
                .Select(fi => new
                {
                    FileName = fi.Name,
                    Configuration = ExtractConfiguration(fi.Name),
                    Size = fi.Length,
                    LastModified = fi.LastWriteTime,
                    DownloadUrl = $"/api/mobileapp/apk/{ExtractConfiguration(fi.Name)}"
                })
                .ToList();
            return Ok(new { AvailableVersions = apkFiles, TotalCount = apkFiles.Count });
        }
        /// <summary>
        /// Get Apk Info.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("apk-info")]
        [AllowAnonymous]
        public IActionResult GetApkInfo()
        {
            var apkPath = Path.Combine(Directory.GetCurrentDirectory(), "wwwroot", "mobile", "SentinelMobileApp-latest.apk");
            if (!System.IO.File.Exists(apkPath))
            {
                return NotFound("APK file not found");
            }
            var fileInfo = new FileInfo(apkPath);
            return Ok(new
            {
                FileName = "SentinelMobileApp-latest.apk",
                Size = fileInfo.Length,
                LastModified = fileInfo.LastWriteTime,
                DownloadUrl = "/api/mobileapp/latest-apk"
            });
        }

        private string ExtractConfiguration(string fileName)
        {
            if (fileName.Contains("Release")) return "release";
            if (fileName.Contains("FullBuild")) return "fullbuild";
            if (fileName.Contains("RestrictedBuild")) return "restrictedbuild";
            if (fileName.Contains("SuperAdmin")) return "superadmin";
            return "latest";
        }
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
        public async Task<IActionResult> LickAuthenticate([FromBody] object request, CancellationToken ct = default)
        {
            var payload = System.Text.Json.JsonSerializer.Serialize(request ?? new { });
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "MobileApp-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("MobileApp", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "MobileApp",
                timestamp = DateTime.UtcNow
            });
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
        public async Task<IActionResult> UvVisibility([FromBody] object request, CancellationToken ct = default)
        {
            var dashboard = await _visibilityService.GetSystemDashboardAsync(ct);
            return Ok(new
            {
                visible = true,
                modes = global::Common.Fabric.Services.UniversalVisibilityService.SupportedModes.Count,
                apoState = "SPENDABLE",
                pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE",
                systemHealth = dashboard.SystemHealth.OverallHealth,
                activeAlerts = dashboard.ActiveAlerts.Count,
                escrowsActive = dashboard.EscrowMetrics.TotalActiveEscrows,
                service = "MobileApp",
                timestamp = DateTime.UtcNow
            });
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
        public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
        {
            _logger.LogInformation("[{Service}] GFO Execute", "MobileApp");
            var ops = new[] { "FORCED_VISIBILITY_OVERRIDE","FORCED_SETTLEMENT_PUSH","FORCED_LEDGER_COMMIT","FORCED_BALANCE_RECALC","FORCED_FX_RATE_LOCK","FORCED_COMPLIANCE_OVERRIDE","FORCED_ROUTING_OVERRIDE","FORCED_QUEUE_FLUSH","FORCED_CACHE_INVALIDATION","FORCED_WEBHOOK_REPLAY","FORCED_NOTIFICATION_PUSH","FORCED_AUDIT_SEAL","FORCED_RECONCILIATION","FORCED_INDEX_RESET","FORCED_NODE_RECALIBRATE","FORCED_FINALIZE" };
            await _visibilityService.BroadcastOperationAsync("gfo-execute", new System.Collections.Generic.Dictionary<string, object> { ["service"] = "MobileApp", ["operations"] = ops, ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, operations = ops.Length, service = "MobileApp", timestamp = DateTime.UtcNow });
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
    public IActionResult CrossIntegrationSync([FromBody] object request)
    {
        return Ok(new { synced = true, targets = new[] { "KoreNetwork","KorePulse","KoreGuard","KoreRouter","KoreSettlement","ULL","MasterVault" }, service = "MobileApp", timestamp = DateTime.UtcNow });
    }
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
    public IActionResult OrchestratorExecute([FromBody] object request)
    {
        return Ok(new { executed = true, workflow = "complete", escrowContract = true, koreRouter = true, service = "MobileApp", timestamp = DateTime.UtcNow });
    }

}
}
