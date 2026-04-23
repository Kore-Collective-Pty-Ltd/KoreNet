using KoreNet.VisibilityEngine.SA.Core.Enums;
using KoreNet.VisibilityEngine.SA.Core.Interfaces;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.VisibilityEngine.SA.Host.Controllers;

[ApiController]
[Route("api/visibility")]
public class VisibilityEngineSaController : ControllerBase
{
    private readonly IApoPipeline _pipeline;
    private readonly ILogger<VisibilityEngineSaController> _log;

    public VisibilityEngineSaController(IApoPipeline pipeline, ILogger<VisibilityEngineSaController> log)
    {
        _pipeline = pipeline;
        _log = log;
    }

    [HttpGet("status")]
    [AllowAnonymous]
    public IActionResult Status() => Ok(new
    {
        module  = "visibility-engine-sa",
        status  = "operational",
        version = "7.7.7",
        pipeline = new[] { "VISIBLE", "DEPENDABLE", "AVAILABLE", "SPENDABLE" },
        nodeDeskCrossingRequired = true
    });

    [HttpGet("info")]
    [Authorize]
    public IActionResult Info() => Ok(new
    {
        module = "visibility-engine-sa",
        description = "APO pipeline state engine for SARB RTGS + PASA universal settlement. Fail-closed.",
        rails  = new[] { "SARB_RTGS_SAMOS", "PASA_UNIVERSAL" }
    });

    public record RecordVisibilityDto(Guid TenantId, Guid TransactionId, string Uetr,
        SettlementRail Rail, decimal Amount, string Currency, string? NodeDeskId, string? Actor);

    [HttpPost("record")]
    [Authorize]
    public async Task<IActionResult> Record([FromBody] RecordVisibilityDto dto, CancellationToken ct)
    {
        try
        {
            var snap = await _pipeline.RecordVisibilityAsync(new RecordVisibilityRequest(
                dto.TenantId, dto.TransactionId, dto.Uetr, dto.Rail, dto.Amount, dto.Currency,
                dto.NodeDeskId, dto.Actor ?? User?.Identity?.Name ?? "system"), ct);
            return Ok(snap);
        }
        catch (ArgumentException ex) { return BadRequest(new { error = ex.Message }); }
        catch (Exception ex)
        {
            _log.LogError(ex, "record visibility error");
            return StatusCode(502, new { error = ex.Message, failClosed = true });
        }
    }

    public record AdvanceDto(ApoState TargetState, string? RailReference, string EvidenceJson, string? Actor);

    [HttpPost("{uetr}/advance")]
    [Authorize]
    public async Task<IActionResult> Advance(string uetr, [FromBody] AdvanceDto dto, CancellationToken ct)
    {
        try
        {
            var snap = await _pipeline.AdvanceAsync(new AdvanceVisibilityRequest(
                uetr, dto.TargetState, dto.RailReference, dto.EvidenceJson,
                dto.Actor ?? User?.Identity?.Name ?? "system"), ct);
            return Ok(snap);
        }
        catch (InvalidOperationException ex) { return Conflict(new { error = ex.Message, failClosed = true }); }
        catch (Exception ex) { return StatusCode(502, new { error = ex.Message, failClosed = true }); }
    }

    [HttpPost("{uetr}/verify-node-desk")]
    [Authorize]
    public async Task<IActionResult> VerifyNodeDesk(string uetr, CancellationToken ct)
    {
        try
        {
            var snap = await _pipeline.VerifyAndPromoteToSpendableAsync(uetr, ct);
            return Ok(snap);
        }
        catch (InvalidOperationException ex) { return Conflict(new { error = ex.Message, failClosed = true }); }
        catch (Exception ex)
        {
            _log.LogError(ex, "verify node desk error for UETR {uetr}", uetr);
            return StatusCode(502, new { error = ex.Message, failClosed = true });
        }
    }

    public record BlockDto(BlockerClassification Reason, string EvidenceJson, string? Actor);

    [HttpPost("{uetr}/block")]
    [Authorize]
    public async Task<IActionResult> Block(string uetr, [FromBody] BlockDto dto, CancellationToken ct)
    {
        try
        {
            var snap = await _pipeline.BlockAsync(uetr, dto.Reason, dto.EvidenceJson,
                dto.Actor ?? User?.Identity?.Name ?? "system", ct);
            return Ok(snap);
        }
        catch (Exception ex) { return StatusCode(502, new { error = ex.Message, failClosed = true }); }
    }

    [HttpGet("{uetr}")]
    [Authorize]
    public async Task<IActionResult> Get(string uetr, CancellationToken ct)
    {
        var snap = await _pipeline.GetAsync(uetr, ct);
        return snap is null ? NotFound(new { uetr, error = "not found" }) : Ok(snap);
    }

    [HttpGet("by-state/{state}")]
    [Authorize]
    public async Task<IActionResult> ListByState(ApoState state, [FromQuery] int limit = 200, CancellationToken ct = default)
        => Ok(await _pipeline.ListByStateAsync(state, Math.Min(limit, 1000), ct));
}
