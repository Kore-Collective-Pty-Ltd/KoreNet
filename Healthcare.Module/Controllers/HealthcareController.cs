using Microsoft.AspNetCore.Mvc;
using Healthcare.Module.Models;
using Healthcare.Module.Services;

namespace Healthcare.Module.Controllers;

[ApiController]
[Route("healthcare")]
[Produces("application/json")]
public sealed class HealthcareController : ControllerBase
{
    private readonly IHealthcareClaimService _claims;
    private readonly IHealthcareProviderService _providers;
    private readonly IPatientIdentityService _patients;
    private readonly ILogger<HealthcareController> _logger;

    public HealthcareController(
        IHealthcareClaimService claims,
        IHealthcareProviderService providers,
        IPatientIdentityService patients,
        ILogger<HealthcareController> logger)
    {
        _claims = claims;
        _providers = providers;
        _patients = patients;
        _logger = logger;
    }

    /// <summary>POST /healthcare/claim — Submit a healthcare claim.</summary>
    [HttpPost("claim")]
    [ProducesResponseType(typeof(HealthcareClaim), 202)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> SubmitClaim([FromBody] HealthcareClaim claim, CancellationToken ct)
    {
        if (!ModelState.IsValid) return BadRequest(ModelState);
        var result = await _claims.SubmitClaimAsync(claim, ct);
        return Accepted(result);
    }

    /// <summary>GET /healthcare/claim/{id} — Get a claim by ID.</summary>
    [HttpGet("claim/{id}")]
    [ProducesResponseType(typeof(HealthcareClaim), 200)]
    [ProducesResponseType(404)]
    public async Task<IActionResult> GetClaim(string id, CancellationToken ct)
    {
        var result = await _claims.GetClaimAsync(id, ct);
        return result is null ? NotFound() : Ok(result);
    }

    /// <summary>POST /healthcare/claim/{id}/process — Process/adjudicate a claim.</summary>
    [HttpPost("claim/{id}/process")]
    [ProducesResponseType(typeof(HealthcareClaim), 200)]
    [ProducesResponseType(404)]
    public async Task<IActionResult> ProcessClaim(string id, CancellationToken ct)
    {
        try { return Ok(await _claims.ProcessClaimAsync(id, ct)); }
        catch (KeyNotFoundException ex) { return NotFound(new { error = "CLAIM_NOT_FOUND", message = ex.Message }); }
    }

    /// <summary>GET /healthcare/claim/patient/{patientId} — Get claims for a patient.</summary>
    [HttpGet("claim/patient/{patientId}")]
    [ProducesResponseType(typeof(IReadOnlyList<HealthcareClaim>), 200)]
    public async Task<IActionResult> GetByPatient(string patientId, CancellationToken ct) =>
        Ok(await _claims.GetByPatientAsync(patientId, ct));

    /// <summary>POST /healthcare/provider — Register a healthcare provider.</summary>
    [HttpPost("provider")]
    [ProducesResponseType(typeof(HealthcareProvider), 201)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> RegisterProvider([FromBody] HealthcareProvider provider, CancellationToken ct)
    {
        if (!ModelState.IsValid) return BadRequest(ModelState);
        var result = await _providers.RegisterAsync(provider, ct);
        return CreatedAtAction(nameof(GetProvider), new { id = result.ProviderId }, result);
    }

    /// <summary>GET /healthcare/provider/{id} — Get provider by ID.</summary>
    [HttpGet("provider/{id}")]
    [ProducesResponseType(typeof(HealthcareProvider), 200)]
    [ProducesResponseType(404)]
    public async Task<IActionResult> GetProvider(string id, CancellationToken ct)
    {
        var result = await _providers.GetProviderAsync(id, ct);
        return result is null ? NotFound() : Ok(result);
    }

    /// <summary>POST /healthcare/provider/{id}/verify — Verify a provider.</summary>
    [HttpPost("provider/{id}/verify")]
    [ProducesResponseType(typeof(HealthcareProvider), 200)]
    [ProducesResponseType(404)]
    public async Task<IActionResult> VerifyProvider(string id, CancellationToken ct)
    {
        try { return Ok(await _providers.VerifyAsync(id, ct)); }
        catch (KeyNotFoundException ex) { return NotFound(new { error = "PROVIDER_NOT_FOUND", message = ex.Message }); }
    }

    /// <summary>POST /healthcare/patient/identity — Create a patient sovereign identity.</summary>
    [HttpPost("patient/identity")]
    [ProducesResponseType(typeof(PatientIdentity), 201)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> CreatePatientIdentity([FromBody] PatientIdentity identity, CancellationToken ct)
    {
        if (!ModelState.IsValid) return BadRequest(ModelState);
        var result = await _patients.CreateIdentityAsync(identity, ct);
        return CreatedAtAction(nameof(GetPatientIdentity), new { id = result.PatientId }, result);
    }

    /// <summary>GET /healthcare/patient/identity/{id} — Get patient sovereign identity.</summary>
    [HttpGet("patient/identity/{id}")]
    [ProducesResponseType(typeof(PatientIdentity), 200)]
    [ProducesResponseType(404)]
    public async Task<IActionResult> GetPatientIdentity(string id, CancellationToken ct)
    {
        var result = await _patients.GetIdentityAsync(id, ct);
        return result is null ? NotFound() : Ok(result);
    }

    /// <summary>GET /health</summary>
    [HttpGet("/health")]
    public IActionResult Health() => Ok(new { status = "healthy", service = "Healthcare" });
}
