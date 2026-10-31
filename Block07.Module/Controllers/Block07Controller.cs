using Block07.Module.Models;
using Block07.Module.Services;
using Fabric.Data.Data.Models;
using Microsoft.AspNetCore.Mvc;

namespace Block07.Module.Controllers;

[ApiController]
[Route("block07")]
[Produces("application/json")]
public sealed class Block07Controller : ControllerBase
{
    private readonly IExtinguishmentLedgerService _ledger;
    private readonly IBlock07AuditService _audit;
    private readonly ILogger<Block07Controller> _logger;

    public Block07Controller(
        IExtinguishmentLedgerService ledger,
        IBlock07AuditService audit,
        ILogger<Block07Controller> logger)
    {
        _ledger = ledger;
        _audit = audit;
        _logger = logger;
    }

    /// <summary>POST /block07/extinguish — Record a debt extinguishment.</summary>
    [HttpPost("extinguish")]
    [ProducesResponseType(typeof(ExtinguishmentRecord), 201)]
    [ProducesResponseType(400)]
    public async Task<IActionResult> Extinguish([FromBody] ExtinguishmentRequest request, CancellationToken ct)
    {
        if (!ModelState.IsValid) return BadRequest(ModelState);
        try
        {
            var record = await _ledger.ExtinguishAsync(request, ct);
            return CreatedAtAction(nameof(GetRecord), new { id = record.RecordId }, record);
        }
        catch (InvalidOperationException ex)
        {
            _logger.LogError(ex, "Extinguishment failed for obligation {ObligationId}", request.ObligationId);
            return BadRequest(new { error = "EXTINGUISHMENT_FAILED", message = ex.Message });
        }
    }

    /// <summary>GET /block07/record/{id} — Get extinguishment record.</summary>
    [HttpGet("record/{id}")]
    [ProducesResponseType(typeof(ExtinguishmentRecord), 200)]
    [ProducesResponseType(404)]
    public async Task<IActionResult> GetRecord(string id, CancellationToken ct)
    {
        var record = await _ledger.GetRecordAsync(id, ct);
        return record is null ? NotFound() : Ok(record);
    }

    /// <summary>GET /block07/obligation/{obligationId} — Get all extinguishment records for an obligation.</summary>
    [HttpGet("obligation/{obligationId}")]
    [ProducesResponseType(typeof(IReadOnlyList<ExtinguishmentRecord>), 200)]
    public async Task<IActionResult> GetByObligation(string obligationId, CancellationToken ct) =>
        Ok(await _ledger.GetByObligationAsync(obligationId, ct));

    /// <summary>GET /block07/audit — Generate audit summary of all extinguishments.</summary>
    [HttpGet("audit")]
    [ProducesResponseType(typeof(Block07AuditSummary), 200)]
    public async Task<IActionResult> GetAudit(CancellationToken ct) =>
        Ok(await _audit.GenerateAuditSummaryAsync(ct));

    /// <summary>GET /block07/records — Get all extinguishment records.</summary>
    [HttpGet("records")]
    [ProducesResponseType(typeof(IReadOnlyList<ExtinguishmentRecord>), 200)]
    public async Task<IActionResult> GetAllRecords(CancellationToken ct) =>
        Ok(await _audit.GetAllRecordsAsync(ct));

    /// <summary>GET /health</summary>
    [HttpGet("/health")]
    public IActionResult Health() => Ok(new { status = "healthy", service = "Block07" });
}
