using KoreNet.Shared.Teams.DTOs;
using KoreNet.Shared.Teams.Interfaces;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Teams.Integration.Module.Services;

namespace Teams.Integration.Module.Controllers;

/// <summary>
/// Universal Microsoft 365 approval engine façade. Called by the KoreNet API
/// (api.korenet.cloud) on behalf of fleet agents; never executes the approved
/// action itself — it only owns approval workflow state.
/// </summary>
[ApiController]
[Route("api/teams/m365-approvals")]
[Authorize(Policy = M365AgentServiceAuthentication.Policy)]
public class M365ApprovalsController(
    IM365ApprovalService approvalService,
    ITeamsClient teamsClient,
    IConfiguration configuration,
    ILogger<M365ApprovalsController> logger) : ControllerBase
{
    /// <summary>Creates an approval request and delivers actionable Teams cards.</summary>
    [HttpPost]
    public async Task<IActionResult> CreateAsync([FromBody] M365ApprovalRequestSpec spec, CancellationToken cancellationToken)
    {
        try
        {
            var request = await approvalService.CreateAsync(spec, cancellationToken);
            return Ok(request);
        }
        catch (ArgumentException error)
        {
            return BadRequest(new { error = error.Message });
        }
        catch (InvalidOperationException error)
        {
            return Conflict(new { error = error.Message });
        }
    }

    /// <summary>Gets a request by id or KAPR reference.</summary>
    [HttpGet("{idOrReference}")]
    public async Task<IActionResult> GetAsync(string idOrReference, CancellationToken cancellationToken)
    {
        var request = await approvalService.GetAsync(idOrReference, cancellationToken);
        return request is null ? NotFound(new { error = "Approval request not found" }) : Ok(request);
    }

    /// <summary>Lists pending requests.</summary>
    [HttpGet]
    public async Task<IActionResult> ListPendingAsync(
        [FromQuery] string? environment, CancellationToken cancellationToken)
        => Ok(await approvalService.ListPendingAsync(environment, cancellationToken));

    /// <summary>Delegates a listed approver's authority.</summary>
    [HttpPost("{idOrReference}/delegate")]
    public async Task<IActionResult> DelegateAsync(
        string idOrReference, [FromBody] M365DelegationRequest request, CancellationToken cancellationToken)
    {
        try
        {
            var actor = User.FindFirst("oid")?.Value ?? "agent:" + (User.FindFirst("agent_service")?.Value ?? "unknown");
            return Ok(await approvalService.DelegateAsync(idOrReference, request.ApproverAadId,
                request.DelegateAadId, request.DelegateDisplayName, actor, cancellationToken));
        }
        catch (ArgumentException error) { return BadRequest(new { error = error.Message }); }
        catch (InvalidOperationException error) { return Conflict(new { error = error.Message }); }
    }

    /// <summary>Revokes a pending request.</summary>
    [HttpPost("{idOrReference}/revoke")]
    public async Task<IActionResult> RevokeAsync(
        string idOrReference, [FromBody] M365RevokeRequest request, CancellationToken cancellationToken)
    {
        try
        {
            var actor = User.FindFirst("oid")?.Value ?? "agent:" + (User.FindFirst("agent_service")?.Value ?? "unknown");
            return Ok(await approvalService.RevokeAsync(idOrReference, actor,
                request.Reason ?? "Revoked", cancellationToken));
        }
        catch (ArgumentException error) { return BadRequest(new { error = error.Message }); }
        catch (InvalidOperationException error) { return Conflict(new { error = error.Message }); }
    }

    /// <summary>Cancels a pending request.</summary>
    [HttpPost("{idOrReference}/cancel")]
    public async Task<IActionResult> CancelAsync(
        string idOrReference, [FromBody] M365RevokeRequest request, CancellationToken cancellationToken)
    {
        try
        {
            var actor = User.FindFirst("oid")?.Value ?? "agent:" + (User.FindFirst("agent_service")?.Value ?? "unknown");
            return Ok(await approvalService.CancelAsync(idOrReference, actor,
                request.Reason ?? "Cancelled", cancellationToken));
        }
        catch (ArgumentException error) { return BadRequest(new { error = error.Message }); }
        catch (InvalidOperationException error) { return Conflict(new { error = error.Message }); }
    }

    /// <summary>Returns the hash-chained audit trail.</summary>
    [HttpGet("{idOrReference}/audit")]
    public async Task<IActionResult> GetAuditAsync(string idOrReference, CancellationToken cancellationToken)
    {
        try
        {
            var events = await approvalService.GetAuditAsync(idOrReference, cancellationToken);
            var valid = await approvalService.VerifyAuditChainAsync(idOrReference, cancellationToken);
            return Ok(new { chainValid = valid, events });
        }
        catch (InvalidOperationException error) { return NotFound(new { error = error.Message }); }
    }

    /// <summary>Expires pending requests past their deadline.</summary>
    [HttpPost("sweep-expired")]
    public async Task<IActionResult> SweepExpiredAsync(CancellationToken cancellationToken)
        => Ok(new { expired = await approvalService.SweepExpiredAsync(cancellationToken) });

    /// <summary>
    /// Delivers a caller-supplied Adaptive Card to a configured Teams channel.
    /// Used by the façade for postAdaptiveCard so the Copilot echo stub is gone.
    /// </summary>
    [HttpPost("deliver-card")]
    public async Task<IActionResult> DeliverCardAsync(
        [FromBody] M365DeliverCardRequest request, CancellationToken cancellationToken)
    {
        var teamId = string.IsNullOrWhiteSpace(request.TeamId)
            ? configuration["Teams:M365Approvals:TeamId"] : request.TeamId;
        var channelId = string.IsNullOrWhiteSpace(request.ChannelId)
            ? configuration["Teams:M365Approvals:ChannelId"] : request.ChannelId;
        if (string.IsNullOrWhiteSpace(teamId) || string.IsNullOrWhiteSpace(channelId))
            return StatusCode(503, new { error = "Teams delivery channel is not configured" });
        try
        {
            var post = await teamsClient.PostAdaptiveCardAsync(teamId, channelId,
                request.Card.GetRawText(), request.FallbackText ?? "KoreNet notification", cancellationToken);
            return post.Success
                ? Ok(new { delivered = true, messageId = post.MessageId, webUrl = post.WebUrl, teamId, channelId })
                : StatusCode(502, new { delivered = false, error = post.Error ?? "Teams card post failed" });
        }
        catch (Exception error) when (error is not OperationCanceledException)
        {
            logger.LogError("Adaptive card delivery failed; errorType={ErrorType}", error.GetType().Name);
            return StatusCode(502, new { delivered = false, error = "Teams card delivery failed" });
        }
    }
}

/// <summary>Delegation request payload.</summary>
public sealed class M365DelegationRequest
{
    public string ApproverAadId { get; set; } = string.Empty;
    public string DelegateAadId { get; set; } = string.Empty;
    public string DelegateDisplayName { get; set; } = string.Empty;
}

/// <summary>Revoke/cancel request payload.</summary>
public sealed class M365RevokeRequest
{
    public string? Reason { get; set; }
}

/// <summary>Generic adaptive card delivery payload.</summary>
public sealed class M365DeliverCardRequest
{
    public string? TeamId { get; set; }
    public string? ChannelId { get; set; }
    public required System.Text.Json.JsonElement Card { get; set; }
    public string? FallbackText { get; set; }
}
