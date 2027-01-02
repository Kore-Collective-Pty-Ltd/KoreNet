using Fabric.Data.Data;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.API.Controllers;

[ApiController, Authorize, Route("api/Approval")]
public sealed class SigningApprovalController(
    IConfiguration config, IApprovalWorkflowService approvals, FabricDbContext db,
    global::Common.Fabric.Audit.IAuditTrail audit) : ControllerBase
{
    public sealed record SignedRequest(string Proof);

    [HttpPost("signing-queue")]
    public async Task<IActionResult> Queue(SignedRequest body, CancellationToken ct)
    {
        var reader = SigningApprovalPolicy.Verify(config, body.Proof, read: true);
        if (reader is not { Kind: "queue", Item: "pending", Revision: "current" }) return Forbid();
        var (ids, roles) = ApprovalController.ResolvePendingApprovalReader(User);
        var assigned = await Task.WhenAll(ids.Select(id => approvals.GetPendingApprovalsForUserAsync(id, roles)));
        var mine = ApprovalController.FilterPendingApprovalInbox(assigned.SelectMany(a => a), ids);
        var pending = await approvals.GetApprovalQueueAsync(int.MaxValue, ct);
        var rows = mine.Concat(pending.Where(SigningApprovalPolicy.BankReview))
            .DistinctBy(a => a.RequestId).Select(a => new
            {
                a.RequestId, a.PaymentType, a.CreatedAt, a.Amount, a.Currency,
                canAct = ApprovalController.CanAct(a, User),
                canOverride = SigningApprovalPolicy.BankReview(a),
                revision = SigningApprovalPolicy.Revision(a)
            }).ToArray();
        return Ok(new { success = true, approvals = rows });
    }

    [HttpPost("internal-approval")]
    public async Task<IActionResult> Approve(SignedRequest body, CancellationToken ct)
    {
        var decision = SigningApprovalPolicy.Verify(config, body.Proof);
        if (decision == null) return Forbid();
        if (decision.Kind == "workflow")
        {
            if (approvals is not ApprovalWorkflowService service || !await service.OverrideAsync(decision))
                return Conflict();
        }
        else if (decision.Kind == "escrow")
        {
            var row = await db.EscrowSettlements.SingleOrDefaultAsync(e => e.EscrowId == decision.Item, ct);
            if (row == null || !SigningApprovalPolicy.Open(row)
                || (!string.IsNullOrEmpty(row.TreasurySignature) && !string.IsNullOrEmpty(row.LegalSignature))
                || SigningApprovalPolicy.EscrowRevision(row) != decision.Revision
                || (decision.Actor == SigningApprovalPolicy.Agent && !SigningApprovalPolicy.InBand(row.Amount, row.Currency)))
                return Conflict();
            if (decision.Actor != SigningApprovalPolicy.Agent
                && !SigningApprovalPolicy.HumanEscrowOverrideAllowed(config, row, decision.Actor))
                return Forbid();
            row.SignoffApproval = SigningApprovalPolicy.Store(row, decision);
            row.UpdatedAt = DateTime.UtcNow;
            try { await db.SaveChangesAsync(ct); }
            catch (DbUpdateConcurrencyException) { return Conflict(); }
            await audit.LogAsync("EscrowInternalApprovalRecorded", new
            {
                row.EscrowId, decision.Actor, decision.Reference, decision.Revision, decision.RecordedAt
            });
        }
        else return BadRequest();
        return Ok(new { approved = true, actor = decision.Actor, reference = decision.Reference });
    }
}
