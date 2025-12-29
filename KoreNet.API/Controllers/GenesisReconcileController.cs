using System;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using Common.Fabric.Genesis.Reconcile;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/genesis/reconcile")]
    public class GenesisReconcileController : ControllerBase
    {
        private readonly ILogger<GenesisReconcileController> _logger;
        private readonly ISentinelGenesisReconcileTrigger _reconcileTrigger;

        public GenesisReconcileController(
            ILogger<GenesisReconcileController> logger,
            ISentinelGenesisReconcileTrigger reconcileTrigger)
        {
            _logger = logger;
            _reconcileTrigger = reconcileTrigger;
        }

        [HttpPost("webhook")]
        [AllowAnonymous]
        public async Task<IActionResult> ProcessWebhook(
            [FromBody] LogicAppWebhookPayload payload,
            CancellationToken ct)
        {
            _logger.LogInformation(
                "Received Genesis Reconcile webhook {WebhookId} for environment {Environment}",
                payload.WebhookId, payload.Request?.Environment);

            try
            {
                var result = await _reconcileTrigger.ProcessWebhookAsync(payload, ct);

                if (result.Success)
                {
                    return Ok(new
                    {
                        success = true,
                        runId = result.RunId,
                        phase = result.Phase.ToString(),
                        mode = result.Mode.ToString(),
                        auditPath = result.AuditPath,
                        ackRequest = result.AckRequest != null ? new
                        {
                            runId = result.AckRequest.RunId,
                            requiredPhrase = result.AckRequest.RequiredAckPhrase,
                            expiresAt = result.AckRequest.ExpiresAt,
                            totalActions = result.AckRequest.TotalActions
                        } : null,
                        plan = result.Plan != null ? new
                        {
                            totalTransactions = result.Plan.TotalTransactions,
                            completedCount = result.Plan.CompletedCount,
                            incompleteAckCount = result.Plan.IncompleteAckCount,
                            incompleteOpsNotifyCount = result.Plan.IncompleteOpsNotifyCount,
                            stuckPendingCount = result.Plan.StuckPendingCount,
                            dataRequiredCount = result.Plan.DataRequiredCount,
                            actionsCount = result.Plan.Actions?.Count ?? 0
                        } : null,
                        certificate = result.Certificate
                    });
                }
                else
                {
                    return BadRequest(new
                    {
                        success = false,
                        runId = result.RunId,
                        error = result.ErrorMessage,
                        errorCode = result.ErrorCode,
                        phase = result.Phase.ToString()
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing Genesis Reconcile webhook {WebhookId}", payload.WebhookId);
                return StatusCode(500, new
                {
                    success = false,
                    error = ex.Message,
                    errorCode = "INTERNAL_ERROR"
                });
            }
        }

        [HttpPost("ack")]
        [AllowAnonymous]
        public async Task<IActionResult> SubmitAcknowledgment(
            [FromBody] HumanAckResponse ackResponse,
            CancellationToken ct)
        {
            _logger.LogInformation(
                "Received human acknowledgment for run {RunId} by {AcknowledgedBy}",
                ackResponse.RunId, ackResponse.AcknowledgedBy);

            try
            {
                var validationResult = await _reconcileTrigger.ValidateHumanAckAsync(ackResponse, ct);

                if (!validationResult.IsValid)
                {
                    return BadRequest(new
                    {
                        success = false,
                        error = validationResult.ErrorMessage,
                        errorCode = validationResult.ErrorCode
                    });
                }

                var result = await _reconcileTrigger.ContinueAfterAckAsync(
                    ackResponse.RunId, ackResponse, ct);

                if (result.Success)
                {
                    return Ok(new
                    {
                        success = true,
                        runId = result.RunId,
                        phase = result.Phase.ToString(),
                        auditPath = result.AuditPath,
                        certificate = result.Certificate
                    });
                }
                else
                {
                    return BadRequest(new
                    {
                        success = false,
                        runId = result.RunId,
                        error = result.ErrorMessage,
                        errorCode = result.ErrorCode,
                        phase = result.Phase.ToString()
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing acknowledgment for run {RunId}", ackResponse.RunId);
                return StatusCode(500, new
                {
                    success = false,
                    error = ex.Message,
                    errorCode = "INTERNAL_ERROR"
                });
            }
        }

        [HttpGet("status/{runId}")]
        [AllowAnonymous]
        public IActionResult GetStatus(string runId)
        {
            _logger.LogInformation("Getting status for run {RunId}", runId);

            return Ok(new
            {
                runId = runId,
                service = "genesis-reconcile",
                version = "7.7.7",
                timestamp = DateTime.UtcNow,
                message = "Status endpoint available. Use webhook endpoint to trigger reconciliation."
            });
        }

        [HttpGet("healthcheck")]
        [AllowAnonymous]
        public IActionResult Health()
        {
            return Ok(new
            {
                status = "healthy",
                service = "genesis-reconcile",
                version = "7.7.7",
                timestamp = DateTime.UtcNow
            });
        }
    }
}
