using System.Text.Json.Nodes;
using Microsoft.AspNetCore.Mvc;
using UniversalOnboarding.Module.Services;

namespace UniversalOnboarding.Module.Controllers;

/// <summary>
/// Change management API (§40, §41): governed REQUEST CHANGE → POLICY → DSM
/// vNEXT → DIFF, plus rollback plan generation and execution. Actor identity
/// flows via X-Kore-Actor header.
/// </summary>
[ApiController]
public class ChangeManagementController : ControllerBase
{
    private readonly ChangeManagementService _svc;

    public ChangeManagementController(ChangeManagementService svc) => _svc = svc;

    private string Actor => Request.Headers["X-Kore-Actor"].FirstOrDefault() ?? "anonymous";

    /// <summary>POST /changes — request a governed change; runs the "change"
    /// policy phase, derives DSM vNext and records the diff (§40).</summary>
    [HttpPost("api/changes")]
    public async Task<IActionResult> RequestChange([FromBody] ChangeBody body, CancellationToken ct)
        => Ok(await _svc.RequestChangeAsync(body.OnboardingId, body.BaseDsmId,
            body.Patch ?? new JsonObject(), body.Ticket, body.Reason, body.Major, Actor, ct));

    /// <summary>GET /changes/{id} — one change request by id.</summary>
    [HttpGet("api/changes/{id:guid}")]
    public async Task<IActionResult> Get(Guid id, CancellationToken ct)
    {
        var change = await _svc.GetAsync(id, ct);
        return change is null ? NotFound() : Ok(change);
    }

    /// <summary>GET /changes?onboardingId= — change history for an onboarding.</summary>
    [HttpGet("api/changes")]
    public async Task<IActionResult> List([FromQuery] string onboardingId, CancellationToken ct)
        => Ok(await _svc.ListAsync(onboardingId, ct));

    /// <summary>POST /changes/refresh/{id} — re-derive request state from the
    /// linked DSM's lifecycle position (approval → apply → verify).</summary>
    [HttpPost("api/changes/refresh/{id:guid}")]
    public async Task<IActionResult> Refresh(Guid id, CancellationToken ct)
        => Ok(await _svc.RefreshStateAsync(id, Actor, ct));

    /// <summary>POST /dsm/plans/{planId}/rollback-plan — build the reversal
    /// prescription for an applied plan: reverse items, target DSM, MSSQL
    /// backup refs (§41).</summary>
    [HttpPost("api/dsm/plans/{planId:guid}/rollback-plan")]
    public async Task<IActionResult> GenerateRollbackPlan(Guid planId, CancellationToken ct)
        => Ok(await _svc.GenerateRollbackPlanAsync(planId, Actor, ct));

    /// <summary>POST /dsm/rollback/{rollbackPlanId}/execute — drive the DSM
    /// down the FSM rollback path (→ROLLBACK_REQUIRED→ROLLED_BACK); the plan
    /// and rollback plan land ROLLED_BACK (§41).</summary>
    [HttpPost("api/dsm/rollback/{rollbackPlanId:guid}/execute")]
    public async Task<IActionResult> ExecuteRollback(Guid rollbackPlanId, CancellationToken ct)
        => Ok(await _svc.ExecuteRollbackAsync(rollbackPlanId, Actor, ct));

    public record ChangeBody(
        string OnboardingId, Guid BaseDsmId, JsonObject? Patch,
        string Ticket, string Reason, bool Major);
}
