using System.IO;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using KoreNow.Module.Services;
using Microsoft.AspNetCore.Mvc;

namespace KoreNow.Module.Controllers;

/// <summary>
/// v8 compliance surface — declared framework matrix plus a real screening
/// endpoint (LICK-gated) wired to the live compliance phases the settlement
/// engine invokes.
/// </summary>
[ApiController]
[Route("v8/compliance")]
public sealed class V8ComplianceController : ControllerBase
{
    private static readonly JsonSerializerOptions JsonOpts = new() { PropertyNameCaseInsensitive = true };

    private readonly IKoreNowSpecProvider _specs;
    private readonly IV8ComplianceService _compliance;
    private readonly LickRequestAuth _lickAuth;

    public V8ComplianceController(
        IKoreNowSpecProvider specs,
        IV8ComplianceService compliance,
        LickRequestAuth lickAuth)
    {
        _specs = specs;
        _compliance = compliance;
        _lickAuth = lickAuth;
    }

    /// <summary>Declared compliance framework matrix (ComplianceGodMode + dashboard frameworks).</summary>
    [HttpGet("matrix")]
    public IActionResult GetMatrix()
    {
        var godMode = _specs.GetSection("korenow/korenow-system.v8", "KoreNowSystem.ComplianceGodMode");
        var dashboard = _specs.GetSection("korenow/codex-dashboard.v8", "panels.complianceMatchMatrix");
        if (godMode == null) return V8Envelope.SpecUnavailable("korenow/korenow-system.v8");
        return Ok(V8Envelope.Ok(new
        {
            complianceGodMode = godMode,
            dashboardFrameworks = dashboard
        }, V8Envelope.SourceDeclared, "COMPLIANCE-MATRIX", Request));
    }

    /// <summary>
    /// Real compliance screen — runs the same live phases the settlement
    /// engine invokes (compliance/validate, sanctions-screening,
    /// aml-validation, kyc-verification). LICK-signed caller required.
    /// Fail-closed: unreachable phases report as failed, never passed.
    /// </summary>
    [HttpPost("screen")]
    public async Task<IActionResult> Screen(CancellationToken ct)
    {
        string rawBody;
        using (var reader = new StreamReader(Request.Body, Encoding.UTF8))
            rawBody = await reader.ReadToEndAsync();

        var auth = await _lickAuth.RequireAsync(Request, rawBody, "v8.compliance.screen");
        if (auth != null) return auth;

        V8ComplianceCheckRequest? request;
        try
        {
            request = JsonSerializer.Deserialize<V8ComplianceCheckRequest>(rawBody, JsonOpts);
        }
        catch (JsonException)
        {
            return BadRequest(new { error = "invalid JSON body" });
        }

        if (string.IsNullOrWhiteSpace(request?.Subject))
            return BadRequest(new { error = "subject is required" });

        var correlationId = request.CorrelationId
            ?? Request.Headers["X-Correlation-Id"].FirstOrDefault();

        var result = await _compliance.CheckAsync(request, correlationId, ct);
        return result.Passed
            ? Ok(V8Envelope.Ok(result, V8Envelope.SourceLive, "V8-COMPLIANCE-SCREEN", Request))
            : UnprocessableEntity(V8Envelope.Ok(result, V8Envelope.SourceLive, "V8-COMPLIANCE-SCREEN", Request));
    }
}
