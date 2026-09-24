using System.Security.Claims;
using System.Text.Json;
using KoreNet.Shared.Teams.Interfaces;
using KoreNet.Teams.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Teams.Integration.Module.Services;

namespace Teams.Integration.Module.Controllers;

public sealed record R1ReviewRequest(Guid CaseId, Guid CorrelationId, JsonElement Parameters);

[ApiController]
[Route("api/teams/r1-approvals")]
[Authorize(Policy = TeamsApprovalAuthentication.Policy)]
public sealed class R1ApprovalController(IApprovalService approvals, ICaseService cases,
    IAuditWriter audit, IProactiveMessagingService publisher, IRbacEvaluator rbac) : ControllerBase
{
    private string Actor => User.FindFirst("oid")?.Value ?? "";
    private string DisplayName => User.FindFirst("name")?.Value ?? User.FindFirst(ClaimTypes.Name)?.Value ?? Actor;

    [HttpPost]
    public async Task<IActionResult> Create([FromBody] R1ReviewRequest request, CancellationToken cancellationToken)
    {
        if (!await Authorized("request-r1-activation", request.CorrelationId)) return Forbid();
        var caseDto = await cases.GetCaseAsync(request.CaseId, cancellationToken);
        if (caseDto is null) return NotFound();
        try
        {
            var approval = await approvals.CreateR1ActivationApprovalAsync(request.CaseId, Actor, DisplayName,
                request.CorrelationId, request.Parameters, cancellationToken);
            return Ok(approval);
        }
        catch (ArgumentException)
        {
            await audit.WriteRbacActionAsync(Actor, DisplayName, "VALID_R1_REVIEW", false, "r1-approvals/create", request.CorrelationId);
            return BadRequest(new { error = "Invalid R1 review parameters; contents withheld" });
        }
        catch (InvalidOperationException)
        {
            await audit.WriteRbacActionAsync(Actor, DisplayName, "UNCHANGED_R1_REVIEW", false, "r1-approvals/create", request.CorrelationId);
            return Conflict(new { error = "Review conflicts with persisted state" });
        }
    }

    [HttpPost("{approvalId:guid}/publish")]
    public async Task<IActionResult> Publish(Guid approvalId, CancellationToken cancellationToken)
    {
        var approval = await approvals.GetApprovalAsync(approvalId, cancellationToken);
        if (approval is null || approval.ActionName != R1ActivationBinding.ActionName) return NotFound();
        if (!await Authorized("publish-r1-review", approval.CorrelationId)) return Forbid();
        if (approval.Status != 0) return Conflict(new { error = "Only pending reviews may be published" });
        var caseDto = await cases.GetCaseAsync(approval.CaseId, cancellationToken);
        if (caseDto is null) return NotFound();
        var result = await publisher.SendApprovalRequestAsync(caseDto, approval, cancellationToken);
        return result.Success ? Ok(result) : StatusCode(502, new { error = "Review delivery failed or unverified", approval.CorrelationId });
    }

    [HttpPost("{approvalId:guid}/handoff")]
    public async Task<IActionResult> Handoff(Guid approvalId, [FromBody] JsonElement parameters, CancellationToken cancellationToken)
    {
        var approval = await approvals.GetApprovalAsync(approvalId, cancellationToken);
        if (approval is null) return NotFound();
        if (!await Authorized("inspect-r1-handoff", approval.CorrelationId)) return Forbid();
        R1ActivationReview review;
        try { review = R1ActivationBinding.Validate(parameters); }
        catch (ArgumentException)
        {
            await audit.WriteRbacActionAsync(Actor, DisplayName, "VALID_R1_REVIEW", false, "r1-approvals/handoff", approval.CorrelationId);
            return BadRequest(new { error = "Invalid R1 handoff parameters; contents withheld" });
        }
        if (approval.Status != 1 || approval.ExpiresAt <= DateTime.UtcNow
            || approval.ActionName != R1ActivationBinding.ActionName
            || approval.ActionHash != R1ActivationBinding.ComputeActionHash(approval.CaseId, approval.CorrelationId, review))
            return Conflict(new { error = "An unexpired approved review matching the exact parameters is required" });
        await audit.WriteCaseActionAsync(approval.CaseId, Actor, DisplayName, "REVIEWER", "R1_HANDOFF_VERIFIED",
            new { approvalId, review.ParametersSha256, executionPerformed = false }, approval.CorrelationId, true);
        return Ok(new { approvalId, approval.CorrelationId, review.RunbookId, review.ParametersSha256,
            confirmationPhrase = $"CONFIRM RUNBOOK EXECUTION: {review.RunbookId}",
            requiresFreshSignedEnvelope = true, requiresPnrPreflight = true, executionPerformed = false });
    }

    private async Task<bool> Authorized(string action, Guid correlationId)
    {
        if (correlationId == Guid.Empty || !Guid.TryParse(Actor, out var actorId) || actorId == Guid.Empty) return false;
        var groups = User.FindAll("groups").Select(claim => claim.Value).ToArray();
        var treasury = await rbac.EvaluateAsync(Actor, groups, "APPROVER_TREASURY", action);
        var allowed = treasury.IsAuthorized || (await rbac.EvaluateAsync(Actor, groups, "APPROVER_COMPLIANCE", action)).IsAuthorized;
        await audit.WriteRbacActionAsync(Actor, DisplayName, "R1_REVIEWER", allowed, action, correlationId);
        return allowed;
    }
}