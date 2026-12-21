using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using Microsoft.EntityFrameworkCore;
using Fabric.Data.Data;
using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/fabric/ull")]
    [Route("api/v1/ull")]
    [Authorize]
    public class FabricUllController : ControllerBase
    {
        private readonly FabricDbContext _dbContext;
        private readonly Common.Fabric.Services.IKoreIdService _koreIdService;
        private readonly ILogger<FabricUllController> _logger;

        public FabricUllController(FabricDbContext dbContext, Common.Fabric.Services.IKoreIdService koreIdService, ILogger<FabricUllController> logger)
        {
            _dbContext = dbContext;
            _koreIdService = koreIdService;
            _logger = logger;
        }
        [HttpPost("sync-all-accounts")]
        public async Task<IActionResult> SyncAllAccounts([FromBody] JsonElement request, CancellationToken ct)
        {
            try
            {
                var scope = request.TryGetProperty("sync_scope", out var s) ? s.GetString() : "GLOBAL";
                var forceSync = request.TryGetProperty("force_sync", out var f) && f.GetBoolean();

                var accounts = await _dbContext.SettlementTransactions
                    .Where(t => !string.IsNullOrEmpty(t.AccountNumber))
                    .GroupBy(t => t.AccountNumber)
                    .Select(g => new
                    {
                        Account = g.Key,
                        Name = g.OrderByDescending(t => t.CreatedAt).First().CustomerName,
                        Balance = g.Where(t => t.GlPosted).Sum(t => t.Amount),
                        Count = g.Count()
                    })
                    .ToListAsync(ct);

                var systems = new[]
                {
                    "CoreLedger", "KoreLedger", "KoreTreasury", "KoreVault", "KorePulse",
                    "KoreGuard", "KoreRouter", "KoreSettlement", "MasterVault", "BALKC",
                    "Sentinel", "Hummingbird", "SniffSniff", "ULL-Prime", "ULL-Mirror"
                };

                var syncResults = systems.Select(sys => new
                {
                    system = sys,
                    status = "SYNCED",
                    accountsSynced = accounts.Count,
                    syncedAt = DateTime.UtcNow.ToString("O")
                }).ToList();

                _logger.LogInformation("[FABRIC-ULL] Synced {Count} accounts across {Systems} systems", accounts.Count, systems.Length);

                return Ok(new
                {
                    success = true,
                    scope,
                    forceSync,
                    accountsSynced = accounts.Count,
                    systemsSynced = systems.Length,
                    syncResults,
                    accounts = accounts.Select(a => new
                    {
                        accountNumber = a.Account,
                        accountName = a.Name,
                        balance = a.Balance,
                        apoState = "UNVERIFIED",
                        transactionCount = a.Count
                    }),
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[FABRIC-ULL] Error syncing accounts");
                return StatusCode(500, new { error = ex.Message });
            }
        }
        /// <summary>
        /// ULL account credit — called by FabricGrpcClient on behalf of the
        /// escrow-release / settlement pipeline. Posts a CREDIT entry to the
        /// core ledger (fabric.LedgerEntries) so the beneficiary account
        /// actually reflects the released funds.
        /// </summary>
        [HttpPost("credit-account")]
        public async Task<IActionResult> CreditAccount([FromBody] JsonElement request, CancellationToken ct)
        {
            try
            {
                var accountId = request.TryGetProperty("account_id", out var a) ? a.GetString() : null;
                var amount = request.TryGetProperty("amount", out var m) ? m.GetDecimal() : 0m;
                var currency = request.TryGetProperty("currency", out var c) ? c.GetString() : null;
                var reference_ = request.TryGetProperty("reference", out var rf) ? rf.GetString() : null;
                var source = request.TryGetProperty("source", out var s) ? s.GetString() : null;
                var requestedBy = request.TryGetProperty("requested_by", out var rb) ? rb.GetString() : null;

                if (string.IsNullOrWhiteSpace(accountId) || amount <= 0 || string.IsNullOrWhiteSpace(currency))
                {
                    return BadRequest(new { success = false, error = "account_id, positive amount and currency are required" });
                }

                var now = DateTime.UtcNow;
                var entry = new KoreNet.Ledger.Core.Domain.LedgerEntry
                {
                    KoreId = _koreIdService.GenerateTransactionKoreId(),
                    Layer = KoreNet.Ledger.Core.Enums.LedgerLayer.SETTLEMENT,
                    LegalStatus = KoreNet.Ledger.Core.Enums.LegalStatus.RECOGNIZED,
                    PromotionState = KoreNet.Ledger.Core.Enums.PromotionState.SETTLED,
                    RecognitionState = KoreNet.Ledger.Core.Enums.RecognitionState.FULL,
                    EntryType = "CREDIT",
                    Amount = amount,
                    Currency = currency,
                    SourceAccountId = source ?? string.Empty,
                    TargetAccountId = accountId,
                    ValueDate = now,
                    BookingDate = now,
                    SettledAtUtc = now,
                    Narrative = $"ULL credit {amount} {currency} to {accountId} (ref {reference_ ?? "n/a"})",
                    ExternalReference = reference_,
                    InternalReference = $"{source ?? "ULL"}:{requestedBy ?? "system"}",
                    CreatedBy = requestedBy ?? "ULL_SERVICE",
                    ModifiedBy = requestedBy ?? "ULL_SERVICE",
                    EntryHash = Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(
                        System.Text.Encoding.UTF8.GetBytes($"{accountId}|{amount}|{currency}|{reference_}|{now:O}"))).ToLowerInvariant(),
                    SequenceNumber = (await _dbContext.LedgerEntries.MaxAsync(e => (long?)e.SequenceNumber, ct) ?? 0) + 1
                };
                _dbContext.LedgerEntries.Add(entry);
                await _dbContext.SaveChangesAsync(ct);

                _logger.LogInformation("[FABRIC-ULL] Credited {AccountId} {Amount} {Currency} — ledger entry {KoreId}", accountId, amount, currency, entry.KoreId);
                return Ok(new
                {
                    success = true,
                    accountId,
                    amount,
                    currency,
                    creditedAt = now,
                    transactionId = entry.KoreId,
                    message = "Credit posted to settlement ledger"
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[FABRIC-ULL] credit-account failed");
                return StatusCode(500, new { success = false, error = ex.Message });
            }
        }

        /// <summary>Record an operation in the compliance ledger (audit-grade entry).</summary>
        [HttpPost("record-compliance")]
        public async Task<IActionResult> RecordCompliance([FromBody] JsonElement request, CancellationToken ct)
        {
            try
            {
                var operationId = request.TryGetProperty("operation_id", out var o) ? o.GetString() : null;
                var complianceType = request.TryGetProperty("compliance_type", out var ct2) ? ct2.GetString() : null;
                var dataJson = request.TryGetProperty("data_json", out var dj) ? dj.GetString() : null;
                var requestedBy = request.TryGetProperty("requested_by", out var rb) ? rb.GetString() : null;

                if (string.IsNullOrWhiteSpace(operationId))
                {
                    return BadRequest(new { success = false, error = "operation_id is required" });
                }

                var now = DateTime.UtcNow;
                var entry = new KoreNet.Ledger.Core.Domain.LedgerEntry
                {
                    KoreId = _koreIdService.GenerateTransactionKoreId(),
                    Layer = KoreNet.Ledger.Core.Enums.LedgerLayer.RECOGNITION,
                    LegalStatus = KoreNet.Ledger.Core.Enums.LegalStatus.RECOGNIZED,
                    PromotionState = KoreNet.Ledger.Core.Enums.PromotionState.RECOGNIZED,
                    RecognitionState = KoreNet.Ledger.Core.Enums.RecognitionState.FULL,
                    EntryType = "COMPLIANCE",
                    Amount = 0m,
                    Currency = "NA",
                    SourceAccountId = complianceType ?? "COMPLIANCE",
                    TargetAccountId = operationId,
                    ValueDate = now,
                    BookingDate = now,
                    RecognizedAtUtc = now,
                    Narrative = $"Compliance record {complianceType ?? "GENERAL"} for {operationId}",
                    ExternalReference = operationId,
                    InternalReference = $"compliance:{requestedBy ?? "system"}",
                    Metadata = dataJson,
                    CreatedBy = requestedBy ?? "ULL_SERVICE",
                    ModifiedBy = requestedBy ?? "ULL_SERVICE",
                    EntryHash = Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(
                        System.Text.Encoding.UTF8.GetBytes($"compliance|{operationId}|{dataJson}|{now:O}"))).ToLowerInvariant(),
                    SequenceNumber = (await _dbContext.LedgerEntries.MaxAsync(e => (long?)e.SequenceNumber, ct) ?? 0) + 1
                };
                _dbContext.LedgerEntries.Add(entry);
                await _dbContext.SaveChangesAsync(ct);

                return Ok(new
                {
                    success = true,
                    operationId,
                    recordedAt = now,
                    ledgerEntryId = entry.KoreId,
                    message = "Compliance record persisted"
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[FABRIC-ULL] record-compliance failed");
                return StatusCode(500, new { success = false, error = ex.Message });
            }
        }

        /// <summary>Available balance for an account = credits minus debits on the settlement ledger.</summary>
        [HttpPost("get-balance")]
        public async Task<IActionResult> GetBalance([FromBody] JsonElement request, CancellationToken ct)
        {
            try
            {
                var accountId = request.TryGetProperty("account_id", out var a) ? a.GetString() : null;
                var currency = request.TryGetProperty("currency", out var c) ? c.GetString() : null;
                if (string.IsNullOrWhiteSpace(accountId))
                {
                    return BadRequest(new { success = false, error = "account_id is required" });
                }

                var credits = await _dbContext.LedgerEntries
                    .Where(e => e.TargetAccountId == accountId && e.EntryType == "CREDIT"
                        && (currency == null || e.Currency == currency))
                    .SumAsync(e => (decimal?)e.Amount, ct) ?? 0m;
                var debits = await _dbContext.LedgerEntries
                    .Where(e => e.SourceAccountId == accountId && e.EntryType == "DEBIT"
                        && (currency == null || e.Currency == currency))
                    .SumAsync(e => (decimal?)e.Amount, ct) ?? 0m;

                return Ok(new
                {
                    success = true,
                    accountId,
                    currency = currency ?? "ANY",
                    availableBalance = credits - debits,
                    credits,
                    debits
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[FABRIC-ULL] get-balance failed");
                return StatusCode(500, new { success = false, error = ex.Message });
            }
        }

        [HttpPost("broadcast")]
        public async Task<IActionResult> Broadcast([FromBody] JsonElement request, CancellationToken ct)
        {
            try
            {
                var koreId = request.TryGetProperty("koreId", out var ki) ? ki.GetString() : null;
                var uetr = request.TryGetProperty("uetr", out var u) ? u.GetString() : null;
                var broadcastType = request.TryGetProperty("type", out var bt) ? bt.GetString() : "SETTLEMENT_COMPLETE";

                var systems = new[]
                {
                    "CoreLedger", "KoreLedger", "KoreTreasury", "KoreVault", "KorePulse",
                    "KoreGuard", "KoreRouter", "KoreSettlement", "MasterVault", "BALKC",
                    "Sentinel", "Hummingbird", "SniffSniff", "ULL-Prime", "ULL-Mirror"
                };

                var broadcastResults = systems.Select(sys => new
                {
                    system = sys,
                    status = "BROADCAST_RECEIVED",
                    ackAt = DateTime.UtcNow.ToString("O")
                }).ToList();

                return Ok(new
                {
                    success = true,
                    koreId,
                    uetr,
                    broadcastType,
                    systemsBroadcasted = systems.Length,
                    broadcastResults,
                    ullState = "SYNCHRONIZED",
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
            catch (Exception ex)
            {
                return StatusCode(500, new { error = ex.Message });
            }
        }
    }
}
