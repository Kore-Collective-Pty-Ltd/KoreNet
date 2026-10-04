using Microsoft.AspNetCore.Mvc;
using UniversalOnboarding.Module.Services;

namespace UniversalOnboarding.Module.Controllers;

/// <summary>
/// Master Quantum Sovereign Global Audit read surface (§57) — composable
/// queries, per-correlation traces, tamper-evidence chain verification,
/// coverage reporting and merged per-onboarding trails. Read-only.
/// </summary>
[ApiController]
[Route("api/audit")]
public class AuditQueryController : ControllerBase
{
    private readonly AuditQueryService _svc;

    public AuditQueryController(AuditQueryService svc) => _svc = svc;

    /// <summary>
    /// GET /api/audit — filtered audit query. All filters optional and
    /// composable; results in append order, take bounded to 500.
    /// </summary>
    [HttpGet]
    public async Task<IActionResult> Query(
        [FromQuery] string? onboardingId,
        [FromQuery] string? tenantId,
        [FromQuery] string? correlationId,
        [FromQuery] string? actor,
        [FromQuery] string? action,
        [FromQuery] DateTime? from,
        [FromQuery] DateTime? to,
        [FromQuery] int take = 100,
        CancellationToken ct = default)
        => Ok(await _svc.QueryAsync(onboardingId, tenantId, correlationId,
            actor, action, from, to, take, ct));

    /// <summary>GET /api/audit/correlation/{id} — end-to-end trace of one request.</summary>
    [HttpGet("correlation/{id}")]
    public async Task<IActionResult> ForCorrelation(string id, CancellationToken ct)
        => Ok(await _svc.ForCorrelationAsync(id, ct));

    /// <summary>
    /// GET /api/audit/verify/{onboardingId} — replay the hash chain for one
    /// onboarding; reports the first broken event on tamper or deletion.
    /// </summary>
    [HttpGet("verify/{onboardingId}")]
    public async Task<IActionResult> Verify(string onboardingId, CancellationToken ct)
        => Ok(await _svc.VerifyChainAsync(onboardingId, ct));

    /// <summary>
    /// GET /api/audit/coverage — total events, top-30 action histogram and
    /// best-effort unaudited privileged state transitions.
    /// </summary>
    [HttpGet("coverage")]
    public async Task<IActionResult> Coverage(CancellationToken ct)
        => Ok(await _svc.CoverageAsync(ct));

    /// <summary>
    /// GET /api/audit/trail/{onboardingId} — merged timeline of state
    /// transitions, audit events, approvals and DSM lifecycle.
    /// </summary>
    [HttpGet("trail/{onboardingId}")]
    public async Task<IActionResult> Trail(string onboardingId, CancellationToken ct)
        => Ok(await _svc.TrailAsync(onboardingId, ct));
}
