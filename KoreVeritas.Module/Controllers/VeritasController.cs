using KoreVeritas.Module.Models;
using KoreVeritas.Module.Services;
using Common.Fabric.Security;
using Microsoft.AspNetCore.Mvc;

namespace KoreVeritas.Module.Controllers;

[ApiController]
[Route("veritas")]
[Produces("application/json")]
public sealed class VeritasController : ControllerBase
{
    private readonly IVeritasService _veritas;
    private readonly ILogger<VeritasController> _logger;

    public VeritasController(IVeritasService veritas, ILogger<VeritasController> logger)
    {
        _veritas = veritas;
        _logger = logger;
    }

    /// <summary>POST /veritas/proof/emit — Emit a Verifiable Narrative Object (VNO).</summary>
    [RequireWebhookSignature]
    [HttpPost("proof/emit")]
    [ProducesResponseType(typeof(VnoProof), 200)]
    [ProducesResponseType(400)]
    [ProducesResponseType(409)]
    public async Task<IActionResult> EmitProof([FromBody] EmitProofRequest request, CancellationToken ct)
    {
        if (!ModelState.IsValid) return BadRequest(ModelState);
        try
        {
            var proof = await _veritas.EmitProofAsync(request, ct);
            return Ok(proof);
        }
        catch (InvalidOperationException ex) when (ex.Message.Contains("OmniView drift"))
        {
            _logger.LogError(ex, "VNO emission blocked by OmniView drift.");
            return Conflict(new { error = "OMNIVIEW_DRIFT_ACTIVE", message = ex.Message });
        }
    }

    /// <summary>GET /veritas/proof/{id} — Retrieve a previously emitted VNO proof.</summary>
    [HttpGet("proof/{id}")]
    [ProducesResponseType(typeof(VnoProof), 200)]
    [ProducesResponseType(404)]
    public async Task<IActionResult> GetProof(string id, CancellationToken ct)
    {
        var proof = await _veritas.GetProofAsync(id, ct);
        return proof is null ? NotFound() : Ok(proof);
    }

    /// <summary>GET /health — Liveness probe.</summary>
    [HttpGet("health")]
    public IActionResult Health() => Ok(new { status = "healthy", service = "KoreVeritas" });
}
