using System.Text.Json.Nodes;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Mvc.ModelBinding;
using UniversalOnboarding.Module.Services;

namespace UniversalOnboarding.Module.Controllers;

/// <summary>
/// Template certification + upgrade API (§38–§39).
/// Actor identity flows via X-Kore-Actor header (fleet JWT terminates at ingress).
/// </summary>
[ApiController]
[Route("api")]
public class TemplateCertificationController : ControllerBase
{
    private readonly TemplateCertificationService _svc;

    public TemplateCertificationController(TemplateCertificationService svc) => _svc = svc;

    private string Actor => Request.Headers["X-Kore-Actor"].FirstOrDefault() ?? "anonymous";

    /// <summary>POST /templates/{key}/certify — run the §38 check matrix.
    /// Body (optional): { "publishOnCertify": true }.
    /// 200 on CERTIFIED/PUBLISHED; 422 with the check matrix on failure.</summary>
    [HttpPost("templates/{key}/certify")]
    public async Task<IActionResult> Certify(string key,
        [FromBody(EmptyBodyBehavior = EmptyBodyBehavior.Allow)] JsonObject? payload,
        CancellationToken ct)
    {
        var outcome = await _svc.CertifyAsync(key, Actor, payload, ct);
        return outcome.Passed ? Ok(outcome) : UnprocessableEntity(outcome);
    }

    /// <summary>GET /templates/{key}/certification-runs — run history, newest first.</summary>
    [HttpGet("templates/{key}/certification-runs")]
    public async Task<IActionResult> Runs(string key, CancellationToken ct)
        => Ok(await _svc.RunsAsync(key, ct));

    /// <summary>POST /templates/{key}/deprecate — PUBLISHED → DEPRECATED (FSM-guarded).</summary>
    [HttpPost("templates/{key}/deprecate")]
    public async Task<IActionResult> Deprecate(string key, CancellationToken ct)
        => Ok(await _svc.DeprecateAsync(key, Actor, ct));

    /// <summary>POST /templates/{key}/retire — DEPRECATED → RETIRED (FSM-guarded).</summary>
    [HttpPost("templates/{key}/retire")]
    public async Task<IActionResult> Retire(string key, CancellationToken ct)
        => Ok(await _svc.RetireAsync(key, Actor, ct));

    /// <summary>GET /onboarding/{id}/upgrade-preview/{newTemplateKey} — §39 impact report.</summary>
    [HttpGet("onboarding/{id}/upgrade-preview/{newTemplateKey}")]
    public async Task<IActionResult> UpgradePreview(string id, string newTemplateKey, CancellationToken ct)
        => Ok(await _svc.UpgradePreviewAsync(id, newTemplateKey, Actor, ct));
}
