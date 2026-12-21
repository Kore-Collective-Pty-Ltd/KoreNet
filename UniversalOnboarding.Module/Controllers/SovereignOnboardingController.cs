using System.Text.Json.Nodes;
using Microsoft.AspNetCore.Mvc;
using UniversalOnboarding.Module.Services;

namespace UniversalOnboarding.Module.Controllers;

/// <summary>
/// Sovereign onboarding API (§16–§17): COUNTRY and KINGDOM roots auto-initiate
/// child applications for declared institutions — central banks, treasuries,
/// regulators, ministries, sovereign funds, royal houses, foundations and
/// projects — linked via parent_onboarding_id. Actor flows via X-Kore-Actor.
/// </summary>
[ApiController]
[Route("api/onboarding/sovereign")]
public class SovereignOnboardingController : ControllerBase
{
    private readonly SovereignOnboardingService _svc;
    private readonly ILogger<SovereignOnboardingController> _logger;

    public SovereignOnboardingController(
        SovereignOnboardingService svc, ILogger<SovereignOnboardingController> logger)
    {
        _svc = svc; _logger = logger;
    }

    private string Actor => Request.Headers["X-Kore-Actor"].FirstOrDefault() ?? "anonymous";

    public record InitiateBody(string Kind, JsonObject? Payload, string? EntryChannel);

    /// <summary>
    /// POST /api/onboarding/sovereign — initiate a COUNTRY or KINGDOM root and
    /// auto-create child applications for every declared institution slot.
    /// Fails closed on payload validation errors (400); missing recommended
    /// slots are advisory and returned with the result.
    /// </summary>
    [HttpPost]
    public async Task<IActionResult> Initiate([FromBody] InitiateBody body, CancellationToken ct)
    {
        try
        {
            var result = await _svc.InitiateAsync(
                body.Kind, body.Payload, Actor, body.EntryChannel ?? "admin", ct);
            var root = result.Root;
            return Created($"/api/onboarding/sovereign/{root.OnboardingId}/tree", new
            {
                applicationId = root.ApplicationId,
                onboardingId = root.OnboardingId,
                candidateTenantId = root.CandidateTenantId,
                koreId = root.KoreId,
                workflowId = root.WorkflowId,
                correlationId = root.CorrelationId,
                auditCorrelationId = root.CorrelationId,
                root.State,
                databaseTopologyHint = "dedicated",
                children = result.Children,
                missingRecommendedSlots = result.MissingRecommendedSlots
            });
        }
        catch (ArgumentException ex)
        {
            _logger.LogWarning("Sovereign initiation rejected: {Message}", ex.Message);
            return BadRequest(new { error = ex.Message });
        }
    }

    /// <summary>GET /api/onboarding/sovereign/{id}/tree — nested hierarchy from parent links.</summary>
    [HttpGet("{id}/tree")]
    public async Task<IActionResult> Tree(string id, CancellationToken ct)
    {
        try { return Ok(await _svc.TreeAsync(id, ct)); }
        catch (KeyNotFoundException) { return NotFound(); }
    }

    /// <summary>
    /// GET /api/onboarding/sovereign/{id}/summary — root, childrenBySlot and a
    /// completeness score (populated slots / declared slots for the kind).
    /// </summary>
    [HttpGet("{id}/summary")]
    public async Task<IActionResult> Summary(string id, CancellationToken ct)
    {
        try { return Ok(await _svc.SovereignSummaryAsync(id, ct)); }
        catch (KeyNotFoundException) { return NotFound(); }
    }
}
