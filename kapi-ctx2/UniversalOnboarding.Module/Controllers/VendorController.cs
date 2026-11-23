using System.Text.Json.Nodes;
using Microsoft.AspNetCore.Mvc;
using UniversalOnboarding.Module.Services;

namespace UniversalOnboarding.Module.Controllers;

/// <summary>
/// Vendor onboarding API (§19). Initiation is open to public_portal
/// self-service AND internal channels (tenant_admin / crm / admin /
/// superadmin …). Actor identity flows via the X-Kore-Actor header.
/// </summary>
[ApiController]
[Route("api/onboarding/vendor")]
public class VendorController : ControllerBase
{
    private readonly VendorService _svc;

    public VendorController(VendorService svc) => _svc = svc;

    private string Actor => Request.Headers["X-Kore-Actor"].FirstOrDefault() ?? "anonymous";

    public record InitiateBody(
        JsonObject Payload, string? EntryChannel,
        string? ParentOnboardingId, string? IdempotencyKey);

    public record ReviewBody(string ReviewType, string Outcome, string? Notes);

    /// <summary>POST api/onboarding/vendor — validate, classify tier, initiate a VENDOR case.</summary>
    [HttpPost]
    public async Task<IActionResult> Initiate([FromBody] InitiateBody body, CancellationToken ct)
    {
        if (body.Payload is null)
            return BadRequest(new { error = "payload is required" });
        try
        {
            var app = await _svc.InitiateAsync(body.Payload, Actor,
                body.EntryChannel ?? "public_portal",
                body.ParentOnboardingId, body.IdempotencyKey, ct);
            var payload = JsonNode.Parse(app.PayloadJson) as JsonObject;
            return Created($"/api/onboarding/vendor/{app.OnboardingId}", new
            {
                applicationId = app.ApplicationId,
                onboardingId = app.OnboardingId,
                candidateTenantId = app.CandidateTenantId,
                koreId = app.KoreId,
                workflowId = app.WorkflowId,
                correlationId = app.CorrelationId,
                app.State,
                vendorTier = app.Subtype,
                app.RiskTier,
                requiredReviews = payload?["requiredReviews"],
                completenessScore = payload?["completenessScore"]
            });
        }
        catch (ArgumentException ex)
        {
            return BadRequest(new { error = ex.Message });
        }
    }

    /// <summary>POST api/onboarding/vendor/{id}/review — record a review outcome (pass|fail|conditional).</summary>
    [HttpPost("{id}/review")]
    public async Task<IActionResult> RecordReview(string id, [FromBody] ReviewBody body, CancellationToken ct)
    {
        try
        {
            return Ok(await _svc.RecordReviewAsync(id, body.ReviewType, body.Outcome, Actor, body.Notes, ct));
        }
        catch (KeyNotFoundException)
        {
            return NotFound();
        }
        catch (ArgumentException ex)
        {
            return BadRequest(new { error = ex.Message });
        }
        catch (InvalidOperationException ex)
        {
            return Conflict(new { error = ex.Message });
        }
    }

    /// <summary>GET api/onboarding/vendor/{id}/reviews — required/completed/missing/allPassed.</summary>
    [HttpGet("{id}/reviews")]
    public async Task<IActionResult> ReviewsStatus(string id, CancellationToken ct)
    {
        try
        {
            return Ok(await _svc.ReviewsStatusAsync(id, ct));
        }
        catch (KeyNotFoundException)
        {
            return NotFound();
        }
        catch (InvalidOperationException ex)
        {
            return Conflict(new { error = ex.Message });
        }
    }

    /// <summary>GET api/onboarding/vendor/{id} — vendor application detail.</summary>
    [HttpGet("{id}")]
    public async Task<IActionResult> Get(string id, CancellationToken ct)
    {
        var app = await _svc.GetAsync(id, ct);
        return app is null ? NotFound() : Ok(app);
    }

    /// <summary>GET api/onboarding/vendor?tier= — list vendor applications by tier.</summary>
    [HttpGet]
    public async Task<IActionResult> List([FromQuery] string? tier,
        [FromQuery] int take = 100, CancellationToken ct = default)
        => Ok(await _svc.ListAsync(tier, take, ct));
}
