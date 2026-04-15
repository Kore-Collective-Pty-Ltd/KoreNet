using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using SovereignEscrow.Module.Models;
using SovereignEscrow.Module.Services;

namespace SovereignEscrow.Module.Controllers;

/// <summary>
/// Production Sovereign Bank Escrow REST Controller — Version 7.7.7
/// </summary>
[ApiController]
[Route("api/v1/sovereign-escrow")]
[Authorize]
public class SovereignEscrowController : ControllerBase
{
    private readonly ISovereignEscrowService _escrowService;
    private readonly ILogger<SovereignEscrowController> _logger;

    public SovereignEscrowController(ISovereignEscrowService escrowService, ILogger<SovereignEscrowController> logger)
    {
        _escrowService = escrowService;
        _logger = logger;
    }

    [HttpPost("create")]
    public async Task<IActionResult> CreateEscrow([FromBody] CreateSovereignEscrowRequest request, CancellationToken ct)
    {
        var result = await _escrowService.CreateEscrowAsync(request, ct);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    [HttpPost("fund")]
    public async Task<IActionResult> FundEscrow([FromBody] FundSovereignEscrowRequest request, CancellationToken ct)
    {
        var result = await _escrowService.FundEscrowAsync(request, ct);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    [HttpPost("release")]
    public async Task<IActionResult> ReleaseEscrow([FromBody] ReleaseSovereignEscrowRequest request, CancellationToken ct)
    {
        var result = await _escrowService.ReleaseEscrowAsync(request, ct);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    [HttpPost("settle")]
    public async Task<IActionResult> SettleEscrow([FromBody] SettleSovereignEscrowRequest request, CancellationToken ct)
    {
        var result = await _escrowService.SettleEscrowAsync(request, ct);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    [HttpPost("{escrowId}/refund")]
    public async Task<IActionResult> RefundEscrow(string escrowId, [FromQuery] string refunderId, [FromQuery] string reason, [FromHeader(Name = "x-lick-sig")] string lickSignature, CancellationToken ct)
    {
        var result = await _escrowService.RefundEscrowAsync(escrowId, refunderId, reason, lickSignature, ct);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    [HttpPost("{escrowId}/cancel")]
    public async Task<IActionResult> CancelEscrow(string escrowId, [FromQuery] string cancellerId, [FromQuery] string reason, CancellationToken ct)
    {
        var result = await _escrowService.CancelEscrowAsync(escrowId, cancellerId, reason, ct);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    [HttpPost("{escrowId}/freeze")]
    public async Task<IActionResult> FreezeEscrow(string escrowId, [FromQuery] string authorityId, [FromQuery] string reason, CancellationToken ct)
    {
        var result = await _escrowService.FreezeEscrowAsync(escrowId, authorityId, reason, ct);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    [HttpGet("{escrowId}")]
    public async Task<IActionResult> GetEscrow(string escrowId, CancellationToken ct)
    {
        var result = await _escrowService.GetEscrowAsync(escrowId, ct);
        return result != null ? Ok(result) : NotFound();
    }

    [HttpGet("query")]
    public async Task<IActionResult> QueryEscrows([FromQuery] string? depositorId, [FromQuery] string? beneficiaryId, [FromQuery] string? state, [FromQuery] DateTime? from, [FromQuery] DateTime? to, [FromQuery] int limit = 100, CancellationToken ct = default)
    {
        var result = await _escrowService.QueryEscrowsAsync(depositorId, beneficiaryId, state, from, to, limit, ct);
        return Ok(result);
    }

    [HttpPost("{escrowId}/conditions")]
    public async Task<IActionResult> AddCondition(string escrowId, [FromBody] EscrowConditionRequest condition, CancellationToken ct)
    {
        var result = await _escrowService.AddConditionAsync(escrowId, condition, ct);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    [HttpPost("{escrowId}/conditions/{conditionId}/verify")]
    public async Task<IActionResult> VerifyCondition(string escrowId, string conditionId, [FromQuery] string verifierId, [FromQuery] string evidence, CancellationToken ct)
    {
        var result = await _escrowService.VerifyConditionAsync(escrowId, conditionId, verifierId, evidence, ct);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    [HttpGet("{escrowId}/conditions")]
    public async Task<IActionResult> GetConditions(string escrowId, CancellationToken ct)
    {
        var result = await _escrowService.GetConditionsAsync(escrowId, ct);
        return Ok(result);
    }

    [HttpPost("{escrowId}/signatures")]
    public async Task<IActionResult> AddSignature(string escrowId, [FromQuery] string signerId, [FromQuery] string signature, [FromQuery] string signatureType, [FromQuery] string action, CancellationToken ct)
    {
        var result = await _escrowService.AddSignatureAsync(escrowId, signerId, signature, signatureType, action, ct);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    [HttpGet("{escrowId}/signatures")]
    public async Task<IActionResult> GetSignatures(string escrowId, CancellationToken ct)
    {
        var result = await _escrowService.GetSignaturesAsync(escrowId, ct);
        return Ok(result);
    }

    [HttpPost("{escrowId}/disputes")]
    public async Task<IActionResult> RaiseDispute(string escrowId, [FromQuery] string disputerId, [FromQuery] string disputeType, [FromBody] string description, [FromQuery] string evidence, CancellationToken ct)
    {
        var result = await _escrowService.RaiseDisputeAsync(escrowId, disputerId, disputeType, description, evidence, ct);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    [HttpPost("disputes/{disputeId}/resolve")]
    public async Task<IActionResult> ResolveDispute(string disputeId, [FromQuery] string resolverId, [FromBody] string resolution, [FromQuery] decimal amountToDepositor, [FromQuery] decimal amountToBeneficiary, CancellationToken ct)
    {
        var result = await _escrowService.ResolveDisputeAsync(disputeId, resolverId, resolution, amountToDepositor, amountToBeneficiary, ct);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    [HttpPost("{escrowId}/anchor")]
    public async Task<IActionResult> AnchorEscrow(string escrowId, [FromQuery] string chain = "ethereum", CancellationToken ct = default)
    {
        var result = await _escrowService.AnchorEscrowAsync(escrowId, chain, ct);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    [HttpGet("{escrowId}/anchor/verify")]
    public async Task<IActionResult> VerifyAnchor(string escrowId, CancellationToken ct)
    {
        var result = await _escrowService.VerifyAnchorAsync(escrowId, ct);
        return result.Success ? Ok(result) : BadRequest(result);
    }

    [HttpGet("{escrowId}/settlement")]
    public async Task<IActionResult> GetSettlement(string escrowId, CancellationToken ct)
    {
        var result = await _escrowService.GetSettlementAsync(escrowId, ct);
        return result != null ? Ok(result) : NotFound();
    }

    [AllowAnonymous]
    [HttpGet("health")]
    public async Task<IActionResult> Health()
    {
        var healthy = await _escrowService.GetHealthAsync();
        return Ok(new { status = healthy ? "healthy" : "unhealthy", module = "SovereignEscrow", version = "7.7.7" });
    }
}
