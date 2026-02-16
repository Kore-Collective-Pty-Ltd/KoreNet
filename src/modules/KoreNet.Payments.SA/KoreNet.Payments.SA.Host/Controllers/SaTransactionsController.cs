using KoreNet.Payments.SA.Core.Interfaces;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.Payments.SA.Host.Controllers;

[ApiController]
[Route("sa/transactions")]
public sealed class SaTransactionsController : ControllerBase
{
    private readonly ITransactionRepository _transactionRepo;

    public SaTransactionsController(ITransactionRepository transactionRepo)
    {
        _transactionRepo = transactionRepo;
    }

    [HttpGet("search")]
    public async Task<IActionResult> Search(
        [FromQuery] string? bank,
        [FromQuery] string? rail,
        [FromQuery] string? state,
        [FromQuery] int limit = 100,
        CancellationToken ct = default)
    {
        var ids = await _transactionRepo.GetIdsForSweepAsync(
            null, null, bank, null, null, null, ct);
        return Ok(new { count = ids.Count, transactionIds = ids.Take(limit) });
    }

    [HttpGet("{id:guid}/timeline")]
    public async Task<IActionResult> GetTimeline(Guid id, CancellationToken ct)
    {
        var ids = await _transactionRepo.GetIdsForSweepAsync(
            null, null, null, null, null, null, ct);
        var exists = ids.Contains(id);
        return Ok(new
        {
            transactionId = id,
            exists,
            message = exists ? "Transaction found in sweep scope" : "Transaction not found"
        });
    }
}
