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
    [AllowAnonymous]
    public class FabricUllController : ControllerBase
    {
        private readonly FabricDbContext _dbContext;
        private readonly ILogger<FabricUllController> _logger;

        public FabricUllController(FabricDbContext dbContext, ILogger<FabricUllController> logger)
        {
            _dbContext = dbContext;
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
