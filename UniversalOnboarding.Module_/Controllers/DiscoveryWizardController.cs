using System.Text.Json.Nodes;
using Microsoft.AspNetCore.Mvc;
using UniversalOnboarding.Module.Services;

namespace UniversalOnboarding.Module.Controllers;

/// <summary>
/// Discovery wizard API (§14): question schema, four modes (Accept | Customise |
/// Advanced | Minimal), side-by-side template comparison, clone-existing and
/// import-configuration initiation. Actor flows via X-Kore-Actor.
/// </summary>
[ApiController]
[Route("api/discovery")]
public class DiscoveryWizardController : ControllerBase
{
    private readonly DiscoveryWizardService _svc;
    private readonly ILogger<DiscoveryWizardController> _logger;

    public DiscoveryWizardController(
        DiscoveryWizardService svc, ILogger<DiscoveryWizardController> logger)
    {
        _svc = svc; _logger = logger;
    }

    private string Actor => Request.Headers["X-Kore-Actor"].FirstOrDefault() ?? "anonymous";

    /// <summary>GET /api/discovery/questions — the §14 question schema, optionally scoped by kind.</summary>
    [HttpGet("questions")]
    public IActionResult Questions([FromQuery] string? kind)
        => Ok(_svc.QuestionsFor(kind));

    public record AnswersBody(JsonObject Answers);

    /// <summary>POST /api/discovery/accept — Accept mode: ranked candidates + recommendation.</summary>
    [HttpPost("accept")]
    public async Task<IActionResult> Accept([FromBody] AnswersBody body, CancellationToken ct)
    {
        try { return Ok(await _svc.DiscoverAsync(body.Answers, Actor, ct)); }
        catch (InvalidOperationException ex)
        {
            _logger.LogWarning("Discovery accept failed: {Message}", ex.Message);
            return UnprocessableEntity(new { error = ex.Message });
        }
    }

    /// <summary>POST /api/discovery/customise — Customise mode: result + customisation hooks.</summary>
    [HttpPost("customise")]
    public async Task<IActionResult> Customise([FromBody] AnswersBody body, CancellationToken ct)
    {
        try { return Ok(await _svc.CustomiseAsync(body.Answers, Actor, ct)); }
        catch (InvalidOperationException ex)
        {
            _logger.LogWarning("Discovery customise failed: {Message}", ex.Message);
            return UnprocessableEntity(new { error = ex.Message });
        }
    }

    /// <summary>POST /api/discovery/advanced — Advanced mode: full ranked field + hooks + questions.</summary>
    [HttpPost("advanced")]
    public async Task<IActionResult> Advanced([FromBody] AnswersBody body, CancellationToken ct)
    {
        try { return Ok(await _svc.AdvancedAsync(body.Answers, Actor, ct)); }
        catch (InvalidOperationException ex)
        {
            _logger.LogWarning("Discovery advanced failed: {Message}", ex.Message);
            return UnprocessableEntity(new { error = ex.Message });
        }
    }

    /// <summary>POST /api/discovery/minimal — Minimal mode: fewest-capability matching template.</summary>
    [HttpPost("minimal")]
    public async Task<IActionResult> Minimal([FromBody] AnswersBody body, CancellationToken ct)
    {
        try { return Ok(await _svc.MinimalAsync(body.Answers, Actor, ct)); }
        catch (InvalidOperationException ex)
        {
            _logger.LogWarning("Discovery minimal failed: {Message}", ex.Message);
            return UnprocessableEntity(new { error = ex.Message });
        }
    }

    public record CompareBody(List<string> TemplateKeys);

    /// <summary>POST /api/discovery/compare — side-by-side columns + field diff flags.</summary>
    [HttpPost("compare")]
    public async Task<IActionResult> Compare([FromBody] CompareBody body, CancellationToken ct)
    {
        try { return Ok(await _svc.CompareAsync(body.TemplateKeys, Actor, ct)); }
        catch (ArgumentException ex) { return BadRequest(new { error = ex.Message }); }
        catch (KeyNotFoundException ex) { return NotFound(new { error = ex.Message }); }
    }

    public record CloneBody(string SourceOnboardingId, string EntityName);

    /// <summary>POST /api/discovery/clone — CloneExisting mode: copy an onboarding into a new application.</summary>
    [HttpPost("clone")]
    public async Task<IActionResult> Clone([FromBody] CloneBody body, CancellationToken ct)
    {
        try
        {
            var app = await _svc.CloneAsync(body.SourceOnboardingId, body.EntityName, Actor, ct);
            return Created($"/api/onboarding/{app.OnboardingId}", app);
        }
        catch (KeyNotFoundException ex) { return NotFound(new { error = ex.Message }); }
        catch (InvalidOperationException ex)
        {
            _logger.LogWarning("Discovery clone failed: {Message}", ex.Message);
            return UnprocessableEntity(new { error = ex.Message });
        }
    }

    public record ImportBody(JsonObject Config);

    /// <summary>POST /api/discovery/import — ImportConfiguration mode: validated pre-configured onboarding.</summary>
    [HttpPost("import")]
    public async Task<IActionResult> Import([FromBody] ImportBody body, CancellationToken ct)
    {
        try
        {
            var app = await _svc.ImportAsync(body.Config, Actor, ct);
            return Created($"/api/onboarding/{app.OnboardingId}", app);
        }
        catch (ArgumentException ex) { return BadRequest(new { error = ex.Message }); }
        catch (KeyNotFoundException ex) { return NotFound(new { error = ex.Message }); }
        catch (InvalidOperationException ex)
        {
            _logger.LogWarning("Discovery import failed: {Message}", ex.Message);
            return UnprocessableEntity(new { error = ex.Message });
        }
    }

    /// <summary>GET /api/discovery/hooks — the customisation hook surface for Customise/Advanced modes.</summary>
    [HttpGet("hooks")]
    public async Task<IActionResult> Hooks(CancellationToken ct)
        => Ok(await _svc.CustomisationHooksAsync(ct));
}
