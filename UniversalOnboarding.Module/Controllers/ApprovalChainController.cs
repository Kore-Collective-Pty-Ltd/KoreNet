using Microsoft.AspNetCore.Mvc;
using UniversalOnboarding.Module.Engines;
using UniversalOnboarding.Module.Services;

namespace UniversalOnboarding.Module.Controllers;

/// <summary>
/// Approval chain API (§33). Reusable chain definitions live on
/// policy.approval_chains; decisions are recorded against
/// onboarding.approvals (subject_ref = chain_key) and evaluated by the
/// ApprovalEngine in serial | parallel | threshold | quorum | delegated modes.
/// Actor identity flows via X-Kore-Actor header (fleet JWT terminates at
/// ingress); the actor is recorded as the approver and approverRole attests
/// the deciding role (fail-closed for delegated chains).
/// </summary>
[ApiController]
[Route("api")]
public class ApprovalChainController : ControllerBase
{
    private readonly ApprovalChainService _chains;

    public ApprovalChainController(ApprovalChainService chains) => _chains = chains;

    private string Actor => Request.Headers["X-Kore-Actor"].FirstOrDefault() ?? "anonymous";

    public record DefineChainBody(
        string ChainKey, string Subject, string Mode,
        List<ApprovalEngine.StageDef> Stages,
        int? ThresholdCount, int? QuorumPct,
        List<ApprovalEngine.DelegationRule>? DelegationRules,
        List<string>? AppliesToKinds, bool Active = true);

    public record DecideBody(
        string Stage, string? ApproverRole, string Decision,
        string? Reason, string? Subject);

    /// <summary>POST /approval-chains — define or redefine a chain (upserts on chain_key).</summary>
    [HttpPost("approval-chains")]
    public async Task<IActionResult> Define([FromBody] DefineChainBody body, CancellationToken ct)
    {
        try
        {
            var chain = await _chains.DefineChainAsync(
                body.ChainKey, body.Subject ?? "submission", body.Mode, body.Stages,
                body.ThresholdCount, body.QuorumPct, body.DelegationRules,
                body.AppliesToKinds, body.Active, Actor, ct);
            return Created($"/api/approval-chains/{chain.ChainKey}", chain);
        }
        catch (ArgumentException ex)
        {
            return BadRequest(new { errors = ex.Message });
        }
    }

    /// <summary>GET /approval-chains — list chain definitions (active only by default).</summary>
    [HttpGet("approval-chains")]
    public async Task<IActionResult> List(
        [FromQuery] bool activeOnly = true, CancellationToken ct = default)
        => Ok(await _chains.ListChainsAsync(activeOnly, ct));

    /// <summary>GET /approval-chains/{chainKey} — one chain definition.</summary>
    [HttpGet("approval-chains/{chainKey}")]
    public async Task<IActionResult> Get(string chainKey, CancellationToken ct)
    {
        var chain = await _chains.GetChainAsync(chainKey, ct);
        return chain is null ? NotFound() : Ok(chain);
    }

    /// <summary>POST /approval-chains/seed — insert built-in bank | sovereign | vendor chains (idempotent).</summary>
    [HttpPost("approval-chains/seed")]
    public async Task<IActionResult> Seed(CancellationToken ct)
        => Ok(new { seeded = await _chains.SeedDefaultsAsync(Actor, ct) });

    /// <summary>
    /// POST /onboarding/{id}/approval-chains/{chainKey}/decide — record one stage
    /// decision {stage, approverRole, decision, reason, subject?}. The caller's
    /// attested role defaults to the actor when omitted; delegated chains reject
    /// decisions made without valid in-window authority.
    /// </summary>
    [HttpPost("onboarding/{id}/approval-chains/{chainKey}/decide")]
    public async Task<IActionResult> Decide(string id, string chainKey,
        [FromBody] DecideBody body, CancellationToken ct)
    {
        try
        {
            return Ok(await _chains.DecideAsync(id, body.Subject ?? "submission", chainKey,
                body.Stage, Actor, body.ApproverRole ?? Actor, body.Decision,
                body.Reason, Actor, ct));
        }
        catch (ArgumentException ex)
        {
            return BadRequest(new { errors = ex.Message });
        }
        catch (KeyNotFoundException ex)
        {
            return NotFound(new { errors = ex.Message });
        }
        catch (InvalidOperationException ex)
        {
            return Conflict(new { errors = ex.Message });
        }
    }

    /// <summary>GET /onboarding/{id}/approval-chains/{chainKey} — stage-by-stage status for one chain.</summary>
    [HttpGet("onboarding/{id}/approval-chains/{chainKey}")]
    public async Task<IActionResult> Status(string id, string chainKey,
        [FromQuery] string? subject, CancellationToken ct)
    {
        try
        {
            return Ok(await _chains.ChainStatusAsync(id, subject ?? "submission", chainKey, ct));
        }
        catch (KeyNotFoundException ex)
        {
            return NotFound(new { errors = ex.Message });
        }
    }

    /// <summary>
    /// GET /onboarding/{id}/approval-chains — status of every active chain for the
    /// subject whose applies_to_kinds covers the application's kind.
    /// </summary>
    [HttpGet("onboarding/{id}/approval-chains")]
    public async Task<IActionResult> StatusAll(
        string id, [FromQuery] string? subject, CancellationToken ct)
    {
        try
        {
            return Ok(await _chains.ChainStatusAsync(id, subject ?? "submission", null, ct));
        }
        catch (KeyNotFoundException ex)
        {
            return NotFound(new { errors = ex.Message });
        }
    }
}
