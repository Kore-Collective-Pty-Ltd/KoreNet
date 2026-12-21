using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using USA.Module.Services;

namespace USA.Module.Controllers;

[ApiController]
[Route("api/v1/usa")]
[Authorize]
public class USAController : ControllerBase
{
    private readonly IUSAService _service;
    private readonly ILogger<USAController> _logger;

    public USAController(IUSAService service, ILogger<USAController> logger)
    {
        _service = service;
        _logger = logger;
    }

    [HttpPost("directives/issue")]
    public async Task<IActionResult> IssueSovereignDirectiveAsync([FromBody] SovereignDirectiveRequest request)
    {
        var result = await _service.IssueSovereignDirectiveAsync(request);
        return Ok(result);
    }

    [HttpPost("policies/{policyId}/enforce")]
    public async Task<IActionResult> EnforcePolicyAsync([FromRoute] string policyId, string? targetModule = null, string? lickSignature = null)
    {
        var result = await _service.EnforcePolicyAsync(policyId, targetModule, lickSignature);
        return Ok(result);
    }

    [HttpPost("authority/grant")]
    public async Task<IActionResult> GrantAuthorityAsync(string? entityId = null, string? authorityLevel = null, string? grantedBy = null, string? lickSignature = null)
    {
        var result = await _service.GrantAuthorityAsync(entityId, authorityLevel, grantedBy, lickSignature);
        return Ok(result);
    }

    [HttpPost("authority/revoke")]
    public async Task<IActionResult> RevokeAuthorityAsync(string? entityId = null, string? reason = null, string? revokedBy = null, string? lickSignature = null)
    {
        var result = await _service.RevokeAuthorityAsync(entityId, reason, revokedBy, lickSignature);
        return Ok(result);
    }

    [HttpPost("escalate")]
    public async Task<IActionResult> EscalateToSovereignAsync(string? incidentId = null, string? escalationType = null, string? escalatedBy = null)
    {
        var result = await _service.EscalateToSovereignAsync(incidentId, escalationType, escalatedBy);
        return Ok(result);
    }

    [HttpGet("compliance/audit")]
    public async Task<IActionResult> RunComplianceAuditAsync(string? scope = null)
    {
        var result = await _service.RunComplianceAuditAsync(scope);
        return Ok(result);
    }

    [HttpPost("assets/freeze")]
    public async Task<IActionResult> FreezeSovereignAssetsAsync(string? entityId = null, string? reason = null, string? authorityId = null, string? lickSignature = null)
    {
        var result = await _service.FreezeSovereignAssetsAsync(entityId, reason, authorityId, lickSignature);
        return Ok(result);
    }

    [HttpPost("assets/unfreeze")]
    public async Task<IActionResult> UnfreezeSovereignAssetsAsync(string? entityId = null, string? authorityId = null, string? lickSignature = null)
    {
        var result = await _service.UnfreezeSovereignAssetsAsync(entityId, authorityId, lickSignature);
        return Ok(result);
    }

    [HttpGet("directives/active")]
    public async Task<IActionResult> GetActiveDirectivesAsync()
    {
        var result = await _service.GetActiveDirectivesAsync();
        return Ok(result);
    }

    [HttpPost("integration/validate")]
    public async Task<IActionResult> ValidateCrossLevelIntegrationAsync(string? sourceLevel = null, string? targetLevel = null)
    {
        var result = await _service.ValidateCrossLevelIntegrationAsync(sourceLevel, targetLevel);
        return Ok(result);
    }

    [HttpGet("dashboard")]
    public async Task<IActionResult> GetSovereignDashboardAsync()
    {
        var result = await _service.GetSovereignDashboardAsync();
        return Ok(result);
    }

    [HttpGet("health")]
    [AllowAnonymous]
    public async Task<IActionResult> GetHealthAsync()
    {
        var healthy = await _service.GetHealthAsync();
        return healthy ? Ok(new { status = "healthy", version = "7.7.7" }) : StatusCode(503);
    }
}