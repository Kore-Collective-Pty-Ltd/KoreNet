using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Mvc.ModelBinding;
using UniversalOnboarding.Module.Services;

namespace UniversalOnboarding.Module.Controllers;

/// <summary>
/// Safe Decommissioning API (§44, §53). Governed offboard pipeline:
/// REQUEST OFFBOARD → IMPACT ANALYSIS → RETENTION CHECK → REGULATORY CHECK →
/// MSSQL BACKUP → APPROVAL → REVOKE ACCESS → DEACTIVATE → ARCHIVE → DECOMMISSION.
/// Actor identity flows via X-Kore-Actor header (fleet JWT terminates at ingress).
/// </summary>
[ApiController]
[Route("api/offboard")]
public class DecommissioningController : ControllerBase
{
    private readonly DecommissioningService _svc;

    public DecommissioningController(DecommissioningService svc) => _svc = svc;

    private string Actor => Request.Headers["X-Kore-Actor"].FirstOrDefault() ?? "anonymous";

    /// <summary>POST /offboard/{onboardingId} — request offboard; runs impact analysis inline (§44).</summary>
    [HttpPost("{onboardingId}")]
    public async Task<IActionResult> RequestOffboard(
        string onboardingId, [FromBody] RequestBody body, CancellationToken ct)
    {
        var @case = await _svc.RequestAsync(onboardingId, body.Reason, Actor, body.BackupRef, ct);
        return Created($"/api/offboard/{@case.CaseId}", @case);
    }

    /// <summary>
    /// POST /offboard/{caseId}/advance — drive the next stage
    /// (RETENTION_CHECK → REGULATORY_CHECK → BACKUP_COMPLETE → AWAITING_APPROVAL).
    /// The backup stage requires a backupRef unless one was registered at request time.
    /// </summary>
    [HttpPost("{caseId:guid}/advance")]
    public async Task<IActionResult> Advance(
        Guid caseId, [FromBody(EmptyBodyBehavior = EmptyBodyBehavior.Allow)] AdvanceBody? body, CancellationToken ct)
        => Ok(await _svc.AdvanceAsync(caseId, Actor, body?.BackupRef, ct));

    /// <summary>
    /// POST /offboard/{caseId}/approve — APPROVED runs the full teardown
    /// (revoke → deactivate → archive → decommission); REJECTED closes the case.
    /// </summary>
    [HttpPost("{caseId:guid}/approve")]
    public async Task<IActionResult> Approve(
        Guid caseId, [FromBody] ApproveBody body, CancellationToken ct)
        => Ok(await _svc.ApproveAsync(caseId, Actor, body.Decision, body.Reason, ct));

    /// <summary>GET /offboard/{id} — case detail (also accepts an onboarding/tenant id → latest case).</summary>
    [HttpGet("{id}")]
    public async Task<IActionResult> Get(string id, CancellationToken ct)
    {
        if (Guid.TryParse(id, out var caseId))
        {
            var @case = await _svc.GetAsync(caseId, ct);
            return @case is null ? NotFound() : Ok(@case);
        }
        var latest = (await _svc.ListAsync(onboardingId: id, take: 1, ct: ct)).FirstOrDefault();
        return latest is null ? NotFound() : Ok(latest);
    }

    /// <summary>GET /offboard — list cases (filter by onboardingId / state).</summary>
    [HttpGet]
    public async Task<IActionResult> List(
        [FromQuery] string? onboardingId, [FromQuery] string? state,
        [FromQuery] int take = 100, CancellationToken ct = default)
        => Ok(await _svc.ListAsync(onboardingId, state, take, ct));

    public record RequestBody(string Reason, string? BackupRef);
    public record AdvanceBody(string? BackupRef);
    public record ApproveBody(string Decision, string? Reason);
}
