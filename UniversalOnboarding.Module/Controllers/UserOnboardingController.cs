using System.Text.Json;
using System.Text.Json.Nodes;
using Microsoft.AspNetCore.Mvc;
using UniversalOnboarding.Module.Engines;
using UniversalOnboarding.Module.Services;

namespace UniversalOnboarding.Module.Controllers;

/// <summary>
/// User onboarding API (§21) — employee | administrator | officer | director |
/// contractor | authorised_representative | customer. Flows through the
/// universal engine as Kind=USER with a per-application user profile.
/// Actor identity flows via X-Kore-Actor header.
/// </summary>
[ApiController]
[Route("api/onboarding/user")]
public class UserOnboardingController : ControllerBase
{
    private readonly UserOnboardingService _svc;
    private readonly ILogger<UserOnboardingController> _logger;

    public UserOnboardingController(UserOnboardingService svc, ILogger<UserOnboardingController> logger)
    {
        _svc = svc; _logger = logger;
    }

    private string Actor => Request.Headers["X-Kore-Actor"].FirstOrDefault() ?? "anonymous";

    /// <summary>
    /// POST /onboarding/user — initiate user onboarding.
    /// Payload: { userType, displayName, upn, koreIdRef?, roles[], groups[],
    /// mfaRequired?, passkeyEnrolled?, signingAuthority?, approvalAuthority?,
    /// transactionLimitMinor?, currency?, privilegedAccess?, autoAssignTraining?,
    /// identityVerification?, entryChannel?, jurisdiction?, idempotencyKey? }.
    /// </summary>
    [HttpPost]
    public async Task<IActionResult> Initiate([FromBody] JsonObject payload, CancellationToken ct)
    {
        var (app, profile) = await _svc.InitiateAsync(payload, Actor, ct: ct);
        return Created($"/api/onboarding/user/{app.OnboardingId}/profile", new
        {
            app.ApplicationId,
            app.OnboardingId,
            app.CandidateTenantId,
            app.KoreId,
            app.WorkflowId,
            app.CorrelationId,
            app.State,
            app.RiskTier,
            profile.ProfileId,
            profile.UserType,
            profile.MfaRequired,
            profile.PrivilegedAccess,
            profile.TrainingAssigned,
            sodConflicts = JsonNode.Parse(profile.SodConflictsJson)
        });
    }

    /// <summary>
    /// PUT /onboarding/user/{id}/roles — replace the role set and re-evaluate
    /// segregation of duties. Body: { roles[], approvedBy?, privilegedAccess? }.
    /// Privileged escalation is refused without approvedBy.
    /// </summary>
    [HttpPut("{id}/roles")]
    public async Task<IActionResult> UpdateRoles(string id, [FromBody] JsonObject body, CancellationToken ct)
    {
        var profile = await _svc.UpdateRolesAsync(id, body, Actor, ct);
        return Ok(new
        {
            profile.OnboardingId,
            profile.ProfileId,
            roles = JsonNode.Parse(profile.RolesJson),
            sodConflicts = JsonNode.Parse(profile.SodConflictsJson),
            profile.PrivilegedAccess,
            profile.MfaRequired,
            profile.UpdatedAt
        });
    }

    /// <summary>GET /onboarding/user/{id}/profile — user profile for an onboarding application.</summary>
    [HttpGet("{id}/profile")]
    public async Task<IActionResult> Profile(string id, CancellationToken ct)
    {
        var profile = await _svc.ProfileAsync(id, ct);
        return profile is null ? NotFound() : Ok(profile);
    }

    /// <summary>GET /onboarding/user?type= — list user profiles, optionally filtered by user type.</summary>
    [HttpGet]
    public async Task<IActionResult> List([FromQuery] string? type,
        [FromQuery] int take = 100, CancellationToken ct = default)
    {
        if (type is not null && !UserAccessEngine.IsValidUserType(type))
            return BadRequest(new { error = $"Unknown user type '{type}'." });
        return Ok(await _svc.ListAsync(type, take, ct));
    }
}
