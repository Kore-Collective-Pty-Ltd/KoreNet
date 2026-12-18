using System.Text.Json.Nodes;
using Microsoft.AspNetCore.Mvc;
using UniversalOnboarding.Module.Services;

namespace UniversalOnboarding.Module.Controllers;

/// <summary>
/// Beneficiary onboarding API (§22). Initiation, domain state actions,
/// sanctions screening results and tenant-scoped listing. Actor identity flows
/// via X-Kore-Actor header (fleet JWT terminates at ingress).
/// </summary>
[ApiController]
[Route("api/onboarding/beneficiary")]
public class BeneficiaryController : ControllerBase
{
    private readonly BeneficiaryService _svc;

    public BeneficiaryController(BeneficiaryService svc) => _svc = svc;

    private string Actor => Request.Headers["X-Kore-Actor"].FirstOrDefault() ?? "anonymous";

    public record InitiateBody(JsonObject Payload, string? ParentOnboardingId, string? EntryChannel);
    public record ActionBody(string Action);
    public record SanctionsBody(int Hits);

    /// <summary>POST /onboarding/beneficiary — validate, fingerprint, duplicate-check and initiate.</summary>
    [HttpPost]
    public async Task<IActionResult> Initiate([FromBody] InitiateBody body, CancellationToken ct)
    {
        try
        {
            var app = await _svc.InitiateAsync(
                body.Payload ?? new JsonObject(), Actor, body.ParentOnboardingId,
                body.EntryChannel ?? "tenant_admin", ct);
            return Created($"/api/onboarding/beneficiary/{app.OnboardingId}", new
            {
                applicationId = app.ApplicationId,
                onboardingId = app.OnboardingId,
                candidateTenantId = app.CandidateTenantId,
                koreId = app.KoreId,
                workflowId = app.WorkflowId,
                correlationId = app.CorrelationId,
                app.RiskTier,
                app.State
            });
        }
        catch (ArgumentException ex)
        {
            return BadRequest(new { errors = ex.Message });
        }
    }

    /// <summary>GET /onboarding/beneficiary — list beneficiaries, optionally by parent tenant/state.</summary>
    [HttpGet]
    public async Task<IActionResult> List([FromQuery] string? tenantId,
        [FromQuery] string? state, [FromQuery] int take = 100, CancellationToken ct = default)
        => Ok(await _svc.ListByTenantAsync(tenantId, state, take, ct));

    /// <summary>GET /onboarding/beneficiary/{id} — beneficiary application detail.</summary>
    [HttpGet("{id}")]
    public async Task<IActionResult> Get(string id, CancellationToken ct)
    {
        var app = await _svc.GetAsync(id, ct);
        return app is null ? NotFound() : Ok(app);
    }

    /// <summary>
    /// POST /onboarding/beneficiary/{id}/action — domain action:
    /// verify | approve | activate | restrict | suspend | block | archive.
    /// </summary>
    [HttpPost("{id}/action")]
    public async Task<IActionResult> Action(string id, [FromBody] ActionBody body, CancellationToken ct)
    {
        try
        {
            return Ok(await _svc.UpdateStateAsync(id, body.Action, Actor, ct));
        }
        catch (ArgumentException ex)
        {
            return BadRequest(new { errors = ex.Message });
        }
        catch (KeyNotFoundException)
        {
            return NotFound();
        }
        catch (InvalidOperationException ex)
        {
            return Conflict(new { errors = ex.Message });
        }
    }

    /// <summary>POST /onboarding/beneficiary/{id}/sanctions — record screening hit count, recompute risk.</summary>
    [HttpPost("{id}/sanctions")]
    public async Task<IActionResult> Sanctions(string id, [FromBody] SanctionsBody body, CancellationToken ct)
    {
        try
        {
            return Ok(await _svc.SanctionsScreenAsync(id, body.Hits, Actor, ct));
        }
        catch (KeyNotFoundException)
        {
            return NotFound();
        }
        catch (InvalidOperationException ex)
        {
            return Conflict(new { errors = ex.Message });
        }
    }
}
