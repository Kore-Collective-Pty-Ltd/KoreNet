using KoreNet.Compliance.SA.Application.Services;
using KoreNet.Compliance.SA.Core.Entities;
using KoreNet.Compliance.SA.Core.Enums;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;

namespace KoreNet.Compliance.SA.Host.Controllers;

[ApiController]
[Route("api/[controller]")]
public class ComplianceSaController : ControllerBase
{
    private readonly IComplianceClassificationService _complianceService;
    private readonly ILogger<ComplianceSaController> _logger;

    public ComplianceSaController(IComplianceClassificationService complianceService, ILogger<ComplianceSaController> logger)
    {
        _complianceService = complianceService;
        _logger = logger;
    }

    /// <summary>
    /// Returns the service health status for the Compliance SA module.
    /// </summary>
    /// <returns>A module health summary.</returns>
    [HttpGet("status")]
    [AllowAnonymous]
    [ProducesResponseType(StatusCodes.Status200OK)]
    public IActionResult Status() => Ok(new { module = "compliance-sa", status = "operational", version = "7.7.7" });

    /// <summary>
    /// Returns descriptive metadata for the Compliance SA module.
    /// </summary>
    /// <returns>A module capability summary.</returns>
    [HttpGet("info")]
    [Authorize]
    [ProducesResponseType(StatusCodes.Status200OK)]
    [ProducesResponseType(StatusCodes.Status401Unauthorized)]
    public IActionResult Info() => Ok(new { module = "compliance-sa", description = "ComplianceSa service for KoreNet sovereign orchestration", rails = new[] { "SARB_RTGS", "PASA" } });

    /// <summary>
    /// Classifies a new compliance hold and optionally records its lawful-basis evidence.
    /// </summary>
    /// <param name="request">The hold classification payload.</param>
    /// <param name="ct">The cancellation token.</param>
    /// <returns>The persisted hold and any linked lawful-basis record.</returns>
    [HttpPost("holds/classify")]
    [Authorize]
    [ProducesResponseType(StatusCodes.Status200OK)]
    [ProducesResponseType(StatusCodes.Status400BadRequest)]
    [ProducesResponseType(StatusCodes.Status401Unauthorized)]
    [ProducesResponseType(StatusCodes.Status502BadGateway)]
    public async Task<IActionResult> ClassifyHold([FromBody] ClassifyHoldRequest request, CancellationToken ct)
    {
        try
        {
            var actor = request.Actor ?? User.Identity?.Name ?? "system";
            var flag = await _complianceService.ClassifyHoldAsync(
                request.TenantId,
                request.TransactionId,
                request.AccountHash,
                request.FlagType,
                request.Source,
                request.LawfulBasis,
                request.Owner,
                request.SlaMinutes,
                request.EvidenceJson ?? "{}",
                actor,
                ct);

            var basis = await _complianceService.GetBasisAsync(flag.Id, ct);
            return Ok(ToHoldResponse(flag, basis));
        }
        catch (ArgumentException ex)
        {
            return BadRequest(new { error = ex.Message });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error classifying compliance hold for transaction {TransactionId}", request.TransactionId);
            return StatusCode(StatusCodes.Status502BadGateway, new { error = ex.Message, failClosed = true });
        }
    }

    /// <summary>
    /// Searches compliance holds by optional type and status filters.
    /// </summary>
    /// <param name="flagType">Optional hold type filter.</param>
    /// <param name="status">Optional hold status filter.</param>
    /// <param name="limit">Maximum number of results to return.</param>
    /// <param name="ct">The cancellation token.</param>
    /// <returns>A filtered hold list and total count.</returns>
    [HttpGet("holds/search")]
    [Authorize]
    [ProducesResponseType(StatusCodes.Status200OK)]
    [ProducesResponseType(StatusCodes.Status401Unauthorized)]
    public async Task<IActionResult> SearchHolds(
        [FromQuery] ComplianceFlagType? flagType,
        [FromQuery] ComplianceFlagStatus? status,
        [FromQuery] int limit = 50,
        CancellationToken ct = default)
    {
        limit = Math.Clamp(limit, 1, 500);
        var results = await _complianceService.SearchHoldsAsync(flagType, status, limit, ct);
        return Ok(new { items = results.Select(ToHoldSummaryResponse), total = results.Count });
    }

    /// <summary>
    /// Gets a compliance hold by its unique identifier.
    /// </summary>
    /// <param name="id">The hold identifier.</param>
    /// <param name="ct">The cancellation token.</param>
    /// <returns>The hold and any linked lawful-basis record.</returns>
    [HttpGet("holds/{id:guid}")]
    [Authorize]
    [ProducesResponseType(StatusCodes.Status200OK)]
    [ProducesResponseType(StatusCodes.Status401Unauthorized)]
    [ProducesResponseType(StatusCodes.Status404NotFound)]
    public async Task<IActionResult> GetHold(Guid id, CancellationToken ct)
    {
        var flag = await _complianceService.GetHoldAsync(id, ct);
        if (flag is null)
        {
            return NotFound(new { id, error = "not found" });
        }

        var basis = await _complianceService.GetBasisAsync(flag.Id, ct);
        return Ok(ToHoldResponse(flag, basis));
    }

    /// <summary>
    /// Gets the active compliance hold for a transaction, if one exists.
    /// </summary>
    /// <param name="transactionId">The transaction identifier.</param>
    /// <param name="ct">The cancellation token.</param>
    /// <returns>The active hold and any linked lawful-basis record.</returns>
    [HttpGet("holds/by-transaction/{transactionId:guid}/active")]
    [Authorize]
    [ProducesResponseType(StatusCodes.Status200OK)]
    [ProducesResponseType(StatusCodes.Status401Unauthorized)]
    [ProducesResponseType(StatusCodes.Status404NotFound)]
    public async Task<IActionResult> GetActiveHoldByTransaction(Guid transactionId, CancellationToken ct)
    {
        var flag = await _complianceService.GetActiveHoldByTransactionAsync(transactionId, ct);
        if (flag is null)
        {
            return NotFound(new { transactionId, error = "not found" });
        }

        var basis = await _complianceService.GetBasisAsync(flag.Id, ct);
        return Ok(ToHoldResponse(flag, basis));
    }

    /// <summary>
    /// Gets the lawful-basis record linked to a compliance hold.
    /// </summary>
    /// <param name="flagId">The hold identifier.</param>
    /// <param name="ct">The cancellation token.</param>
    /// <returns>The basis record for the specified hold.</returns>
    [HttpGet("holds/{flagId:guid}/basis")]
    [Authorize]
    [ProducesResponseType(StatusCodes.Status200OK)]
    [ProducesResponseType(StatusCodes.Status401Unauthorized)]
    [ProducesResponseType(StatusCodes.Status404NotFound)]
    public async Task<IActionResult> GetBasis(Guid flagId, CancellationToken ct)
    {
        var basis = await _complianceService.GetBasisAsync(flagId, ct);
        return basis is null
            ? NotFound(new { flagId, error = "not found" })
            : Ok(ToBasisResponse(basis));
    }

    /// <summary>
    /// Changes the status of an existing compliance hold.
    /// </summary>
    /// <param name="flagId">The hold identifier.</param>
    /// <param name="request">The requested status transition.</param>
    /// <param name="ct">The cancellation token.</param>
    /// <returns>The updated hold and any linked lawful-basis record.</returns>
    [HttpPost("holds/{flagId:guid}/status")]
    [Authorize]
    [ProducesResponseType(StatusCodes.Status200OK)]
    [ProducesResponseType(StatusCodes.Status400BadRequest)]
    [ProducesResponseType(StatusCodes.Status401Unauthorized)]
    [ProducesResponseType(StatusCodes.Status404NotFound)]
    [ProducesResponseType(StatusCodes.Status502BadGateway)]
    public async Task<IActionResult> ChangeStatus(Guid flagId, [FromBody] ChangeComplianceStatusRequest request, CancellationToken ct)
    {
        try
        {
            var actor = request.Actor ?? User.Identity?.Name ?? "system";
            var flag = await _complianceService.ChangeHoldStatusAsync(flagId, request.Status, actor, ct);
            var basis = await _complianceService.GetBasisAsync(flag.Id, ct);
            return Ok(ToHoldResponse(flag, basis));
        }
        catch (ArgumentException ex)
        {
            return BadRequest(new { error = ex.Message });
        }
        catch (InvalidOperationException ex)
        {
            return NotFound(new { flagId, error = ex.Message });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error changing compliance hold {FlagId} to {Status}", flagId, request.Status);
            return StatusCode(StatusCodes.Status502BadGateway, new { error = ex.Message, failClosed = true });
        }
    }

    /// <summary>
    /// Payload for creating a compliance hold.
    /// </summary>
    public sealed record ClassifyHoldRequest(
        Guid TenantId,
        Guid TransactionId,
        string AccountHash,
        ComplianceFlagType FlagType,
        ComplianceSource Source,
        string? LawfulBasis,
        string? Owner,
        int? SlaMinutes,
        string? EvidenceJson,
        string? Actor);

    /// <summary>
    /// Payload for changing an existing compliance hold status.
    /// </summary>
    public sealed record ChangeComplianceStatusRequest(ComplianceFlagStatus Status, string? Actor);

    private static object ToHoldSummaryResponse(ComplianceFlag flag) => new
    {
        flag.Id,
        flag.TenantId,
        flag.TransactionId,
        flag.AccountHash,
        flag.FlagType,
        flag.Source,
        flag.Status,
        flag.CreatedAt,
        flag.CreatedBy,
        flag.UpdatedAt,
        flag.UpdatedBy
    };

    private static object ToHoldResponse(ComplianceFlag flag, ComplianceBasis? basis) => new
    {
        hold = ToHoldSummaryResponse(flag),
        basis = basis is null ? null : ToBasisResponse(basis)
    };

    private static object ToBasisResponse(ComplianceBasis basis) => new
    {
        basis.Id,
        basis.TenantId,
        basis.FlagId,
        basis.LawfulBasis,
        basis.Owner,
        basis.SlaMinutes,
        basis.EvidenceJson,
        basis.CreatedAt,
        basis.CreatedBy
    };
}
