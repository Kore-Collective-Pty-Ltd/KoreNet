using Fabric.Data.Data;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;

namespace EmperorSatoshi.Module.Controllers;

[ApiController]
[Authorize]
[Route("api/v1/satoshi")]
public sealed class SatoshiObservabilityController : ControllerBase
{
    private readonly FabricDbContext _database;
    private readonly ILogger<SatoshiObservabilityController> _logger;

    public SatoshiObservabilityController(
        FabricDbContext database,
        ILogger<SatoshiObservabilityController> logger)
    {
        _database = database;
        _logger = logger;
    }

    [HttpGet("transactions/{transactionId}")]
    public async Task<IActionResult> GetTransaction(
        string transactionId,
        [FromHeader(Name = "X-Correlation-ID")] string correlationId,
        CancellationToken cancellationToken)
    {
        if (!Valid(transactionId, correlationId, out var error))
            return error;

        var transaction = await _database.SatoshiSettlementTransactions
            .AsNoTracking()
            .Where(item => item.TransactionId == transactionId)
            .Select(item => new
            {
                item.TransactionId,
                item.CorrelationId,
                item.Uetr,
                item.Amount,
                item.Currency,
                item.ValueDate,
                item.TransactionType,
                item.CurrentState,
                item.KoreChainSealTxId,
                item.CreatedAtUtc,
                item.FinalizedAtUtc,
                item.UpdatedAtUtc
            })
            .SingleOrDefaultAsync(cancellationToken);

        if (transaction is null)
            return NotFound(new { correlationId, error = "TRANSACTION_NOT_FOUND" });

        _logger.LogInformation(
            "Satoshi transaction observed. TransactionId={TransactionId} CorrelationId={CorrelationId}",
            transactionId,
            correlationId);
        return Ok(new { correlationId, mode = "READ_ONLY", transaction });
    }

    [HttpGet("transactions/{transactionId}/history")]
    public async Task<IActionResult> GetHistory(
        string transactionId,
        [FromHeader(Name = "X-Correlation-ID")] string correlationId,
        CancellationToken cancellationToken)
    {
        if (!Valid(transactionId, correlationId, out var error))
            return error;

        var history = await _database.SatoshiSettlementEvents
            .AsNoTracking()
            .Where(item => item.TransactionId == transactionId)
            .OrderBy(item => item.EventAtUtc)
            .Select(item => new
            {
                item.EventId,
                item.TransactionId,
                item.CorrelationId,
                item.PreviousState,
                item.NextState,
                item.Reason,
                item.EventAtUtc,
                item.KoreChainTxId,
                item.IsAnchored
            })
            .ToListAsync(cancellationToken);

        return Ok(new { correlationId, mode = "READ_ONLY", count = history.Count, history });
    }

    [HttpGet("koreids/{koreId}/transactions")]
    public async Task<IActionResult> ListByKoreId(
        string koreId,
        [FromHeader(Name = "X-Correlation-ID")] string correlationId,
        [FromQuery] int limit = 100,
        CancellationToken cancellationToken = default)
    {
        if (!Valid(koreId, correlationId, out var error))
            return error;
        if (limit is < 1 or > 500)
            return BadRequest(new { correlationId, error = "LIMIT_OUT_OF_RANGE" });

        var transactions = await _database.SatoshiSettlementTransactions
            .AsNoTracking()
            .Where(item =>
                item.InstructingKoreId == koreId
                || item.DebtorKoreId == koreId
                || item.CreditorKoreId == koreId)
            .OrderByDescending(item => item.UpdatedAtUtc)
            .Take(limit)
            .Select(item => new
            {
                item.TransactionId,
                item.CorrelationId,
                item.Uetr,
                item.Amount,
                item.Currency,
                item.CurrentState,
                item.KoreChainSealTxId,
                item.UpdatedAtUtc
            })
            .ToListAsync(cancellationToken);

        return Ok(new
        {
            correlationId,
            mode = "READ_ONLY",
            koreId,
            count = transactions.Count,
            transactions
        });
    }

    private static bool Valid(string identifier, string correlationId, out IActionResult error)
    {
        if (string.IsNullOrWhiteSpace(correlationId))
        {
            error = new BadRequestObjectResult(new { error = "CORRELATION_ID_REQUIRED" });
            return false;
        }
        if (string.IsNullOrWhiteSpace(identifier) || identifier.Length > 200)
        {
            error = new BadRequestObjectResult(new
            {
                correlationId,
                error = "IDENTIFIER_INVALID"
            });
            return false;
        }
        error = null!;
        return true;
    }
}