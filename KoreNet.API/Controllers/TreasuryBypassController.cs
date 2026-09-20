using System.Threading;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.SettlementTruth;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/treasury/bypass")]
    public class TreasuryBypassController : ControllerBase
    {
        private readonly ITreasuryBypassService _bypass;
        private readonly ILogger<TreasuryBypassController> _logger;

        public TreasuryBypassController(ITreasuryBypassService bypass, ILogger<TreasuryBypassController> logger)
        {
            _bypass = bypass;
            _logger = logger;
        }
        [HttpPost("activate")]
        [AllowAnonymous]
        public async Task<IActionResult> Activate([FromBody] BypassActivateRequest req, CancellationToken ct)
        {
            _logger.LogInformation("[TreasuryBypass] Activating standby bypass for KoreId={KoreId}", req.KoreId);
            var result = await _bypass.ActivateStandbyBypassAsync(req.KoreId, ct);
            return Ok(new { success = true, result });
        }
        [HttpPost("execute")]
        [AllowAnonymous]
        public async Task<IActionResult> Execute([FromBody] TreasuryBypassRequest req, CancellationToken ct)
        {
            _logger.LogInformation("[TreasuryBypass] Executing bypass RequestId={RequestId}", req.RequestId);
            var result = await _bypass.ExecuteTreasuryBypassAsync(req, ct);
            return Ok(new { success = true, result });
        }
        [HttpPost("deactivate")]
        [AllowAnonymous]
        public async Task<IActionResult> Deactivate([FromBody] BypassDeactivateRequest req, CancellationToken ct)
        {
            _logger.LogInformation("[TreasuryBypass] Deactivating bypass RequestId={RequestId} Reason={Reason}", req.RequestId, req.Reason);
            var result = await _bypass.DeactivateBypassAsync(req.RequestId, req.Reason, ct);
            return Ok(new { success = true, result });
        }
        [HttpGet("active")]
        [AllowAnonymous]
        public async Task<IActionResult> GetActive(CancellationToken ct)
        {
            var bypasses = await _bypass.GetActiveBypassesAsync(ct);
            return Ok(new { success = true, bypasses });
        }
        [HttpGet("status/{requestId}")]
        [AllowAnonymous]
        public async Task<IActionResult> GetStatus(string requestId, CancellationToken ct)
        {
            var status = await _bypass.GetBypassStatusAsync(requestId, ct);
            if (status == null) return NotFound(new { success = false, message = "Bypass request not found" });
            return Ok(new { success = true, status });
        }
        [HttpGet("eligible/{koreId}")]
        [AllowAnonymous]
        public async Task<IActionResult> CheckEligibility(string koreId, [FromQuery] string bankCode, CancellationToken ct)
        {
            var eligible = await _bypass.CheckBypassEligibilityAsync(koreId, bankCode, ct);
            return Ok(new { success = true, eligible });
        }
        [HttpPost("reconcile")]
        [AllowAnonymous]
        public async Task<IActionResult> Reconcile([FromBody] BypassReconcileRequest req, CancellationToken ct)
        {
            _logger.LogInformation("[TreasuryBypass] Reconciling RequestId={RequestId} FormalRef={FormalRef}", req.RequestId, req.FormalPostingReference);
            await _bypass.ReconcileFormalPostingAsync(req.RequestId, req.FormalPostingReference, ct);
            return Ok(new { success = true, message = "Reconciliation posted" });
        }
    }

    public class BypassActivateRequest
    {
        public string KoreId { get; set; } = string.Empty;
    }

    public class BypassDeactivateRequest
    {
        public string RequestId { get; set; } = string.Empty;
        public string Reason { get; set; } = string.Empty;
    }

    public class BypassReconcileRequest
    {
        public string RequestId { get; set; } = string.Empty;
        public string FormalPostingReference { get; set; } = string.Empty;
    }
}
