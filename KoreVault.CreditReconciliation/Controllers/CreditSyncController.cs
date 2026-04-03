using Microsoft.AspNetCore.Mvc;
using KoreVault.CreditReconciliation.Services;

namespace KoreVault.CreditReconciliation.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    public class CreditSyncController : ControllerBase
    {
        private readonly ILogger<CreditSyncController> _logger;
        private readonly ICreditSyncVerificationService _verificationService;

        public CreditSyncController(
            ILogger<CreditSyncController> logger,
            ICreditSyncVerificationService verificationService)
        {
            _logger = logger;
            _verificationService = verificationService;
        }

        /// <summary>
        /// Verify Ledger.
        /// </summary>
        /// <param name="transactionId">The unique identifier.</param>
        /// <param name="false">The false parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("verify/{transactionId}")]
        public async Task<ActionResult<VerificationResult>> VerifyLedger(
            string transactionId, 
            [FromQuery] bool deepCheck = false)
        {
            _logger.LogInformation("Verifying ledger for transaction {TransactionId}, DeepCheck: {DeepCheck}", 
                transactionId, deepCheck);

            var result = await _verificationService.VerifyLedgerAsync(transactionId, deepCheck);

            if (!result.Success)
            {
                return BadRequest(result);
            }

            return Ok(result);
        }

        /// <summary>
        /// Get Status.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("status")]
        public async Task<ActionResult<DaemonStatus>> GetStatus()
        {
            _logger.LogInformation("Getting credit sync daemon status");

            var status = await _verificationService.GetDaemonStatusAsync();

            return Ok(status);
        }

        /// <summary>
        /// Lock Table.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("lock-table")]
        public async Task<ActionResult<object>> LockTable()
        {
            _logger.LogInformation("Locking credit ledger table");

            var success = await _verificationService.LockCreditLedgerAsync();

            if (!success)
            {
                return StatusCode(500, new { message = "Failed to lock credit ledger table" });
            }

            return Ok(new
            {
                message = "Credit ledger table locked successfully",
                timestamp = DateTime.UtcNow
            });
        }

        /// <summary>
        /// Unlock Table.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("unlock-table")]
        public async Task<ActionResult<object>> UnlockTable()
        {
            _logger.LogInformation("Unlocking credit ledger table");

            var success = await _verificationService.UnlockCreditLedgerAsync();

            if (!success)
            {
                return StatusCode(500, new { message = "Failed to unlock credit ledger table" });
            }

            return Ok(new
            {
                message = "Credit ledger table unlocked successfully",
                timestamp = DateTime.UtcNow
            });
        }

        /// <summary>
        /// Restart Daemon.
        /// </summary>
        /// <param name="true">The true parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("restart")]
        public async Task<ActionResult<object>> RestartDaemon([FromQuery] bool safeMode = true)
        {
            _logger.LogInformation("Restarting credit sync daemon, SafeMode: {SafeMode}", safeMode);

            var success = await _verificationService.RestartCreditSyncAsync(safeMode);

            if (!success)
            {
                return StatusCode(500, new { message = "Failed to restart credit sync daemon" });
            }

            return Ok(new
            {
                message = "Credit sync daemon restarted successfully",
                safeMode,
                timestamp = DateTime.UtcNow
            });
        }

        /// <summary>
        /// Resume AI Feed.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("resume-ai-feed")]
        public async Task<ActionResult<object>> ResumeAIFeed()
        {
            _logger.LogInformation("Resuming AI feed for credit sync");

            var success = await _verificationService.ResumeAIFeedAsync();

            if (!success)
            {
                return StatusCode(500, new { message = "Failed to resume AI feed" });
            }

            return Ok(new
            {
                message = "AI feed resumed successfully",
                timestamp = DateTime.UtcNow
            });
        }

        /// <summary>
        /// Execute Recovery Workflow.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("recovery-workflow")]
        public async Task<ActionResult<object>> ExecuteRecoveryWorkflow([FromBody] RecoveryWorkflowRequest request)
        {
            _logger.LogInformation("=== [KoreOps Credit Sync Recovery] Starting recovery workflow ===");

            var results = new List<object>();

            try
            {
                _logger.LogInformation("Phase 1: Locking credit ledger table");
                var lockResult = await _verificationService.LockCreditLedgerAsync();
                results.Add(new { phase = 1, action = "lock-table", success = lockResult });

                if (!lockResult)
                {
                    return StatusCode(500, new { message = "Failed at Phase 1: Lock table", results });
                }

                _logger.LogInformation("Phase 2: Restarting credit sync daemon in safe mode");
                var restartResult = await _verificationService.RestartCreditSyncAsync(safeMode: true);
                results.Add(new { phase = 2, action = "restart-daemon", success = restartResult });

                if (!restartResult)
                {
                    return StatusCode(500, new { message = "Failed at Phase 2: Restart daemon", results });
                }

                _logger.LogInformation("Phase 3: Verifying ledger transaction {TransactionId}", request.TransactionId);
                var verifyResult = await _verificationService.VerifyLedgerAsync(request.TransactionId, deepCheck: true);
                results.Add(new 
                { 
                    phase = 3, 
                    action = "verify-ledger", 
                    success = verifyResult.Success,
                    state = verifyResult.State,
                    settlement_status = verifyResult.SettlementStatus
                });

                if (!verifyResult.Success)
                {
                    return StatusCode(500, new { message = "Failed at Phase 3: Verify ledger", results });
                }

                _logger.LogInformation("Phase 4: Resuming AI feed");
                var aiResult = await _verificationService.ResumeAIFeedAsync();
                results.Add(new { phase = 4, action = "resume-ai-feed", success = aiResult });

                if (!aiResult)
                {
                    return StatusCode(500, new { message = "Failed at Phase 4: Resume AI feed", results });
                }

                _logger.LogInformation("Phase 5: Unlocking credit ledger table");
                var unlockResult = await _verificationService.UnlockCreditLedgerAsync();
                results.Add(new { phase = 5, action = "unlock-table", success = unlockResult });

                if (!unlockResult)
                {
                    return StatusCode(500, new { message = "Failed at Phase 5: Unlock table", results });
                }

                _logger.LogInformation("Phase 6: Getting daemon status");
                var status = await _verificationService.GetDaemonStatusAsync();
                results.Add(new 
                { 
                    phase = 6, 
                    action = "check-status", 
                    success = true,
                    daemon_status = status 
                });

                _logger.LogInformation("=== [Credit Sync Completed Successfully] ===");

                return Ok(new
                {
                    message = "Credit sync recovery workflow completed successfully",
                    transaction_id = request.TransactionId,
                    phases_completed = 6,
                    results,
                    final_status = status,
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Recovery workflow failed");

                return StatusCode(500, new
                {
                    message = $"Recovery workflow failed: {ex.Message}",
                    results,
                    timestamp = DateTime.UtcNow
                });
            }
        }
    }

    public class RecoveryWorkflowRequest
    {
        public string TransactionId { get; set; } = "ETH-CR-00342";
    }
}
