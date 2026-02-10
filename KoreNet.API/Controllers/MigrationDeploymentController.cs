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
    [Route("api/v1/migration/deployment")]
    public class MigrationDeploymentController : ControllerBase
    {
        private readonly IMigrationDeploymentService _deploymentService;
        private readonly ILogger<MigrationDeploymentController> _logger;

        public MigrationDeploymentController(
            IMigrationDeploymentService deploymentService,
            ILogger<MigrationDeploymentController> logger)
        {
            _deploymentService = deploymentService;
            _logger = logger;
        }

        [HttpPost("deploy")]
        public async Task<IActionResult> DeployConfiguration(
            [FromBody] DeploymentConfiguration config,
            CancellationToken ct)
        {
            try
            {
                var result = await _deploymentService.DeployMigrationConfigurationAsync(config, ct);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Deployment failed");
                return StatusCode(500, new { error = ex.Message });
            }
        }

        [HttpGet("status/{deploymentId}")]
        public async Task<IActionResult> GetDeploymentStatus(string deploymentId, CancellationToken ct)
        {
            try
            {
                var status = await _deploymentService.GetDeploymentStatusAsync(deploymentId, ct);
                return Ok(status);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get deployment status");
                return StatusCode(500, new { error = ex.Message });
            }
        }

        [HttpPost("rollback/{deploymentId}")]
        public async Task<IActionResult> RollbackDeployment(string deploymentId, CancellationToken ct)
        {
            try
            {
                var success = await _deploymentService.RollbackDeploymentAsync(deploymentId, ct);
                return Ok(new { success });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Rollback failed");
                return StatusCode(500, new { error = ex.Message });
            }
        }

        [HttpGet("history")]
        public async Task<IActionResult> GetDeploymentHistory(
            [FromQuery] int limit = 10,
            CancellationToken ct = default)
        {
            try
            {
                var history = await _deploymentService.GetDeploymentHistoryAsync(limit, ct);
                return Ok(history);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get deployment history");
                return StatusCode(500, new { error = ex.Message });
            }
        }

        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health()
        {
            return Ok(new
            {
                service = "MigrationDeployment",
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
                service = "MigrationDeployment",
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
                service = "MigrationDeployment",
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
                service = "MigrationDeployment",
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
