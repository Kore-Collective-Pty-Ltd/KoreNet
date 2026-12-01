using System;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using KoreNet.TransactionGate.Holds;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Operator surface for transfer holds (KORE-TRANSFER-HOLD-MANAGEMENT-V2).
    /// Human-operated workflow: ordinary authenticated actions under the API's RBAC —
    /// protected-hold releases require the recorded approval fields to be set here,
    /// then the hold manager applies the full resume rule on revalidation.
    /// </summary>
    [ApiController]
    [Route("api/holds")]
    [Authorize]
    public class TransferHoldsController : ControllerBase
    {
        private readonly FabricDbContext _fabric;
        private readonly ITransferHoldRepository _holds;
        private readonly ITransferHoldManager _holdManager;
        private readonly ILogger<TransferHoldsController> _logger;

        public TransferHoldsController(
            FabricDbContext fabric,
            ITransferHoldRepository holds,
            ITransferHoldManager holdManager,
            ILogger<TransferHoldsController> logger)
        {
            _fabric = fabric;
            _holds = holds;
            _holdManager = holdManager;
            _logger = logger;
        }

        /// <summary>List active holds, optionally filtered by transfer.</summary>
        [HttpGet]
        public async Task<IActionResult> ListActive([FromQuery] string? transferId, CancellationToken ct)
        {
            var query = _fabric.TransferHolds.AsQueryable();
            if (!string.IsNullOrWhiteSpace(transferId))
                query = query.Where(h => h.TransferId == transferId);
            else
                query = query.Where(h => h.State == nameof(TransferHoldState.Active));

            var holds = await query.OrderByDescending(h => h.PlacedAtUtc).Take(500).ToListAsync(ct);
            return Ok(holds);
        }

        /// <summary>Get a single hold.</summary>
        [HttpGet("{holdId}")]
        public async Task<IActionResult> Get(string holdId, CancellationToken ct)
        {
            var hold = await _fabric.TransferHolds.FirstOrDefaultAsync(h => h.HoldId == holdId, ct);
            return hold is null ? NotFound() : Ok(hold);
        }

        /// <summary>Place a hold on a transfer.</summary>
        [HttpPost]
        public async Task<IActionResult> Place([FromBody] PlaceHoldRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(request.TransferId))
                return BadRequest("transferId is required");
            if (!Enum.TryParse<TransferHoldType>(request.HoldType, ignoreCase: true, out var holdType))
                return BadRequest($"unknown holdType {request.HoldType}");

            var hold = new TransferHoldEntity
            {
                Id = Guid.NewGuid(),
                HoldId = request.HoldId ?? Guid.NewGuid().ToString("N"),
                TransferId = request.TransferId,
                CorrelationId = request.CorrelationId ?? request.TransferId,
                HoldType = holdType.ToString(),
                State = nameof(TransferHoldState.Active),
                Reason = request.Reason ?? string.Empty,
                PlacedBy = User.Identity?.Name ?? "api",
                PlacedAtUtc = DateTimeOffset.UtcNow,
                ApprovedDesignatedAccountId = request.ApprovedDesignatedAccountId,
                ApprovedBeneficialHolderId = request.ApprovedBeneficialHolderId,
                AuthorizedAmount = request.AuthorizedAmount,
                AuthorizedCurrency = request.AuthorizedCurrency
            };

            _fabric.TransferHolds.Add(hold);
            await _fabric.SaveChangesAsync(ct);

            _logger.LogInformation(
                "Hold {HoldId} ({HoldType}) placed on transfer {TransferId} by {Actor}",
                hold.HoldId, hold.HoldType, hold.TransferId, hold.PlacedBy);

            return CreatedAtAction(nameof(Get), new { holdId = hold.HoldId }, hold);
        }

        /// <summary>Trigger a revalidation of a single hold.</summary>
        [HttpPost("{holdId}/revalidate")]
        public async Task<IActionResult> Revalidate(string holdId, CancellationToken ct)
        {
            var hold = await _holds.GetAsync(holdId, ct);
            if (hold is null) return NotFound();

            var outcome = await _holdManager.RevalidateAsync(hold, ct);
            return Ok(outcome);
        }

        /// <summary>
        /// Record the protected-hold release decision: the resolved cause and the
        /// approval id issued through the approvals workflow. The hold is NOT cleared
        /// here — it is released only when a revalidation confirms the full resume
        /// rule (RESOLVE_CAUSE_AND_RECORD_REQUIRED_APPROVAL).
        /// </summary>
        [HttpPost("{holdId}/release-approval")]
        public async Task<IActionResult> RecordReleaseApproval(
            string holdId, [FromBody] ReleaseApprovalRequest request, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(request.ApprovalId))
                return BadRequest("approvalId is required");

            var hold = await _fabric.TransferHolds.FirstOrDefaultAsync(h => h.HoldId == holdId, ct);
            if (hold is null) return NotFound();
            if (hold.State != nameof(TransferHoldState.Active))
                return Conflict($"hold is {hold.State}");

            hold.CauseResolved = request.CauseResolved;
            hold.ReleaseApprovalId = request.ApprovalId;
            await _fabric.SaveChangesAsync(ct);

            _logger.LogInformation(
                "Release approval {ApprovalId} recorded on hold {HoldId} (causeResolved={CauseResolved}) by {Actor}",
                request.ApprovalId, holdId, request.CauseResolved, User.Identity?.Name);

            return Ok(hold);
        }

        /// <summary>Record that all approvals required for the transfer are complete.</summary>
        [HttpPost("{holdId}/approvals-complete")]
        public async Task<IActionResult> RecordApprovalsComplete(string holdId, CancellationToken ct)
        {
            var hold = await _fabric.TransferHolds.FirstOrDefaultAsync(h => h.HoldId == holdId, ct);
            if (hold is null) return NotFound();

            hold.ApprovalsComplete = true;
            await _fabric.SaveChangesAsync(ct);
            return Ok(hold);
        }

        /// <summary>Evaluate close readiness for a transfer (all reconciliation checks matched).</summary>
        [HttpGet("transfer/{transferId}/close-readiness")]
        public async Task<IActionResult> CloseReadiness(string transferId, CancellationToken ct)
        {
            var readiness = await _holdManager.EvaluateCloseReadinessAsync(transferId, ct);
            return Ok(readiness);
        }
    }

    public sealed class PlaceHoldRequest
    {
        public string? HoldId { get; set; }
        public string TransferId { get; set; } = string.Empty;
        public string? CorrelationId { get; set; }
        public string HoldType { get; set; } = string.Empty;
        public string? Reason { get; set; }
        public string? ApprovedDesignatedAccountId { get; set; }
        public string? ApprovedBeneficialHolderId { get; set; }
        public decimal? AuthorizedAmount { get; set; }
        public string? AuthorizedCurrency { get; set; }
    }

    public sealed class ReleaseApprovalRequest
    {
        public string ApprovalId { get; set; } = string.Empty;
        public bool CauseResolved { get; set; } = true;
    }
}
