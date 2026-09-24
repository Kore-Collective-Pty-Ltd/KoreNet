using KoreNet.Payments.SA.Core.Interfaces;
using KoreNet.Payments.SA.Core.Enums;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.Payments.SA.Host.Controllers;

[ApiController]
[Route("sa/transactions")]
public sealed class SaTransactionsController : ControllerBase
{
    private readonly ITransactionRepository _transactionRepo;
    private readonly IVisibilityStateLogRepository _visibilityLogRepo;

    public SaTransactionsController(
        ITransactionRepository transactionRepo,
        IVisibilityStateLogRepository visibilityLogRepo)
    {
        _transactionRepo = transactionRepo;
        _visibilityLogRepo = visibilityLogRepo;
    }

    /// <summary>
    /// Search.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("search")]
    public async Task<IActionResult> Search(
        [FromQuery] string? bank,
        [FromQuery] string? rail,
        [FromQuery] string? state,
        [FromQuery] int limit = 100,
        CancellationToken ct = default)
    {
        ClearingRail? railFilter = null;
        if (!string.IsNullOrWhiteSpace(rail))
        {
            if (!Enum.TryParse<ClearingRail>(rail, true, out var parsedRail))
                return BadRequest(new { error = $"Unsupported rail '{rail}'." });
            railFilter = parsedRail;
        }

        VisibilityState? stateFilter = null;
        if (!string.IsNullOrWhiteSpace(state))
        {
            if (!Enum.TryParse<VisibilityState>(state, true, out var parsedState))
                return BadRequest(new { error = $"Unsupported state '{state}'." });
            stateFilter = parsedState;
        }

        var ids = await _transactionRepo.GetIdsForSweepAsync(
            null, null, bank, railFilter, null, null, ct);

        var scopedIds = ids.Take(Math.Clamp(limit, 1, 1000)).ToList();
        if (stateFilter is null)
            return Ok(new { count = ids.Count, transactionIds = scopedIds });

        var filteredIds = new List<Guid>(scopedIds.Count);
        foreach (var id in scopedIds)
        {
            var txn = await _transactionRepo.GetByIdAsync(id, ct);
            if (txn is not null && txn.VisibilityState == stateFilter.Value)
                filteredIds.Add(id);
        }

        return Ok(new
        {
            count = filteredIds.Count,
            transactionIds = filteredIds,
            appliedFilters = new { bank, rail = railFilter?.ToString(), state = stateFilter?.ToString() }
        });
    }

    /// <summary>
    /// Get Timeline.
    /// </summary>
    /// <param name="id">The unique identifier.</param>
    /// <param name="ct">The ct parameter.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("{id:guid}/timeline")]
    public async Task<IActionResult> GetTimeline(Guid id, CancellationToken ct)
    {
        var txn = await _transactionRepo.GetByIdAsync(id, ct);
        if (txn is null)
            return NotFound(new { transactionId = id, error = "Transaction not found" });

        var timeline = await _visibilityLogRepo.GetByTransactionIdAsync(id, ct);
        return Ok(new
        {
            transactionId = id,
            exists = true,
            currentState = txn.VisibilityState.ToString(),
            timeline = timeline.Select(t => new
            {
                from = t.PreviousState.ToString(),
                to = t.NewState.ToString(),
                t.Reason,
                t.Actor,
                at = t.CreatedAt
            })
        });
    }
}
