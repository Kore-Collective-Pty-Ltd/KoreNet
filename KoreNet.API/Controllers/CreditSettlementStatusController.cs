using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using Microsoft.EntityFrameworkCore;
using Fabric.Data.Data;
using System;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/credit-settlement")]
    [AllowAnonymous]
    public class CreditSettlementStatusController : ControllerBase
    {
        private readonly FabricDbContext _dbContext;
        private readonly ILogger<CreditSettlementStatusController> _logger;

        public CreditSettlementStatusController(FabricDbContext dbContext, ILogger<CreditSettlementStatusController> logger)
        {
            _dbContext = dbContext;
            _logger = logger;
        }
        [HttpGet("status")]
        public async Task<IActionResult> GetStatus([FromQuery] string? uetr, [FromQuery] string? accountNumber, CancellationToken ct)
        {
            try
            {
                var query = _dbContext.SettlementTransactions.AsQueryable();

                if (!string.IsNullOrEmpty(uetr))
                    query = query.Where(t => t.Uetr == uetr);
                else if (!string.IsNullOrEmpty(accountNumber))
                    query = query.Where(t => t.AccountNumber == accountNumber);

                var transactions = await query
                    .OrderByDescending(t => t.CreatedAt)
                    .Take(50)
                    .ToListAsync(ct);

                var settlements = transactions.Select(t => new
                {
                    transactionId = t.Id.ToString(),
                    koreId = t.PaymentId,
                    uetr = t.Uetr,
                    trn = t.SettlementReference,
                    amount = t.Amount,
                    currency = t.Currency,
                    beneficiaryName = t.CustomerName,
                    beneficiaryAccount = t.AccountNumber,
                    status = t.Status,
                    glPosted = t.GlPosted,
                    apoState = t.GlPosted && t.SettledAt.HasValue ? "SPENDABLE" :
                               t.GlPosted ? "AVAILABLE" :
                               t.SettledAt.HasValue ? "DEPENDABLE" : "VISIBLE",
                    coreLedgerState = t.GlPosted ? "POSTED" : "PENDING",
                    koreLedgerState = t.SettledAt.HasValue ? "VERIFIED" : "SYNCED",
                    settledAt = t.SettledAt?.ToString("O"),
                    postedAt = t.PostedAt?.ToString("O"),
                    createdAt = t.CreatedAt.ToString("O")
                }).ToList();

                return Ok(new
                {
                    count = settlements.Count,
                    settlements,
                    summary = new
                    {
                        totalAmount = transactions.Sum(t => t.Amount),
                        posted = transactions.Count(t => t.GlPosted),
                        settled = transactions.Count(t => t.SettledAt.HasValue),
                        pending = transactions.Count(t => !t.GlPosted)
                    }
                });
            }
            catch (Exception ex)
            {
                return StatusCode(500, new { error = ex.Message });
            }
        }
    }
}
