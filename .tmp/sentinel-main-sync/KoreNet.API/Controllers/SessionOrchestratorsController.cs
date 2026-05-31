using global::Common.Fabric.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Authorize]
    [Route("api/session-orchestrators")]
    public sealed class SessionOrchestratorsController : ControllerBase
    {
        private readonly IGBCCOrchestrator               _gbcc;
        private readonly IKORSOrchestrator               _kors;
        private readonly ISentinelOrchestrator           _sentinel;
        private readonly ILifeGoLiveOrchestrator         _lifeGoLive;
        private readonly ILicenseRegistrationOrchestrator _licenseRegistration;
        private readonly IProductionActivationOrchestrator _productionActivation;
        private readonly ILogger<SessionOrchestratorsController> _logger;

        private const string VERSION = "7.7.7";

        public SessionOrchestratorsController(
            IGBCCOrchestrator                   gbcc,
            IKORSOrchestrator                   kors,
            ISentinelOrchestrator               sentinel,
            ILifeGoLiveOrchestrator             lifeGoLive,
            ILicenseRegistrationOrchestrator    licenseRegistration,
            IProductionActivationOrchestrator   productionActivation,
            ILogger<SessionOrchestratorsController> logger)
        {
            _gbcc                 = gbcc;
            _kors                 = kors;
            _sentinel             = sentinel;
            _lifeGoLive           = lifeGoLive;
            _licenseRegistration  = licenseRegistration;
            _productionActivation = productionActivation;
            _logger               = logger;
        }

        // ─────────────────────────────────────────────────────────────────────
        // POST api/session-orchestrators/gbcc/execute
        // ─────────────────────────────────────────────────────────────────────
        [HttpPost("gbcc/execute")]
        public async Task<IActionResult> ExecuteGBCC(CancellationToken ct)
        {
            _logger.LogInformation("[{V}] GBCC execute called at {T}", VERSION, DateTimeOffset.UtcNow);
            try
            {
                var result = await _gbcc.ExecuteFullGBCCAsync(ct);
                return Ok(new
                {
                    success      = result.Success,
                    orchestrator = "GBCC",
                    executedAt   = DateTimeOffset.UtcNow,
                    result
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[{V}] GBCC execute failed", VERSION);
                return StatusCode(500, new { success = false, orchestrator = "GBCC", error = ex.Message });
            }
        }

        // ─────────────────────────────────────────────────────────────────────
        // POST api/session-orchestrators/kors/execute
        // ─────────────────────────────────────────────────────────────────────
        [HttpPost("kors/execute")]
        public async Task<IActionResult> ExecuteKORS(CancellationToken ct)
        {
            _logger.LogInformation("[{V}] KORS execute called at {T}", VERSION, DateTimeOffset.UtcNow);
            try
            {
                var result = await _kors.ExecuteFullKORSAsync(ct);
                return Ok(new
                {
                    success      = result.Success,
                    orchestrator = "KORS",
                    executedAt   = DateTimeOffset.UtcNow,
                    result
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[{V}] KORS execute failed", VERSION);
                return StatusCode(500, new { success = false, orchestrator = "KORS", error = ex.Message });
            }
        }

        // ─────────────────────────────────────────────────────────────────────
        // POST api/session-orchestrators/sentinel/execute
        // ─────────────────────────────────────────────────────────────────────
        [HttpPost("sentinel/execute")]
        public async Task<IActionResult> ExecuteSentinel(CancellationToken ct)
        {
            _logger.LogInformation("[{V}] Sentinel execute called at {T}", VERSION, DateTimeOffset.UtcNow);
            try
            {
                var result = await _sentinel.ExecuteFullSentinelScanAsync(ct);
                return Ok(new
                {
                    success      = result.Success,
                    orchestrator = "Sentinel",
                    executedAt   = DateTimeOffset.UtcNow,
                    result
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[{V}] Sentinel execute failed", VERSION);
                return StatusCode(500, new { success = false, orchestrator = "Sentinel", error = ex.Message });
            }
        }

        // ─────────────────────────────────────────────────────────────────────
        // POST api/session-orchestrators/life-go-live/execute
        // ─────────────────────────────────────────────────────────────────────
        [HttpPost("life-go-live/execute")]
        public async Task<IActionResult> ExecuteLifeGoLive(CancellationToken ct)
        {
            _logger.LogInformation("[{V}] LifeGoLive execute called at {T}", VERSION, DateTimeOffset.UtcNow);
            try
            {
                var result = await _lifeGoLive.ExecuteFullGoLiveAsync(ct);
                return Ok(new
                {
                    success      = result.Success,
                    orchestrator = "LifeGoLive",
                    executedAt   = DateTimeOffset.UtcNow,
                    result
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[{V}] LifeGoLive execute failed", VERSION);
                return StatusCode(500, new { success = false, orchestrator = "LifeGoLive", error = ex.Message });
            }
        }

        // ─────────────────────────────────────────────────────────────────────
        // POST api/session-orchestrators/license-registration/execute
        // ─────────────────────────────────────────────────────────────────────
        [HttpPost("license-registration/execute")]
        public async Task<IActionResult> ExecuteLicenseRegistration(CancellationToken ct)
        {
            _logger.LogInformation("[{V}] LicenseRegistration execute called at {T}", VERSION, DateTimeOffset.UtcNow);
            try
            {
                var result = await _licenseRegistration.RegisterAllLicensesAsync(ct);
                return Ok(new
                {
                    success      = result.Success,
                    orchestrator = "LicenseRegistration",
                    executedAt   = DateTimeOffset.UtcNow,
                    result
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[{V}] LicenseRegistration execute failed", VERSION);
                return StatusCode(500, new { success = false, orchestrator = "LicenseRegistration", error = ex.Message });
            }
        }

        // ─────────────────────────────────────────────────────────────────────
        // POST api/session-orchestrators/production-activation/execute
        // Body: { "actor": "system" }   OR   ?actor=system
        // ─────────────────────────────────────────────────────────────────────
        [HttpPost("production-activation/execute")]
        public async Task<IActionResult> ExecuteProductionActivation(
            [FromQuery] string actor = "system",
            CancellationToken ct = default)
        {
            _logger.LogInformation("[{V}] ProductionActivation execute called by actor={A} at {T}",
                VERSION, actor, DateTimeOffset.UtcNow);
            try
            {
                var result = await _productionActivation.ExecuteFullProductionActivationAsync(actor, ct);
                return Ok(new
                {
                    success      = result.Success,
                    orchestrator = "ProductionActivation",
                    actor,
                    executedAt   = DateTimeOffset.UtcNow,
                    result
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[{V}] ProductionActivation execute failed (actor={A})", VERSION, actor);
                return StatusCode(500, new { success = false, orchestrator = "ProductionActivation", error = ex.Message });
            }
        }

        // ─────────────────────────────────────────────────────────────────────
        // POST api/session-orchestrators/run-all
        // Body/query: actor=system  (passed to ProductionActivation)
        // Runs all 6 orchestrators sequentially; returns a full aggregate summary.
        // ─────────────────────────────────────────────────────────────────────
        [HttpPost("run-all")]
        public async Task<IActionResult> RunAll(
            [FromQuery] string actor = "system",
            CancellationToken ct = default)
        {
            _logger.LogInformation("[{V}] run-all called (actor={A}) at {T}", VERSION, actor, DateTimeOffset.UtcNow);

            var started    = DateTimeOffset.UtcNow;
            var errors     = new List<string>();
            object gbccResult                = null;
            object korsResult                = null;
            object sentinelResult            = null;
            object lifeGoLiveResult          = null;
            object licenseRegistrationResult = null;
            object productionActivationResult = null;

            // 1 — GBCC
            try
            {
                gbccResult = await _gbcc.ExecuteFullGBCCAsync(ct);
                _logger.LogInformation("[{V}] run-all: GBCC complete", VERSION);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[{V}] run-all: GBCC failed", VERSION);
                errors.Add($"GBCC: {ex.Message}");
            }

            // 2 — KORS
            try
            {
                korsResult = await _kors.ExecuteFullKORSAsync(ct);
                _logger.LogInformation("[{V}] run-all: KORS complete", VERSION);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[{V}] run-all: KORS failed", VERSION);
                errors.Add($"KORS: {ex.Message}");
            }

            // 3 — Sentinel
            try
            {
                sentinelResult = await _sentinel.ExecuteFullSentinelScanAsync(ct);
                _logger.LogInformation("[{V}] run-all: Sentinel complete", VERSION);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[{V}] run-all: Sentinel failed", VERSION);
                errors.Add($"Sentinel: {ex.Message}");
            }

            // 4 — LifeGoLive
            try
            {
                lifeGoLiveResult = await _lifeGoLive.ExecuteFullGoLiveAsync(ct);
                _logger.LogInformation("[{V}] run-all: LifeGoLive complete", VERSION);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[{V}] run-all: LifeGoLive failed", VERSION);
                errors.Add($"LifeGoLive: {ex.Message}");
            }

            // 5 — LicenseRegistration
            try
            {
                licenseRegistrationResult = await _licenseRegistration.RegisterAllLicensesAsync(ct);
                _logger.LogInformation("[{V}] run-all: LicenseRegistration complete", VERSION);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[{V}] run-all: LicenseRegistration failed", VERSION);
                errors.Add($"LicenseRegistration: {ex.Message}");
            }

            // 6 — ProductionActivation
            try
            {
                productionActivationResult = await _productionActivation.ExecuteFullProductionActivationAsync(actor, ct);
                _logger.LogInformation("[{V}] run-all: ProductionActivation complete (actor={A})", VERSION, actor);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[{V}] run-all: ProductionActivation failed (actor={A})", VERSION, actor);
                errors.Add($"ProductionActivation: {ex.Message}");
            }

            var completedAt = DateTimeOffset.UtcNow;
            var overallSuccess = errors.Count == 0;

            _logger.LogInformation("[{V}] run-all complete. Success={S} Errors={E} Duration={D}ms",
                VERSION, overallSuccess, errors.Count, (completedAt - started).TotalMilliseconds);

            return Ok(new
            {
                success    = overallSuccess,
                version    = VERSION,
                actor,
                startedAt  = started,
                completedAt,
                durationMs = (completedAt - started).TotalMilliseconds,
                errors,
                results    = new
                {
                    gbcc                = gbccResult,
                    kors                = korsResult,
                    sentinel            = sentinelResult,
                    lifeGoLive          = lifeGoLiveResult,
                    licenseRegistration = licenseRegistrationResult,
                    productionActivation = productionActivationResult
                }
            });
        }
    }
}
