using System.Text.Json.Nodes;
using Microsoft.AspNetCore.Mvc;
using UniversalOnboarding.Module.Services;

namespace UniversalOnboarding.Module.Controllers;

/// <summary>
/// Universal Onboarding API (§53). One engine serves all eight kinds and every
/// entry channel — public portal, invitation, CRM, admin, superadmin, bulk.
/// Actor identity flows via X-Kore-Actor header (fleet JWT terminates at ingress).
/// </summary>
[ApiController]
[Route("api/onboarding")]
public class OnboardingController : ControllerBase
{
    private readonly OnboardingService _svc;
    private readonly ILogger<OnboardingController> _logger;

    public OnboardingController(OnboardingService svc, ILogger<OnboardingController> logger)
    {
        _svc = svc; _logger = logger;
    }

    private string Actor => Request.Headers["X-Kore-Actor"].FirstOrDefault() ?? "anonymous";

    public record InitiateBody(
        string Kind, string? Subtype, string EntityName, string? Jurisdiction,
        string? EntryChannel, string? TemplateKey, JsonObject? Payload,
        string? ParentOnboardingId, string? IdempotencyKey);

    /// <summary>POST /onboarding — initiate any of the eight flows; returns all generated IDs (§6).</summary>
    [HttpPost]
    public async Task<IActionResult> Initiate([FromBody] InitiateBody body, CancellationToken ct)
    {
        var app = await _svc.InitiateAsync(new OnboardingService.InitiateRequest(
            body.Kind, body.Subtype, body.EntityName, body.Jurisdiction,
            body.EntryChannel ?? "admin", body.TemplateKey, body.Payload,
            body.ParentOnboardingId, body.IdempotencyKey, Actor), ct);
        return Created($"/api/onboarding/{app.OnboardingId}", new
        {
            applicationId = app.ApplicationId,
            onboardingId = app.OnboardingId,
            candidateTenantId = app.CandidateTenantId,
            koreId = app.KoreId,
            workflowId = app.WorkflowId,
            correlationId = app.CorrelationId,
            auditCorrelationId = app.CorrelationId,
            app.State
        });
    }

    /// <summary>GET /onboarding — list applications (SuperAdmin command-centre feed, §61).</summary>
    [HttpGet]
    public async Task<IActionResult> List([FromQuery] string? kind, [FromQuery] string? state,
        [FromQuery] int take = 100, CancellationToken ct = default)
        => Ok(await _svc.ListAsync(kind, state, take, ct));

    /// <summary>GET /onboarding/{id} — application detail (accepts onboardingId or tenantId).</summary>
    [HttpGet("{id}")]
    public async Task<IActionResult> Get(string id, CancellationToken ct)
    {
        var app = await _svc.GetAsync(id, ct);
        return app is null ? NotFound() : Ok(app);
    }

    /// <summary>PATCH /onboarding/{id} — update draft payload.</summary>
    [HttpPatch("{id}")]
    public async Task<IActionResult> Patch(string id, [FromBody] JsonObject patch, CancellationToken ct)
        => Ok(await _svc.PatchAsync(id, patch, Actor, ct));

    /// <summary>POST /onboarding/{id}/submit — DRAFT → SUBMITTED → VERIFYING.</summary>
    [HttpPost("{id}/submit")]
    public async Task<IActionResult> Submit(string id, CancellationToken ct)
        => Ok(await _svc.SubmitAsync(id, Actor, ct));

    /// <summary>POST /onboarding/{id}/approve — record an approval-chain stage decision (§33).</summary>
    [HttpPost("{id}/approve")]
    public async Task<IActionResult> Approve(string id,
        [FromBody] ApproveBody body, CancellationToken ct)
        => Ok(await _svc.ApproveAsync(id, body.Stage, Actor, body.Decision, body.Reason, ct));

    /// <summary>POST /onboarding/{id}/reject.</summary>
    [HttpPost("{id}/reject")]
    public async Task<IActionResult> Reject(string id, [FromBody] RejectBody body, CancellationToken ct)
        => Ok(await _svc.RejectAsync(id, Actor, body.Reason, ct));

    /// <summary>POST /onboarding/{id}/template — template selection → capability → module resolution.</summary>
    [HttpPost("{id}/template")]
    public async Task<IActionResult> SelectTemplate(string id, [FromBody] TemplateBody body, CancellationToken ct)
    {
        var (app, resolution) = await _svc.SelectTemplateAsync(id, body.TemplateKey, Actor, ct);
        return Ok(new
        {
            app.OnboardingId, app.SelectedTemplateKey,
            capabilities = System.Text.Json.JsonSerializer.Deserialize<List<string>>(app.CapabilitiesJson),
            modules = resolution.OrderedModules.Select(m => m.ModuleKey),
            resolution.ImplicitDependencies, resolution.EnrichmentQueue
        });
    }

    /// <summary>GET /onboarding/recommend — discovery wizard (§14).</summary>
    [HttpGet("recommend")]
    public async Task<IActionResult> Recommend([FromQuery] string kind,
        [FromQuery] string? subtype, [FromQuery] string? jurisdiction, CancellationToken ct)
        => Ok(await _svc.RecommendTemplatesAsync(kind, subtype, jurisdiction, ct));

    /// <summary>POST /onboarding/{id}/blueprint — generate the human-readable Blueprint (§23).</summary>
    [HttpPost("{id}/blueprint")]
    public async Task<IActionResult> Blueprint(string id, CancellationToken ct)
        => Ok(await _svc.GenerateBlueprintAsync(id, Actor, ct));

    /// <summary>GET /onboarding/{id}/history — state transition trail.</summary>
    [HttpGet("{id}/history")]
    public async Task<IActionResult> History(string id, CancellationToken ct)
        => Ok(await _svc.HistoryAsync(id, ct));

    /// <summary>POST /onboarding/{id}/advance — move review pipeline forward.</summary>
    [HttpPost("{id}/advance")]
    public async Task<IActionResult> Advance(string id, CancellationToken ct)
        => Ok(await _svc.AdvanceReviewAsync(id, Actor, ct));

    public record ApproveBody(string Stage, string Decision, string? Reason);
    public record RejectBody(string Reason);
    public record TemplateBody(string TemplateKey);
}
