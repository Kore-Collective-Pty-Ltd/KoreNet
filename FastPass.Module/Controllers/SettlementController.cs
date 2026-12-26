using FastPass.Module.Services;
using Microsoft.AspNetCore.Mvc;

namespace FastPass.Module.Controllers;

[ApiController]
[Route("api/v1/settlements")]
public sealed class SettlementController : ControllerBase
{
    private readonly ISettlementService _settlement;

    public SettlementController(ISettlementService settlement) => _settlement = settlement;

    [HttpGet("{instructionId:guid}")]
    public async Task<IActionResult> Get(Guid instructionId, CancellationToken ct)
    {
        var instruction = await _settlement.GetAsync(instructionId, ct);
        return instruction is null ? NotFound() : Ok(instruction);
    }

    [HttpGet("by-correlation/{correlationId:guid}")]
    public async Task<IActionResult> GetByCorrelation(Guid correlationId, CancellationToken ct)
    {
        var instruction = await _settlement.GetByCorrelationAsync(correlationId, ct);
        return instruction is null ? NotFound() : Ok(instruction);
    }

    [HttpPost("submit")]
    public async Task<IActionResult> Submit([FromBody] SubmitSettlementRequest req, CancellationToken ct)
    {
        if (!ModelState.IsValid) return BadRequest(ModelState);
        if (req.Amount <= 0) return BadRequest("Amount must be positive.");

        try
        {
            var instruction = await _settlement.SubmitAsync(
                req.DebtorSovereignId, req.CreditSovereignId,
                req.DebtorJurisdiction, req.CreditJurisdiction,
                req.Amount, req.Currency, req.Reference,
                req.RemittanceInfo, req.SettlementRail ?? "AUTO", ct);

            return CreatedAtAction(nameof(Get), new { instructionId = instruction.InstructionId }, instruction);
        }
        catch (TreatyAuthorizationException ex)
        {
            return StatusCode(StatusCodes.Status403Forbidden, new { Error = "NO_ACTIVE_TREATY", ex.Message });
        }
        catch (TreatyAuthorityUnavailableException ex)
        {
            return StatusCode(StatusCodes.Status503ServiceUnavailable, new { Error = "TREATY_AUTHORITY_UNAVAILABLE", ex.Message });
        }
        catch (ArgumentException ex)
        {
            return BadRequest(ex.Message);
        }
    }

    [HttpPost("{instructionId:guid}/advance")]
    public async Task<IActionResult> Advance(
        Guid instructionId,
        [FromBody] AdvanceRequest req,
        CancellationToken ct)
    {
        if (!ModelState.IsValid) return BadRequest(ModelState);

        try
        {
            await _settlement.AdvanceAsync(
                instructionId, req.ToState, req.TransitionEvent,
                req.RailUsed, req.ExternalRef, req.Detail, ct);
            return NoContent();
        }
        catch (KeyNotFoundException) { return NotFound(); }
        catch (InvalidOperationException ex) { return Conflict(ex.Message); }
    }

    [HttpPost("{instructionId:guid}/fail")]
    public async Task<IActionResult> Fail(
        Guid instructionId,
        [FromBody] FailRequest req,
        CancellationToken ct)
    {
        try
        {
            await _settlement.FailAsync(instructionId, req.Reason, req.TransitionEvent, ct);
            return NoContent();
        }
        catch (KeyNotFoundException) { return NotFound(); }
        catch (InvalidOperationException ex) { return Conflict(ex.Message); }
    }
}

public sealed record SubmitSettlementRequest
{
    public required string DebtorSovereignId { get; init; }
    public required string CreditSovereignId { get; init; }
    public required string DebtorJurisdiction { get; init; }
    public required string CreditJurisdiction { get; init; }
    public required decimal Amount { get; init; }
    public required string Currency { get; init; }
    public required string Reference { get; init; }
    public string? RemittanceInfo { get; init; }
    public string? SettlementRail { get; init; }
}

public sealed record AdvanceRequest
{
    public required string ToState { get; init; }
    public required string TransitionEvent { get; init; }
    public string? RailUsed { get; init; }
    public string? ExternalRef { get; init; }
    public string? Detail { get; init; }
}

public sealed record FailRequest
{
    public required string Reason { get; init; }
    public required string TransitionEvent { get; init; }
}
