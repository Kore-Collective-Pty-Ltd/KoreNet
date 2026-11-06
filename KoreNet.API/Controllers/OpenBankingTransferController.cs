using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using Microsoft.EntityFrameworkCore;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/openbanking")]
    [Authorize]
    public class OpenBankingTransferController : ControllerBase
    {
        private readonly FabricDbContext _dbContext;
        private readonly ILogger<OpenBankingTransferController> _logger;

        public OpenBankingTransferController(FabricDbContext dbContext, ILogger<OpenBankingTransferController> logger)
        {
            _dbContext = dbContext;
            _logger = logger;
        }
        [HttpPost("transfer")]
        public async Task<IActionResult> Transfer([FromBody] JsonElement request, CancellationToken ct)
        {
            try
            {
                var amount = request.TryGetProperty("amount", out var a) ? a.GetDecimal() : 0m;
                var currency = request.TryGetProperty("currency", out var c) ? c.GetString() : "ZAR";
                var beneficiaryAccount = request.TryGetProperty("beneficiaryAccount", out var ba) ? ba.GetString() : "";
                var beneficiaryName = request.TryGetProperty("beneficiaryName", out var bn) ? bn.GetString() : "";
                var senderAccount = request.TryGetProperty("senderAccount", out var sa) ? sa.GetString() : "";
                var reference = request.TryGetProperty("reference", out var r) ? r.GetString() : "";
                var bankSwift = request.TryGetProperty("bankSwift", out var bs) ? bs.GetString() : "FIRNZAJJ";

                var uetr = Guid.NewGuid().ToString("N");
                var paymentId = $"OB-{DateTime.UtcNow:yyyyMMddHHmmssffff}-{Guid.NewGuid().ToString("N")[..6].ToUpper()}";

                var txn = new SettlementTransactionEntity
                {
                    Id = Guid.NewGuid(),
                    PaymentId = paymentId,
                    Status = "PENDING_SETTLEMENT",
                    GlPosted = false,
                    Amount = amount,
                    Currency = currency ?? "ZAR",
                    CustomerName = beneficiaryName,
                    BankSwift = bankSwift,
                    AccountNumber = beneficiaryAccount,
                    SettlementReference = reference,
                    Uetr = uetr,
                    Description = $"OpenBanking transfer to {beneficiaryName}",
                    CreatedAt = DateTime.UtcNow,
                    Metadata = JsonSerializer.Serialize(new { senderAccount, channel = "openbanking", evidenceStatus = "AWAITING_BANK_CONFIRMATION" })
                };

                _dbContext.SettlementTransactions.Add(txn);
                await _dbContext.SaveChangesAsync(ct);

                return Ok(new
                {
                    success = true,
                    paymentId,
                    uetr,
                    amount,
                    currency,
                    beneficiaryName,
                    beneficiaryAccount,
                    status = "PENDING_SETTLEMENT",
                    apoState = "PENDING",
                    evidenceStatus = "AWAITING_BANK_CONFIRMATION",
                    settledAt = (DateTime?)null
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[OPENBANKING-TRANSFER] Error");
                return StatusCode(500, new { error = ex.Message });
            }
        }
        [HttpGet("accounts")]
        public async Task<IActionResult> GetAccounts([FromQuery] string? accountNumber, CancellationToken ct)
        {
            try
            {
                var query = _dbContext.SettlementTransactions.AsQueryable();
                if (!string.IsNullOrEmpty(accountNumber))
                    query = query.Where(t => t.AccountNumber == accountNumber);

                var transactions = await query
                    .OrderByDescending(t => t.CreatedAt)
                    .Take(100)
                    .ToListAsync(ct);

                var accounts = transactions
                    .Where(t => !string.IsNullOrEmpty(t.AccountNumber))
                    .GroupBy(t => t.AccountNumber)
                    .Select(g => new
                    {
                        accountNumber = g.Key,
                        accountName = g.First().CustomerName,
                        bankSwift = g.First().BankSwift,
                        bankName = g.First().BankName,
                        balance = g.Where(t => t.Status == "POSTED" || t.Status == "SETTLED").Sum(t => t.Amount),
                        currency = g.First().Currency,
                        transactionCount = g.Count(),
                        lastActivity = g.Max(t => t.CreatedAt).ToString("O")
                    })
                    .ToList();

                return Ok(new { accounts, count = accounts.Count });
            }
            catch (Exception ex)
            {
                return StatusCode(500, new { error = ex.Message });
            }
        }
        [HttpPost("payment")]
        public async Task<IActionResult> Payment([FromBody] JsonElement request, CancellationToken ct)
        {
            try
            {
                var amount = request.TryGetProperty("amount", out var a) ? a.GetDecimal() : 0m;
                var currency = request.TryGetProperty("currency", out var c) ? c.GetString() : "ZAR";
                var debtorAccount = request.TryGetProperty("debtorAccount", out var da) ? da.GetString() : "";
                var creditorAccount = request.TryGetProperty("creditorAccount", out var ca) ? ca.GetString() : "";
                var creditorName = request.TryGetProperty("creditorName", out var cn) ? cn.GetString() : "";
                var remittanceInfo = request.TryGetProperty("remittanceInformation", out var ri) ? ri.GetString() : "";

                var paymentId = $"PAY-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
                var uetr = Guid.NewGuid().ToString("N");

                var txn = new SettlementTransactionEntity
                {
                    Id = Guid.NewGuid(),
                    PaymentId = paymentId,
                    Status = "PENDING_SETTLEMENT",
                    GlPosted = false,
                    Amount = amount,
                    Currency = currency ?? "ZAR",
                    CustomerName = creditorName,
                    AccountNumber = creditorAccount,
                    SettlementReference = remittanceInfo,
                    Uetr = uetr,
                    Description = $"OpenBanking payment: {remittanceInfo}",
                    CreatedAt = DateTime.UtcNow,
                    Metadata = JsonSerializer.Serialize(new { debtorAccount, channel = "openbanking-payment", evidenceStatus = "AWAITING_BANK_CONFIRMATION" })
                };

                _dbContext.SettlementTransactions.Add(txn);
                await _dbContext.SaveChangesAsync(ct);

                return Ok(new
                {
                    success = true,
                    paymentId,
                    uetr,
                    status = "PENDING_SETTLEMENT",
                    statusDescription = "Instruction recorded — awaiting bank confirmation before settlement",
                    evidenceStatus = "AWAITING_BANK_CONFIRMATION",
                    isSimulated = false,
                    amount,
                    currency,
                    settledAt = (DateTime?)null
                });
            }
            catch (Exception ex)
            {
                return StatusCode(500, new { error = ex.Message });
            }
        }
    }
}
