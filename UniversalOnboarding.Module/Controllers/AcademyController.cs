using Microsoft.AspNetCore.Mvc;
using UniversalOnboarding.Module.Services;

namespace UniversalOnboarding.Module.Controllers;

/// <summary>
/// Kore Academy API (§50) — training assignment, exam progress, catalogue
/// administration, and the pre-activation blocking check.
/// Actor identity flows via X-Kore-Actor header.
/// </summary>
[ApiController]
[Route("api/training")]
public class AcademyController : ControllerBase
{
    private readonly AcademyService _svc;
    private readonly ILogger<AcademyController> _logger;

    public AcademyController(AcademyService svc, ILogger<AcademyController> logger)
    {
        _svc = svc; _logger = logger;
    }

    private string Actor => Request.Headers["X-Kore-Actor"].FirstOrDefault() ?? "anonymous";

    /// <summary>POST /training/assign/{onboardingId} — resolve curriculum and upsert assignments (idempotent).</summary>
    [HttpPost("assign/{onboardingId}")]
    public async Task<IActionResult> Assign(string onboardingId, CancellationToken ct)
        => Ok(await _svc.AssignForOnboardingAsync(onboardingId, Actor, ct));

    /// <summary>POST /training/assignments/{id}/progress — record state/score; COMPLETED requires score ≥ 70.</summary>
    [HttpPost("assignments/{id:guid}/progress")]
    public async Task<IActionResult> Progress(Guid id, [FromBody] ProgressBody body, CancellationToken ct)
        => Ok(await _svc.RecordProgressAsync(id, body.State, body.Score, Actor, ct));

    /// <summary>GET /training/check/{onboardingId} — pre-activation gate: complete + outstanding list.</summary>
    [HttpGet("check/{onboardingId}")]
    public async Task<IActionResult> Check(string onboardingId, CancellationToken ct)
        => Ok(await _svc.BlockingCheckAsync(onboardingId, ct));

    /// <summary>GET /training/catalog — course catalogue.</summary>
    [HttpGet("catalog")]
    public async Task<IActionResult> Catalog(CancellationToken ct)
        => Ok(await _svc.CatalogAsync(ct));

    /// <summary>POST /training/catalog/seed — upsert the curriculum catalogue (admin, idempotent).</summary>
    [HttpPost("catalog/seed")]
    public async Task<IActionResult> SeedCatalog(CancellationToken ct)
        => Ok(new { added = await _svc.SeedCatalogAsync(Actor, ct) });

    /// <summary>GET /training/assignments/{onboardingId} — assignments for a case.</summary>
    [HttpGet("assignments/{onboardingId}")]
    public async Task<IActionResult> Assignments(string onboardingId, CancellationToken ct)
        => Ok(await _svc.AssignmentsForAsync(onboardingId, ct));

    public record ProgressBody(string State, int? Score);
}
