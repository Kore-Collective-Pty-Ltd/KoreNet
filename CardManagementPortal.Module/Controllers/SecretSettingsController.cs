using Azure;
using CardManagementPortal.Module.Services;
using Common.Fabric.Audit;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace CardManagementPortal.Module.Controllers;

[ApiController]
[Authorize(Roles = "SuperAdmin")]
[Route("api/bff/settings/secrets")]
public sealed class SecretSettingsController : ControllerBase
{
    private readonly ISecretSettingsService _settings;
    private readonly IAuditTrail _auditTrail;
    private readonly ILogger<SecretSettingsController> _logger;

    public SecretSettingsController(
        ISecretSettingsService settings,
        IAuditTrail auditTrail,
        ILogger<SecretSettingsController> logger)
    {
        _settings = settings;
        _auditTrail = auditTrail;
        _logger = logger;
    }

    [HttpGet]
    public async Task<IActionResult> List([FromQuery] string? scope, CancellationToken cancellationToken)
    {
        try
        {
            return Ok(new
            {
                vault = "koreconfigsa",
                valuesReturned = false,
                scopes = new[] { "KCM1", "KCM2", "TRADING1", "TRADING2" },
                settings = await _settings.ListAsync(scope, cancellationToken),
            });
        }
        catch (ArgumentException exception)
        {
            return BadRequest(new { error = exception.Message });
        }
        catch (RequestFailedException exception)
        {
            var correlationId = ResolveCorrelationId();
            _logger.LogError(
                exception,
                "Secret metadata listing failed. CorrelationId={CorrelationId} Scope={Scope}",
                correlationId,
                scope);
            return StatusCode(503, new { error = "Secret metadata is unavailable.", correlationId });
        }
    }

    [HttpPut("{name}")]
    public async Task<IActionResult> Set(
        string name,
        [FromBody] SecretSettingUpdate request,
        CancellationToken cancellationToken)
    {
        var correlationId = ResolveCorrelationId();
        try
        {
            var result = await _settings.SetAsync(name, request, cancellationToken);
            await _auditTrail.LogSecurityEventAsync(
                "NODE_SECRET_ROTATED",
                User.Identity?.Name ?? "unknown",
                new { result.Name, result.Scope, result.UpdatedOn, correlationId });
            return Ok(new { setting = result, valueReturned = false, correlationId });
        }
        catch (ArgumentException exception)
        {
            return BadRequest(new { error = exception.Message, correlationId });
        }
        catch (RequestFailedException exception)
        {
            _logger.LogError(
                exception,
                "Secret rotation failed. CorrelationId={CorrelationId} Alias={Alias}",
                correlationId,
                name);
            return StatusCode(503, new { error = "Secret rotation failed.", correlationId });
        }
    }

    private string ResolveCorrelationId() =>
        Request.Headers["X-Correlation-ID"].FirstOrDefault()
        ?? HttpContext.TraceIdentifier;
}