using EternalGateway.Module.Models;
using EternalGateway.Module.Services;
using Microsoft.AspNetCore.Mvc;

namespace EternalGateway.Module.Controllers;

[ApiController]
[Route("api/v1/treaties")]
public sealed class TreatyController : ControllerBase
{
    private readonly ITreatyRegistryService _registry;

    public TreatyController(ITreatyRegistryService registry) => _registry = registry;

    [HttpGet("{treatyId:guid}")]
    public async Task<IActionResult> Get(Guid treatyId, CancellationToken ct)
    {
        var treaty = await _registry.GetAsync(treatyId, ct);
        return treaty is null ? NotFound() : Ok(treaty);
    }

    [HttpGet("active")]
    public async Task<IActionResult> GetActive(
        [FromQuery] string sovereignId,
        [FromQuery] string scope,
        CancellationToken ct)
    {
        if (string.IsNullOrWhiteSpace(sovereignId) || string.IsNullOrWhiteSpace(scope))
            return BadRequest("sovereignId and scope are required.");

        var treaties = await _registry.GetActiveTreatiesAsync(sovereignId, scope, ct);
        return Ok(treaties);
    }

    [HttpGet("authorized")]
    public async Task<IActionResult> IsAuthorized(
        [FromQuery] string sovereignA,
        [FromQuery] string sovereignB,
        [FromQuery] string scope,
        CancellationToken ct)
    {
        if (string.IsNullOrWhiteSpace(sovereignA) ||
            string.IsNullOrWhiteSpace(sovereignB) ||
            string.IsNullOrWhiteSpace(scope))
            return BadRequest("sovereignA, sovereignB, and scope are required.");

        var authorized = await _registry.IsAuthorizedAsync(sovereignA, sovereignB, scope, ct);
        return Ok(new { Authorized = authorized, SovereignA = sovereignA, SovereignB = sovereignB, Scope = scope });
    }

    [HttpPost("register")]
    public async Task<IActionResult> Register([FromBody] RegisterTreatyRequest req, CancellationToken ct)
    {
        if (!ModelState.IsValid) return BadRequest(ModelState);

        var treaty = await _registry.RegisterAsync(
            req.TreatyName,
            req.ParticipantASovereignId, req.ParticipantAJurisdiction, req.ParticipantAConstitutionHash,
            req.ParticipantBSovereignId, req.ParticipantBJurisdiction, req.ParticipantBConstitutionHash,
            req.PermittedScopes, req.ExpiresAt, req.WithdrawalNoticeDays, ct);

        return CreatedAtAction(nameof(Get), new { treatyId = treaty.TreatyId }, treaty);
    }

    [HttpPost("{treatyId:guid}/suspend")]
    public async Task<IActionResult> Suspend(Guid treatyId, [FromBody] ReasonRequest req, CancellationToken ct)
    {
        try
        {
            await _registry.SuspendAsync(treatyId, req.Reason, ct);
            return NoContent();
        }
        catch (KeyNotFoundException) { return NotFound(); }
    }

    [HttpPost("{treatyId:guid}/withdraw")]
    public async Task<IActionResult> Withdraw(Guid treatyId, [FromBody] ReasonRequest req, CancellationToken ct)
    {
        try
        {
            await _registry.WithdrawAsync(treatyId, req.Reason, ct);
            return NoContent();
        }
        catch (KeyNotFoundException) { return NotFound(); }
    }
}

public sealed record RegisterTreatyRequest
{
    public required string TreatyName { get; init; }
    public required string ParticipantASovereignId { get; init; }
    public required string ParticipantAJurisdiction { get; init; }
    public required string ParticipantAConstitutionHash { get; init; }
    public required string ParticipantBSovereignId { get; init; }
    public required string ParticipantBJurisdiction { get; init; }
    public required string ParticipantBConstitutionHash { get; init; }
    public required string PermittedScopes { get; init; }
    public DateTimeOffset? ExpiresAt { get; init; }
    public int WithdrawalNoticeDays { get; init; } = 90;
}

public sealed record ReasonRequest
{
    public required string Reason { get; init; }
}
