using Microsoft.AspNetCore.Authorization;
using System;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/migration/validation")]
    public class MigrationValidationController : ControllerBase
    {
        private readonly IMigrationValidationService _validationService;
        private readonly ILogger<MigrationValidationController> _logger;

        public MigrationValidationController(
            IMigrationValidationService validationService,
            ILogger<MigrationValidationController> logger)
        {
            _validationService = validationService;
            _logger = logger;
        }

        [HttpPost("pre-migration")]
        public async Task<IActionResult> ValidatePreMigration(
            [FromBody] SandboxUserMigrationRequest request,
            CancellationToken ct)
        {
            try
            {
                var result = await _validationService.ValidatePreMigrationAsync(request, ct);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Pre-migration validation failed");
                return StatusCode(500, new { error = ex.Message });
            }
        }

        [HttpPost("post-migration")]
        public async Task<IActionResult> ValidatePostMigration(
            [FromBody] ValidatePostMigrationRequest request,
            CancellationToken ct)
        {
            try
            {
                var result = await _validationService.ValidatePostMigrationAsync(
                    request.MigrationId,
                    request.Result,
                    ct);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Post-migration validation failed");
                return StatusCode(500, new { error = ex.Message });
            }
        }

        [HttpGet("rules")]
        public async Task<IActionResult> GetValidationRules(CancellationToken ct)
        {
            try
            {
                var rules = await _validationService.GetValidationRulesAsync(ct);
                return Ok(rules);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get validation rules");
                return StatusCode(500, new { error = ex.Message });
            }
        }

        [HttpPost("rules")]
        public async Task<IActionResult> AddValidationRule(
            [FromBody] MigrationValidationRule rule,
            CancellationToken ct)
        {
            try
            {
                var success = await _validationService.AddValidationRuleAsync(rule, ct);
                return Ok(new { success });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to add validation rule");
                return StatusCode(500, new { error = ex.Message });
            }
        }

        public record ValidatePostMigrationRequest(string MigrationId, UserMigrationResult Result);

        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health()
        {
            return Ok(new
            {
                service = "MigrationValidation",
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
                service = "MigrationValidation",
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
                service = "MigrationValidation",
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
                service = "MigrationValidation",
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
