using Microsoft.AspNetCore.Mvc;
using UniversalOnboarding.Module.Services;

namespace UniversalOnboarding.Module.Controllers;

/// <summary>
/// Impact analysis API (§27): read-only, enriched DSM diff impact reports —
/// mssql, data, security, compliance, training, infrastructure, cost,
/// downtime and dependency-closure dimensions per diff entry.
/// </summary>
[ApiController]
[Route("api")]
public class ImpactAnalysisController : ControllerBase
{
    private readonly ImpactAnalysisService _impact;

    public ImpactAnalysisController(ImpactAnalysisService impact) => _impact = impact;

    private string Actor => Request.Headers["X-Kore-Actor"].FirstOrDefault() ?? "anonymous";

    /// <summary>GET /dsm/diff/impact?from={guid}&amp;to={guid} — enriched diff impact (§27).</summary>
    [HttpGet("dsm/diff/impact")]
    public async Task<IActionResult> DiffImpact(
        [FromQuery] Guid from, [FromQuery] Guid to, CancellationToken ct)
        => Ok(await _impact.ImpactAsync(from, to, Actor, ct));

    /// <summary>GET /changes/{id}/impact — impact report for a change request's DSM pair (§40).</summary>
    [HttpGet("changes/{id:guid}/impact")]
    public async Task<IActionResult> ChangeImpact(Guid id, CancellationToken ct)
        => Ok(await _impact.ChangeImpactAsync(id, Actor, ct));
}
