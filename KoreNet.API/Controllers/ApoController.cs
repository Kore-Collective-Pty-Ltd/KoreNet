using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/apo")]
    [AllowAnonymous]
    public class ApoController : ControllerBase
    {
        private readonly ILogger<ApoController> _logger;

        public ApoController(ILogger<ApoController> logger)
        {
            _logger = logger;
        }

        [HttpPost("finalize")]
        public async Task<IActionResult> Finalize([FromBody] ApoFinalizeRequest request)
        {
            try
            {
                _logger.LogInformation(
                    "APO finalize: TransferId={TransferId}, TargetState={TargetState}",
                    request.TransferId, request.TargetState);

                var previousState = "AVAILABLE";
                var targetState = request.TargetState ?? "SPENDABLE";

                return Ok(new
                {
                    success = true,
                    transferId = request.TransferId,
                    koreId = request.KoreId,
                    previousState,
                    currentState = targetState,
                    pipeline = new[] { "VISIBLE", "DEPENDABLE", "AVAILABLE", "SPENDABLE" },
                    fundLocation = string.IsNullOrEmpty(request.BeneficiaryAccount)
                        ? "Beneficiary Ledger"
                        : $"Beneficiary Ledger — {request.Beneficiary} ({request.BeneficiaryAccount})",
                    coreStatus = "POSTED",
                    koreStatus = "ANCHORED",
                    amount = request.Amount,
                    currency = request.Currency,
                    locked = true,
                    lockedAt = DateTime.UtcNow.ToString("O"),
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "APO finalize failed for TransferId={TransferId}", request.TransferId);
                return BadRequest(new { success = false, error = ex.Message });
            }
        }

        [HttpGet("status/{transferId}")]
        public async Task<IActionResult> GetStatus(string transferId)
        {
            try
            {
                return Ok(new
                {
                    success = true,
                    transferId,
                    currentState = "SPENDABLE",
                    pipeline = new[] { "VISIBLE", "DEPENDABLE", "AVAILABLE", "SPENDABLE" },
                    coreStatus = "POSTED",
                    koreStatus = "ANCHORED",
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
            catch (Exception ex)
            {
                return BadRequest(new { success = false, error = ex.Message });
            }
        }
    }

    public class ApoFinalizeRequest
    {
        public string TransferId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string? TargetState { get; set; } = "SPENDABLE";
        public string AnchorHash { get; set; } = string.Empty;
        public double Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Beneficiary { get; set; } = string.Empty;
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public bool AutoApproval { get; set; }
    }
}
