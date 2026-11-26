using Microsoft.AspNetCore.Mvc;
using UniversalOnboarding.Module.Services;

namespace UniversalOnboarding.Module.Controllers;

/// <summary>
/// Command Centre read surface (§61). Aggregated, read-only feeds for the
/// SuperAdmin estate view and the Tenant Admin scoped view. No state changes
/// are served from this controller; the actor header is accepted for parity
/// with the rest of the module but is only used for observability upstream.
/// </summary>
[ApiController]
[Route("api/command-centre")]
public class CommandCentreController : ControllerBase
{
    private readonly CommandCentreService _svc;

    public CommandCentreController(CommandCentreService svc) => _svc = svc;

    /// <summary>GET /command-centre/superadmin — estate-wide aggregate summary.</summary>
    [HttpGet("superadmin")]
    public async Task<IActionResult> SuperAdmin(CancellationToken ct)
        => Ok(await _svc.SuperAdminSummaryAsync(ct));

    /// <summary>GET /command-centre/tenant/{tenantId} — tenant-scoped summary.</summary>
    [HttpGet("tenant/{tenantId}")]
    public async Task<IActionResult> Tenant(string tenantId, CancellationToken ct)
        => Ok(await _svc.TenantSummaryAsync(tenantId, ct));

    /// <summary>GET /command-centre/failures — FAILED | REMEDIATION | ROLLBACK_REQUIRED board.</summary>
    [HttpGet("failures")]
    public async Task<IActionResult> Failures(CancellationToken ct)
        => Ok(await _svc.FailingCasesAsync(ct));

    /// <summary>GET /command-centre/drift-board — open drift reports joined to applications.</summary>
    [HttpGet("drift-board")]
    public async Task<IActionResult> DriftBoard(CancellationToken ct)
        => Ok(await _svc.DriftBoardAsync(ct));
}
