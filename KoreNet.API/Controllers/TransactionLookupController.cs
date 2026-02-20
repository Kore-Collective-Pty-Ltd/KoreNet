using System.Text.Json;
using Fabric.Data.Data;
using Fabric.Data.Repositories;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/transactions")]
    public class TransactionLookupController : ControllerBase
    {
        private readonly ISettlementTransactionRepository _settlementRepo;
        private readonly FabricDbContext _dbContext;
        private readonly ILogger<TransactionLookupController> _logger;

        public TransactionLookupController(
            ISettlementTransactionRepository settlementRepo,
            FabricDbContext dbContext,
            ILogger<TransactionLookupController> logger)
        {
            _settlementRepo = settlementRepo;
            _dbContext = dbContext;
            _logger = logger;
        }

        [HttpGet("by-uetr/{uetr}")]
        [ProducesResponseType(200)]
        [ProducesResponseType(404)]
        public async Task<IActionResult> GetByUetr(string uetr, CancellationToken ct)
        {
            _logger.LogInformation("Transaction lookup by UETR: {Uetr}", uetr);

            var txn = await _dbContext.SettlementTransactions
                .FirstOrDefaultAsync(t => t.Uetr == uetr, ct);

            if (txn == null)
                return NotFound(new { error = $"No transaction found for UETR {uetr}" });

            return Ok(MapTransaction(txn));
        }

        [HttpGet("by-pid/{pid}")]
        [ProducesResponseType(200)]
        [ProducesResponseType(404)]
        public async Task<IActionResult> GetByPid(string pid, CancellationToken ct)
        {
            _logger.LogInformation("Transaction lookup by PID: {Pid}", pid);

            var txn = await _dbContext.SettlementTransactions
                .FirstOrDefaultAsync(t => t.PaymentId == pid, ct);

            if (txn == null)
                return NotFound(new { error = $"No transaction found for PID {pid}" });

            return Ok(MapTransaction(txn));
        }

        [HttpGet("by-koreid/{koreId}")]
        [ProducesResponseType(200)]
        [ProducesResponseType(404)]
        public async Task<IActionResult> GetByKoreId(string koreId, CancellationToken ct)
        {
            _logger.LogInformation("Transaction lookup by KoreID: {KoreId}", koreId);

            var txn = await _dbContext.SettlementTransactions
                .FirstOrDefaultAsync(t => t.PaymentId == koreId || t.SettlementReference == koreId, ct);

            if (txn == null)
                return NotFound(new { error = $"No transaction found for KoreID {koreId}" });

            return Ok(MapTransaction(txn));
        }

        [HttpGet("search")]
        [ProducesResponseType(200)]
        public async Task<IActionResult> Search(
            [FromQuery] string? status = null,
            [FromQuery] string? currency = null,
            [FromQuery] string? bankSwift = null,
            [FromQuery] decimal? minAmount = null,
            [FromQuery] decimal? maxAmount = null,
            [FromQuery] DateTime? fromDate = null,
            [FromQuery] DateTime? toDate = null,
            [FromQuery] int limit = 50,
            [FromQuery] int offset = 0,
            CancellationToken ct = default)
        {
            var query = _dbContext.SettlementTransactions.AsQueryable();

            if (!string.IsNullOrEmpty(status))
                query = query.Where(t => t.Status == status);
            if (!string.IsNullOrEmpty(currency))
                query = query.Where(t => t.Currency == currency);
            if (!string.IsNullOrEmpty(bankSwift))
                query = query.Where(t => t.BankSwift == bankSwift);
            if (minAmount.HasValue)
                query = query.Where(t => t.Amount >= minAmount.Value);
            if (maxAmount.HasValue)
                query = query.Where(t => t.Amount <= maxAmount.Value);
            if (fromDate.HasValue)
                query = query.Where(t => t.CreatedAt >= fromDate.Value);
            if (toDate.HasValue)
                query = query.Where(t => t.CreatedAt <= toDate.Value);

            var total = await query.CountAsync(ct);

            var transactions = await query
                .OrderByDescending(t => t.CreatedAt)
                .Skip(offset)
                .Take(Math.Min(limit, 200))
                .ToListAsync(ct);

            return Ok(new
            {
                total,
                offset,
                limit,
                count = transactions.Count,
                transactions = transactions.Select(MapTransaction)
            });
        }

        private static object MapTransaction(Fabric.Data.Entities.SettlementTransactionEntity t)
        {
            return new
            {
                id = t.Id,
                paymentId = t.PaymentId,
                uetr = t.Uetr,
                status = t.Status,
                amount = t.Amount,
                currency = t.Currency,
                glPosted = t.GlPosted,
                customerName = t.CustomerName,
                bankName = t.BankName,
                bankSwift = t.BankSwift,
                accountNumber = t.AccountNumber,
                vaultId = t.VaultId,
                settlementReference = t.SettlementReference,
                createdAt = t.CreatedAt,
                settledAt = t.SettledAt,
                postedAt = t.PostedAt
            };
        }
    }
}
