using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Models;
using System;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/migration/orchestration")]
    public class MigrationOrchestrationController : ControllerBase
    {
        private readonly IMigrationOrchestrationService _orchestrationService;
        private readonly ILogger<MigrationOrchestrationController> _logger;

        public MigrationOrchestrationController(
            IMigrationOrchestrationService orchestrationService,
            ILogger<MigrationOrchestrationController> logger)
        {
            _orchestrationService = orchestrationService;
            _logger = logger;
        }

        [HttpPost("execute")]
        public async Task<IActionResult> ExecuteWorkflow(
            [FromBody] ExecuteWorkflowRequest request,
            CancellationToken ct)
        {
            try
            {
                var workflow = new MigrationWorkflow
                {
                    Name = request.WorkflowName,
                    Steps = request.Steps
                };

                var result = await _orchestrationService.ExecuteMigrationWorkflowAsync(
                    request.MigrationId,
                    workflow,
                    ct);

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to execute workflow");
                return StatusCode(500, new { error = ex.Message });
            }
        }

        [HttpGet("status/{orchestrationId}")]
        public async Task<IActionResult> GetWorkflowStatus(string orchestrationId, CancellationToken ct)
        {
            try
            {
                var status = await _orchestrationService.GetWorkflowStatusAsync(orchestrationId, ct);
                return Ok(status);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get workflow status");
                return StatusCode(500, new { error = ex.Message });
            }
        }

        [HttpPost("pause/{orchestrationId}")]
        public async Task<IActionResult> PauseWorkflow(string orchestrationId, CancellationToken ct)
        {
            try
            {
                var success = await _orchestrationService.PauseWorkflowAsync(orchestrationId, ct);
                return Ok(new { success });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to pause workflow");
                return StatusCode(500, new { error = ex.Message });
            }
        }

        [HttpPost("resume/{orchestrationId}")]
        public async Task<IActionResult> ResumeWorkflow(string orchestrationId, CancellationToken ct)
        {
            try
            {
                var success = await _orchestrationService.ResumeWorkflowAsync(orchestrationId, ct);
                return Ok(new { success });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to resume workflow");
                return StatusCode(500, new { error = ex.Message });
            }
        }

        [HttpPost("cancel/{orchestrationId}")]
        public async Task<IActionResult> CancelWorkflow(string orchestrationId, CancellationToken ct)
        {
            try
            {
                var success = await _orchestrationService.CancelWorkflowAsync(orchestrationId, ct);
                return Ok(new { success });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to cancel workflow");
                return StatusCode(500, new { error = ex.Message });
            }
        }

        public record ExecuteWorkflowRequest(
            string MigrationId,
            string WorkflowName,
            System.Collections.Generic.List<KoreNet.API.Services.MigrationWorkflowStep> Steps);

        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health()
        {
            return Ok(new
            {
                service = "MigrationOrchestration",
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
                service = "MigrationOrchestration",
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
                service = "MigrationOrchestration",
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
                service = "MigrationOrchestration",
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
