using KorePraetor.Module.Models;
using KorePraetor.Module.Services;
using Common.Fabric.Security;
using Microsoft.AspNetCore.Mvc;

namespace KorePraetor.Module.Controllers;

[ApiController]
[Route("praetor")]
[Produces("application/json")]
public sealed class PraetorController : ControllerBase
{
    private readonly IPraetorService _praetor;
    private readonly ILogger<PraetorController> _logger;

    public PraetorController(IPraetorService praetor, ILogger<PraetorController> logger)
    {
        _praetor = praetor;
        _logger = logger;
    }

    /// <summary>
    /// POST /praetor/authority/envelope — Validate a LICK-signed authority envelope.
    /// Requires SovereignEnvelope header on financially material callers.
    /// </summary>
    [RequireWebhookSignature]
    [HttpPost("authority/envelope")]
    [ProducesResponseType(typeof(AuthorityEnvelope), 200)]
    [ProducesResponseType(400)]
    [ProducesResponseType(403)]
    public async Task<IActionResult> ValidateAuthorityEnvelope(
        [FromBody] AuthorityEnvelope envelope, CancellationToken ct)
    {
        try
        {
            var validated = await _praetor.ValidateAuthorityEnvelopeAsync(envelope, ct);
            return Ok(validated);
        }
        catch (InvalidOperationException ex)
        {
            _logger.LogWarning(ex, "Authority envelope validation failed.");
            return StatusCode(403, new { error = "AUTHORITY_ENVELOPE_REJECTED", message = ex.Message });
        }
    }

    /// <summary>
    /// POST /praetor/duress/signal — Signal a duress state transition.
    /// Requires a valid LICK-signed AuthorityEnvelope in the request body.
    /// </summary>
    [RequireWebhookSignature]
    [HttpPost("duress/signal")]
    [ProducesResponseType(typeof(PraetorStatus), 200)]
    [ProducesResponseType(400)]
    [ProducesResponseType(403)]
    public async Task<IActionResult> SignalDuress(
        [FromBody] DuressSignalRequest request, CancellationToken ct)
    {
        if (!ModelState.IsValid)
            return BadRequest(ModelState);

        try
        {
            var status = await _praetor.SignalDuressAsync(request, ct);
            return Ok(status);
        }
        catch (InvalidOperationException ex)
        {
            _logger.LogWarning(ex, "Duress signal rejected.");
            return StatusCode(403, new { error = "DURESS_TRANSITION_REJECTED", message = ex.Message });
        }
    }

    /// <summary>GET /praetor/status — Current Praetor status and duress state.</summary>
    [HttpGet("status")]
    [ProducesResponseType(typeof(PraetorStatus), 200)]
    public async Task<IActionResult> GetStatus(CancellationToken ct)
    {
        var status = await _praetor.GetStatusAsync(ct);
        return Ok(status);
    }

    /// <summary>GET /health — Liveness probe.</summary>
    [HttpGet("health")]
    public IActionResult Health() => Ok(new { status = "healthy", service = "KorePraetor" });
}
