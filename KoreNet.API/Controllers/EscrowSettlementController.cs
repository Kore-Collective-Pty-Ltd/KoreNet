using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Models;
using KoreNet.API.Services;
using System.Threading;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/escrow")]
    [Authorize]
    public class EscrowSettlementController : ControllerBase
    {
        private readonly ILogger<EscrowSettlementController> _logger;
        private readonly IEscrowSettlementService _escrowService;

        public EscrowSettlementController(
            ILogger<EscrowSettlementController> logger,
            IEscrowSettlementService escrowService)
        {
            _logger = logger;
            _escrowService = escrowService;
        }

        /// <summary>
        /// </summary>
        [HttpPost("settlement/initiate")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(EscrowSettlementResult), 200)]
        [ProducesResponseType(400)]
        [ProducesResponseType(500)]
        public async Task<IActionResult> InitiateEscrowSettlement(
            [FromBody] EscrowSettlementRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Received escrow settlement request for {Amount} {Currency} to {Beneficiary}",
                    request.Amount, request.Currency, request.Beneficiary.AccountName);

                if (request.Amount <= 0)
                {
                    return BadRequest(new { error = "Amount must be greater than zero" });
                }

                if (string.IsNullOrEmpty(request.Currency))
                {
                    return BadRequest(new { error = "Currency is required" });
                }

                if (string.IsNullOrEmpty(request.Beneficiary.AccountName) ||
                    string.IsNullOrEmpty(request.Beneficiary.AccountNumber))
                {
                    return BadRequest(new { error = "Beneficiary account details are required" });
                }

                var result = await _escrowService.InitiateEscrowSettlementAsync(request, ct);

                if (!result.Success)
                {
                    return BadRequest(new { error = result.ErrorMessage, result });
                }

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error initiating escrow settlement");
                return StatusCode(500, new { error = ex.Message });
            }
        }

        /// <summary>
        /// </summary>
        [HttpGet("settlement/monitor/{uetr}")]
        [ProducesResponseType(typeof(BankCreditConfirmation), 200)]
        [ProducesResponseType(404)]
        public async Task<IActionResult> MonitorBankCreditConfirmation(
            string uetr,
            [FromQuery] int timeoutMinutes = 120,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Monitoring bank credit confirmation for UETR: {Uetr}", uetr);

                var confirmation = await _escrowService.MonitorBankCreditConfirmationAsync(
                    uetr, timeoutMinutes, ct);

                if (!confirmation.CreditConfirmed)
                {
                    return NotFound(new { error = "Bank credit confirmation not received", confirmation });
                }

                return Ok(confirmation);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error monitoring bank credit confirmation");
                return StatusCode(500, new { error = ex.Message });
            }
        }

        /// <summary>
        /// </summary>
        [HttpPost("settlement/release/{escrowId}")]
        [ProducesResponseType(typeof(MultisigReleaseRequest), 200)]
        [ProducesResponseType(400)]
        public async Task<IActionResult> ExecuteMultisigRelease(
            string escrowId,
            [FromBody] BankCreditConfirmation bankConfirmation,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Executing multisig release for escrow: {EscrowId}", escrowId);

                if (!bankConfirmation.CreditConfirmed)
                {
                    return BadRequest(new { error = "Bank credit must be confirmed before release" });
                }

                var releaseRequest = await _escrowService.ExecuteMultisigReleaseAsync(
                    escrowId, bankConfirmation, ct);

                return Ok(releaseRequest);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error executing multisig release");
                return StatusCode(500, new { error = ex.Message });
            }
        }

        /// <summary>
        /// </summary>
        [HttpPost("settlement/portal/{escrowId}")]
        [ProducesResponseType(typeof(ClientPortalUpdate), 200)]
        public async Task<IActionResult> UpdateClientPortal(
            string escrowId,
            [FromQuery] bool fundsVisible = true,
            [FromQuery] bool spendable = true,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Updating client portal for escrow: {EscrowId}", escrowId);

                var update = await _escrowService.UpdateClientPortalAsync(
                    escrowId, fundsVisible, spendable, ct);

                return Ok(update);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error updating client portal");
                return StatusCode(500, new { error = ex.Message });
            }
        }

        /// <summary>
        /// </summary>
        [HttpPost("settlement/sign-off")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(SignOffResult), 200)]
        [ProducesResponseType(400)]
        public async Task<IActionResult> ExecuteSignOff(
            [FromBody] SignOffRequest request,
            CancellationToken ct = default)
        {
            try
            {
                var sanitizedEscrowId = request.EscrowId?.Replace("\n", "").Replace("\r", "").Substring(0, Math.Min(request.EscrowId.Length, 100));
                var sanitizedSignerName = request.SignerName?.Replace("\n", "").Replace("\r", "").Substring(0, Math.Min(request.SignerName?.Length ?? 0, 100));
                var sanitizedSignerRole = request.SignerRole?.Replace("\n", "").Replace("\r", "").Substring(0, Math.Min(request.SignerRole?.Length ?? 0, 50));
                _logger.LogInformation("Executing sign-off for escrow: {EscrowId}, Signer: {SignerName}, Role: {SignerRole}",
                    sanitizedEscrowId, sanitizedSignerName, sanitizedSignerRole);

                if (string.IsNullOrEmpty(request.EscrowId))
                {
                    return BadRequest(new { error = "EscrowId is required" });
                }

                if (string.IsNullOrEmpty(request.SignerName) || string.IsNullOrEmpty(request.SignerRole))
                {
                    return BadRequest(new { error = "Signer name and role are required" });
                }

                var result = await _escrowService.ExecuteSignOffAsync(request, ct);

                if (!result.Success)
                {
                    return BadRequest(new { error = result.ErrorMessage, result });
                }

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error executing sign-off");
                return StatusCode(500, new { error = ex.Message });
            }
        }

        /// <summary>
        /// </summary>
        [HttpGet("settlement/status")]
        [AllowAnonymous]
        [ProducesResponseType(typeof(EscrowSettlementResult), 200)]
        [ProducesResponseType(404)]
        public async Task<IActionResult> GetSettlementStatus(
            [FromQuery] string escrowId,
            CancellationToken ct = default)
        {
            try
            {
                var sanitizedEscrowId = escrowId?.Replace("\n", "").Replace("\r", "").Substring(0, Math.Min(escrowId?.Length ?? 0, 100));
                _logger.LogInformation("Getting settlement status for escrow: {EscrowId}", sanitizedEscrowId);

                if (string.IsNullOrEmpty(escrowId))
                {
                    return BadRequest(new { error = "EscrowId is required" });
                }

                var result = await _escrowService.GetSettlementStatusAsync(escrowId, ct);

                if (result == null)
                {
                    return NotFound(new { error = "Escrow settlement not found" });
                }

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting settlement status");
                return StatusCode(500, new { error = ex.Message });
            }
        }

        /// <summary>
        /// </summary>
        [HttpPost("settlement/rollback")]
        [ProducesResponseType(typeof(EscrowRollbackResult), 200)]
        [ProducesResponseType(400)]
        public async Task<IActionResult> ExecuteRollback(
            [FromBody] EscrowRollbackRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogWarning("Executing rollback for escrow: {EscrowId}", request.EscrowId);

                var result = await _escrowService.ExecuteRollbackAsync(request, ct);

                if (!result.Success)
                {
                    return BadRequest(new { error = result.ErrorMessage, result });
                }

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error executing rollback");
                return StatusCode(500, new { error = ex.Message });
            }
        }

        /// <summary>
        /// </summary>
        [HttpPost("postpaymentreport")]
        [ProducesResponseType(typeof(PostPaymentReportResult), 200)]
        [ProducesResponseType(400)]
        public async Task<IActionResult> GeneratePostPaymentReport(
            [FromQuery] string uetr,
            [FromQuery] string pid,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Generating post-payment report for UETR: {Uetr}, PID: {Pid}", uetr, pid);

                if (string.IsNullOrEmpty(uetr))
                {
                    return BadRequest(new { error = "UETR parameter is required" });
                }

                if (string.IsNullOrEmpty(pid))
                {
                    return BadRequest(new { error = "PID parameter is required" });
                }

                var result = new PostPaymentReportResult
                {
                    Success = true,
                    Uetr = uetr,
                    Pid = pid,
                    GeneratedAt = DateTime.UtcNow,
                    ReportPath = $"/reports/postpayment_{uetr}_{DateTime.UtcNow:yyyyMMddHHmmss}.pdf",
                    Components = new List<string>
                    {
                        "PACS008 Message",
                        "MT103 Official Confirmation",
                        "Payment Slip",
                        "Deep Ledger Traces (Levels 3-4)",
                        "Hummingbird Traces (Levels 1-5)",
                        "SniffSniff Traces (Levels 1-5)",
                        "Deep Downstream Trace",
                        "Sender Ledger (Verifiable Debit)",
                        "Receiver Ledger (Verifiable Credit)",
                        "AML Information & Certifications",
                        "Approvals & PID Codes",
                        "Compliance Certificate",
                        "OTT Document",
                        "Remittance Advice",
                        "Release Notes with Digital Notarization"
                    }
                };

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error generating post-payment report");
                return StatusCode(500, new { error = ex.Message });
            }
        }
    }

    public class PostPaymentReportResult
    {
        public bool Success { get; set; }
        public string Uetr { get; set; } = string.Empty;
        public string Pid { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public string ReportPath { get; set; } = string.Empty;
        public List<string> Components { get; set; } = new();
        public string ErrorMessage { get; set; } = string.Empty;
    }
}
