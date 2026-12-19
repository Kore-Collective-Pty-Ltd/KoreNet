using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Operational summary/status endpoints consumed by the portal dashboard fleet
    /// (apex_elite_control_plane, truthful_pages, korenet_api_proxy) under api/v1.
    /// Every handler reports source + live so callers can distinguish authoritative
    /// data from degraded/empty states; nothing fabricates balances or positions.
    /// </summary>
    [ApiController]
    [Authorize]
    public class V1OperationalSummaryController : ControllerBase
    {
        private readonly FabricDbContext _db;
        private readonly ILogger<V1OperationalSummaryController> _logger;

        public V1OperationalSummaryController(FabricDbContext db, ILogger<V1OperationalSummaryController> logger)
        {
            _db = db;
            _logger = logger;
        }

        private static object Envelope(bool live, string source, object data) => new
        {
            success = true,
            live,
            source,
            data,
            timestamp = DateTime.UtcNow
        };

        private async Task<IActionResult> GuardedAsync(Func<Task<object>> work, string source)
        {
            try
            {
                return Ok(Envelope(true, source, await work()));
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "[OPS-SUMMARY] {Source} query failed", source);
                return Ok(Envelope(false, source + "_error", new { error = ex.Message }));
            }
        }

        // ======================== Payments / settlements ========================

        /// <summary>GET /api/v1/payments/summary</summary>
        [HttpGet("/api/v1/payments/summary")]
        public Task<IActionResult> PaymentsSummary(CancellationToken ct) => GuardedAsync(async () =>
        {
            var since24 = DateTime.UtcNow.AddHours(-24);
            var byStatus = await _db.SettlementTransactions
                .GroupBy(t => t.Status)
                .Select(g => new { status = g.Key, count = g.Count(), amount = g.Sum(x => x.Amount) })
                .ToListAsync(ct);
            var last24h = await _db.SettlementTransactions.CountAsync(t => t.CreatedAt >= since24, ct);
            var byCurrency = await _db.SettlementTransactions
                .GroupBy(t => t.Currency)
                .Select(g => new { currency = g.Key, count = g.Count(), amount = g.Sum(x => x.Amount) })
                .ToListAsync(ct);
            return (object)new
            {
                total = byStatus.Sum(x => x.count),
                last24h,
                byStatus = byStatus.OrderByDescending(x => x.count),
                byCurrency = byCurrency.OrderByDescending(x => x.amount)
            };
        }, "settlement_ledger");

        /// <summary>GET /api/v1/settlements/summary</summary>
        [HttpGet("/api/v1/settlements/summary")]
        public Task<IActionResult> SettlementsSummary(CancellationToken ct) => GuardedAsync(async () =>
        {
            var rows = await _db.SettlementTransactions
                .GroupBy(t => t.Status)
                .Select(g => new { status = g.Key, count = g.Count(), amount = g.Sum(x => x.Amount) })
                .ToListAsync(ct);
            var settled = rows.Where(r => r.status == "Settled" || r.status == "SETTLED" || r.status == "Completed").ToList();
            var pending = rows.Where(r => !settled.Contains(r) && r.status != "Failed" && r.status != "FAILED").ToList();
            var failed = rows.Where(r => r.status == "Failed" || r.status == "FAILED").ToList();
            var unposted = await _db.SettlementTransactions.CountAsync(t => !t.GlPosted, ct);
            return (object)new
            {
                settledCount = settled.Sum(x => x.count),
                settledAmount = settled.Sum(x => x.amount),
                pendingCount = pending.Sum(x => x.count),
                pendingAmount = pending.Sum(x => x.amount),
                failedCount = failed.Sum(x => x.count),
                glUnposted = unposted,
                byStatus = rows
            };
        }, "settlement_ledger");

        /// <summary>GET /api/v1/reconciliation/summary</summary>
        [HttpGet("/api/v1/reconciliation/summary")]
        public Task<IActionResult> ReconciliationSummary(CancellationToken ct) => GuardedAsync(async () =>
        {
            var byStatus = await _db.FabricLedgerReconciliations
                .GroupBy(r => r.Status)
                .Select(g => new { status = g.Key, count = g.Count(), matched = g.Sum(x => x.MatchedEntries), unmatched = g.Sum(x => x.UnmatchedEntries) })
                .ToListAsync(ct);
            var since24 = DateTime.UtcNow.AddHours(-24);
            var last24h = await _db.FabricLedgerReconciliations.CountAsync(r => r.WindowEnd >= since24, ct);
            return (object)new { total = byStatus.Sum(x => x.count), last24h, byStatus };
        }, "fabric_ledger");

        // ======================== KIP resync per-settlement checks ========================
        // Consumed by KipResyncOrchestrator (omnibridge): a 2xx means the check passed,
        // 404 means the settlement's recorded state fails the check.

        /// <summary>GET /api/v1/reconciliation/gl-message?koreId — GL posting exists for the settlement.</summary>
        [HttpGet("/api/v1/reconciliation/gl-message")]
        public async Task<IActionResult> GlMessage([FromQuery] string koreId, CancellationToken ct)
        {
            var settlement = await _db.SettlementTransactions
                .Where(t => t.PaymentId == koreId)
                .Select(t => new { t.PaymentId, t.GlPosted, t.GlAccount, t.PostedAt, t.SettlementReference, t.Status })
                .FirstOrDefaultAsync(ct);
            if (settlement is null)
                return NotFound(new { koreId, check = "gl-message", error = "settlement not found" });
            if (!settlement.GlPosted)
                return NotFound(new { koreId, check = "gl-message", error = "gl not posted", settlement.Status });
            return Ok(new { koreId, check = "gl-message", settlement.GlAccount, settlement.PostedAt, settlement.SettlementReference });
        }

        /// <summary>GET /api/v1/reconciliation/ack-completeness?koreId — all expected acknowledgements received.</summary>
        [HttpGet("/api/v1/reconciliation/ack-completeness")]
        public async Task<IActionResult> AckCompleteness([FromQuery] string koreId, CancellationToken ct)
        {
            var sentinelCase = await _db.SentinelCases
                .Where(c => c.KoreId == koreId)
                .Select(c => new { c.KoreId, c.AckStatus, c.AckTypesSeenJson })
                .FirstOrDefaultAsync(ct);
            if (sentinelCase is null)
                return NotFound(new { koreId, check = "ack-completeness", error = "case not found" });
            if (sentinelCase.AckStatus != KoreNet.Sentinel.Contracts.Enums.AckStatus.ACK_RECEIVED)
                return NotFound(new { koreId, check = "ack-completeness", error = "ack incomplete", status = sentinelCase.AckStatus.ToString(), sentinelCase.AckTypesSeenJson });
            return Ok(new { koreId, check = "ack-completeness", status = sentinelCase.AckStatus.ToString(), sentinelCase.AckTypesSeenJson });
        }

        /// <summary>GET /api/v1/reconciliation/nostro?koreId — settlement reconciled against nostro evidence.</summary>
        [HttpGet("/api/v1/reconciliation/nostro")]
        public async Task<IActionResult> Nostro([FromQuery] string koreId, CancellationToken ct)
        {
            var settlement = await _db.SettlementTransactions
                .Where(t => t.PaymentId == koreId)
                .Select(t => new { t.PaymentId, t.ReconciledAt, t.BankSwift, t.SettlementReference, t.Status })
                .FirstOrDefaultAsync(ct);
            if (settlement is null)
                return NotFound(new { koreId, check = "nostro", error = "settlement not found" });
            if (settlement.ReconciledAt is null)
                return NotFound(new { koreId, check = "nostro", error = "not reconciled", settlement.Status });
            return Ok(new { koreId, check = "nostro", settlement.ReconciledAt, settlement.BankSwift, settlement.SettlementReference });
        }

        /// <summary>GET /api/v1/reconciliation/subledger?koreId — subledger posting executed and referenced.</summary>
        [HttpGet("/api/v1/reconciliation/subledger")]
        public async Task<IActionResult> Subledger([FromQuery] string koreId, CancellationToken ct)
        {
            var booking = await _db.BookingInstructions
                .Where(b => b.KoreId == koreId)
                .OrderByDescending(b => b.ExecutedAt ?? b.ApprovedAt ?? b.ValidatedAt)
                .Select(b => new { b.KoreId, b.Executed, b.SubledgerTarget, b.SubledgerPostingRef, b.Status })
                .FirstOrDefaultAsync(ct);
            if (booking is null)
                return NotFound(new { koreId, check = "subledger", error = "booking instruction not found" });
            if (!booking.Executed || string.IsNullOrEmpty(booking.SubledgerPostingRef))
                return NotFound(new { koreId, check = "subledger", error = "subledger posting incomplete", booking.Status, booking.Executed });
            return Ok(new { koreId, check = "subledger", booking.SubledgerTarget, booking.SubledgerPostingRef });
        }

        /// <summary>GET /api/v1/reconciliation/uetr-tracking?koreId — UETR captured for end-to-end tracking.</summary>
        [HttpGet("/api/v1/reconciliation/uetr-tracking")]
        public async Task<IActionResult> UetrTracking([FromQuery] string koreId, CancellationToken ct)
        {
            var settlementUetr = await _db.SettlementTransactions
                .Where(t => t.PaymentId == koreId && t.Uetr != null && t.Uetr != string.Empty)
                .Select(t => t.Uetr)
                .FirstOrDefaultAsync(ct);
            if (!string.IsNullOrEmpty(settlementUetr))
                return Ok(new { koreId, check = "uetr-tracking", uetr = settlementUetr });
            var caseUetr = await _db.SentinelCases
                .Where(c => c.KoreId == koreId && c.Uetr != null && c.Uetr != string.Empty)
                .Select(c => c.Uetr)
                .FirstOrDefaultAsync(ct);
            if (!string.IsNullOrEmpty(caseUetr))
                return Ok(new { koreId, check = "uetr-tracking", uetr = caseUetr });
            return NotFound(new { koreId, check = "uetr-tracking", error = "uetr not tracked" });
        }
<<<<<<< origin/main

=======
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
        // ======================== SWIFT ========================

        /// <summary>GET /api/v1/swift/status</summary>
        [HttpGet("/api/v1/swift/status")]
        public Task<IActionResult> SwiftStatus(CancellationToken ct) => GuardedAsync(async () =>
        {
            var totalBics = await _db.SwiftBicConfigurations.CountAsync(ct);
            var activeBics = await _db.SwiftBicConfigurations.CountAsync(b => b.IsActive, ct);
            var gpiTracked = await _db.SettlementTransactions.CountAsync(t => t.Uetr != null && t.Uetr != string.Empty, ct);
            var inFlight = await _db.SettlementTransactions.CountAsync(t =>
                t.Status != "Settled" && t.Status != "SETTLED" && t.Status != "Completed"
                && t.Status != "Failed" && t.Status != "FAILED", ct);
            return (object)new
            {
                configuredBics = totalBics,
                activeBics,
                gpiTrackedPayments = gpiTracked,
                inFlightSettlements = inFlight
            };
        }, "swift_registry");

        // ======================== Crypto ========================

        /// <summary>GET /api/v1/crypto/treasury</summary>
        [HttpGet("/api/v1/crypto/treasury")]
        public Task<IActionResult> CryptoTreasury(CancellationToken ct) => GuardedAsync(async () =>
        {
            var byChain = await _db.CryptoWallets
                .GroupBy(w => w.ChainId)
                .Select(g => new { chain = g.Key, wallets = g.Count(), active = g.Count(x => x.IsActive) })
                .ToListAsync(ct);
            var txCount = await _db.CryptoTransactions.CountAsync(ct);
            var vaultLinked = await _db.CryptoWallets.CountAsync(w => w.VaultId != null, ct);
            return (object)new
            {
                wallets = byChain.Sum(x => x.wallets),
                activeWallets = byChain.Sum(x => x.active),
                vaultLinked,
                transactions = txCount,
                byChain
            };
        }, "crypto_ledger");

        /// <summary>GET /api/v1/crypto/vaults</summary>
        [HttpGet("/api/v1/crypto/vaults")]
        public Task<IActionResult> CryptoVaults(CancellationToken ct) => GuardedAsync(async () =>
        {
            var vaults = await _db.CryptoWallets
                .Where(w => w.VaultId != null)
                .GroupBy(w => w.VaultId)
                .Select(g => new { vaultId = g.Key, wallets = g.Count(), chains = g.Select(x => x.ChainId).Distinct().Count() })
                .ToListAsync(ct);
            return (object)new { count = vaults.Count, vaults };
        }, "crypto_ledger");

        /// <summary>GET /api/v1/crypto/bridge/status</summary>
        [HttpGet("/api/v1/crypto/bridge/status")]
        public Task<IActionResult> CryptoBridgeStatus(CancellationToken ct) => GuardedAsync(async () =>
        {
            var since24 = DateTime.UtcNow.AddHours(-24);
            var recent = await _db.CryptoTransactions.CountAsync(t => t.CreatedAt >= since24, ct);
            return (object)new { bridge = "enabled", transactions24h = recent };
        }, "crypto_ledger");

        /// <summary>GET /api/v1/crypto/trade</summary>
        [HttpGet("/api/v1/crypto/trade")]
        public Task<IActionResult> CryptoTrade(CancellationToken ct) => GuardedAsync(async () =>
        {
            var recent = await _db.CryptoTransactions
                .OrderByDescending(t => t.CreatedAt)
                .Take(50)
                .Select(t => new { t.TransactionId, t.WalletId, t.TransactionType, t.Symbol, t.Network, t.Amount, t.Status, t.CreatedAt })
                .ToListAsync(ct);
            return (object)new { count = recent.Count, transactions = recent };
        }, "crypto_ledger");

        // ======================== Vaults / treasury / nostro ========================

        /// <summary>GET /api/v1/vaults/positions</summary>
        [HttpGet("/api/v1/vaults/positions")]
        public Task<IActionResult> VaultPositions(CancellationToken ct) => GuardedAsync(async () =>
        {
            var positions = await _db.VaultBalances
                .GroupBy(v => new { v.VaultId, v.Currency })
                .Select(g => new { g.Key.VaultId, g.Key.Currency, available = g.Sum(x => x.AvailableBalance), reserved = g.Sum(x => x.ReservedBalance), updatedAt = g.Max(x => x.UpdatedAt) })
                .ToListAsync(ct);
            return (object)new { count = positions.Count, positions };
        }, "vault_ledger");

        /// <summary>GET /api/v1/treasury/positions</summary>
        [HttpGet("/api/v1/treasury/positions")]
        public Task<IActionResult> TreasuryPositions(CancellationToken ct) => GuardedAsync(async () =>
        {
            var byCurrency = await _db.VaultBalances
                .GroupBy(v => v.Currency)
                .Select(g => new { currency = g.Key, available = g.Sum(x => x.AvailableBalance), reserved = g.Sum(x => x.ReservedBalance) })
                .ToListAsync(ct);
            var openReservations = await _db.TreasuryReservations.CountAsync(r => r.ReleasedAt == null && r.CommittedAt == null, ct);
            return (object)new { byCurrency, openReservations };
        }, "vault_ledger");

        /// <summary>GET /api/v1/treasury/overview</summary>
        [HttpGet("/api/v1/treasury/overview")]
        public Task<IActionResult> TreasuryOverview(CancellationToken ct) => GuardedAsync(async () =>
        {
            var vaults = await _db.VaultBalances.CountAsync(ct);
            var nostro = await _db.NostroAccounts.CountAsync(n => n.IsActive, ct);
            var pendingTransfers = await _db.TreasuryTransfers.CountAsync(t => t.Status == "Pending" || t.Status == "PENDING", ct);
            var liquiditySources = await _db.LiquiditySourceRegistries.CountAsync(ct);
            return (object)new { vaultBalanceRows = vaults, activeNostroAccounts = nostro, pendingTransfers, liquiditySources };
        }, "treasury_ledger");

        /// <summary>GET /api/v1/nostro/positions</summary>
        [HttpGet("/api/v1/nostro/positions")]
        public Task<IActionResult> NostroPositions(CancellationToken ct) => GuardedAsync(async () =>
        {
            var positions = await _db.NostroAccounts
                .Where(n => n.IsActive)
                .GroupBy(n => new { n.BankName, n.Currency })
                .Select(g => new { bank = g.Key.BankName, currency = g.Key.Currency, accounts = g.Count(), balance = g.Sum(x => x.CurrentBalance) })
                .ToListAsync(ct);
            return (object)new { count = positions.Count, positions };
        }, "nostro_ledger");

        // ======================== Cards / bonds / NCD ========================

        /// <summary>GET /api/v1/cards/issuance/summary</summary>
        [HttpGet("/api/v1/cards/issuance/summary")]
        public Task<IActionResult> CardIssuanceSummary(CancellationToken ct) => GuardedAsync(async () =>
        {
            var byStatus = await _db.CardRecords.GroupBy(c => c.Status).Select(g => new { status = g.Key, count = g.Count() }).ToListAsync(ct);
            var byBrand = await _db.CardRecords.GroupBy(c => c.CardBrand).Select(g => new { brand = g.Key, count = g.Count() }).ToListAsync(ct);
            var byType = await _db.CardRecords.GroupBy(c => c.CardType).Select(g => new { type = g.Key, count = g.Count() }).ToListAsync(ct);
            return (object)new { total = byStatus.Sum(x => x.count), byStatus, byBrand, byType };
        }, "card_ledger");

        /// <summary>GET /api/v1/cards/issue</summary>
        [HttpGet("/api/v1/cards/issue")]
        public Task<IActionResult> CardIssueInfo(CancellationToken ct) => GuardedAsync(async () =>
        {
            var pairings = await _db.CardVaultPairings.CountAsync(ct);
            var issued = await _db.CardRecords.CountAsync(c => c.Status == "ACTIVE", ct);
            return (object)new { issued, vaultPairings = pairings };
        }, "card_ledger");

        /// <summary>GET /api/v1/bonds</summary>
        [HttpGet("/api/v1/bonds")]
        public Task<IActionResult> Bonds(CancellationToken ct) => GuardedAsync(async () =>
        {
            var byType = await _db.BondRecords.GroupBy(b => b.BondType).Select(g => new { type = g.Key, count = g.Count(), faceValue = g.Sum(x => x.FaceValue) }).ToListAsync(ct);
            var byStatus = await _db.BondRecords.GroupBy(b => b.Status).Select(g => new { status = g.Key, count = g.Count() }).ToListAsync(ct);
            return (object)new { total = byType.Sum(x => x.count), byType, byStatus };
        }, "bond_ledger");

        /// <summary>GET /api/v1/bonds/yield-curves</summary>
        [HttpGet("/api/v1/bonds/yield-curves")]
        public Task<IActionResult> BondYieldCurves(CancellationToken ct) => GuardedAsync(async () =>
        {
            var rows = await _db.BondRecords
                .GroupBy(b => b.BondType)
                .Select(g => new { type = g.Key, instruments = g.Count(), faceValue = g.Sum(x => x.FaceValue), earliestMaturity = g.Min(x => x.MaturityDate), latestMaturity = g.Max(x => x.MaturityDate) })
                .ToListAsync(ct);
            return (object)new { curves = rows };
        }, "bond_ledger");

        /// <summary>GET /api/v1/ncd/portfolio and /api/v1/ncds</summary>
        [HttpGet("/api/v1/ncd/portfolio")]
        [HttpGet("/api/v1/ncds")]
        public Task<IActionResult> NcdPortfolio(CancellationToken ct) => GuardedAsync(async () =>
        {
            var ncds = await _db.BondRecords
                .Where(b => b.BondType == "NCD")
                .Select(b => new { b.BondId, b.FaceValue, b.Currency, b.Counterparty, b.Status, b.IssueDate, b.MaturityDate })
                .ToListAsync(ct);
            return (object)new { count = ncds.Count, totalFaceValue = ncds.Sum(x => x.FaceValue), instruments = ncds };
        }, "bond_ledger");

        // ======================== Accounts / identity / tenants ========================

        /// <summary>GET /api/v1/accounts/migrations</summary>
        [HttpGet("/api/v1/accounts/migrations")]
        public Task<IActionResult> AccountMigrations(CancellationToken ct) => GuardedAsync(async () =>
        {
            var total = await _db.UserMigrationHistory.CountAsync(ct);
            var kycPassed = await _db.UserMigrationHistory.CountAsync(u => u.KycAmlPassed, ct);
            var recent = await _db.UserMigrationHistory.OrderByDescending(u => u.StartedAt).Take(20)
                .Select(u => new { u.MigrationId, u.Status, u.Stage, u.StartedAt, u.CompletedAt, u.KycAmlPassed, u.OfacScreeningPassed }).ToListAsync(ct);
            return (object)new { total, kycPassed, recent };
        }, "migration_ledger");

        /// <summary>GET /api/v1/tenants</summary>
        [HttpGet("/api/v1/tenants")]
        public Task<IActionResult> Tenants(CancellationToken ct) => GuardedAsync(async () =>
        {
            var byType = await _db.ProductionUsers.GroupBy(u => u.UserType).Select(g => new { type = g.Key, count = g.Count(), active = g.Count(x => x.IsActive) }).ToListAsync(ct);
            return (object)new { total = byType.Sum(x => x.count), byType };
        }, "user_ledger");

        /// <summary>GET /api/v1/identity/status</summary>
        [HttpGet("/api/v1/identity/status")]
        public Task<IActionResult> IdentityStatus(CancellationToken ct) => GuardedAsync(async () =>
        {
            var koreIds = await _db.QgmKoreIds.CountAsync(ct);
            var users = await _db.ProductionUsers.CountAsync(u => u.IsActive, ct);
            var verified = await _db.ProductionUsers.CountAsync(u => u.ComplianceVerified, ct);
            return (object)new { koreIds, activeUsers = users, complianceVerified = verified };
        }, "identity_ledger");

        // ======================== Audit / fleet / ops ========================

        /// <summary>GET /api/v1/audit/events?limit=50</summary>
        [HttpGet("/api/v1/audit/events")]
        public Task<IActionResult> AuditEventsFeed([FromQuery] int limit = 50, CancellationToken ct = default) => GuardedAsync(async () =>
        {
            var take = Math.Clamp(limit, 1, 500);
            var events = await _db.AuditEvents.OrderByDescending(e => e.CreatedAt).Take(take)
                .Select(e => new { e.EventType, e.EntityType, e.Action, e.CreatedAt }).ToListAsync(ct);
            return (object)new { count = events.Count, events };
        }, "audit_ledger");

        /// <summary>GET /api/v1/fleet/topology</summary>
        [HttpGet("/api/v1/fleet/topology")]
        public Task<IActionResult> FleetTopology(CancellationToken ct) => GuardedAsync(async () =>
        {
            var institutions = await _db.FabricInstitutionTopologies.CountAsync(ct);
            var triggers = await _db.KRPTTriggers.CountAsync(ct);
            var queues = await _db.KRPTQueue.CountAsync(q => q.Status == "pending", ct);
            return (object)new { institutions, triggers, pendingQueue = queues };
        }, "fabric_topology");

        /// <summary>GET /api/v1/fleet/bots</summary>
        [HttpGet("/api/v1/fleet/bots")]
        public Task<IActionResult> FleetBots(CancellationToken ct) => GuardedAsync(async () =>
        {
            var triggers = await _db.KRPTTriggers
                .Select(t => new { t.TriggerId, t.Name, t.TriggerType, t.Severity, t.FireCount, t.LastFiredAt })
                .ToListAsync(ct);
            return (object)new { count = triggers.Count, agents = triggers };
        }, "krpt_registry");

        /// <summary>GET /api/v1/fleet/heartbeats</summary>
        [HttpGet("/api/v1/fleet/heartbeats")]
        public Task<IActionResult> FleetHeartbeats(CancellationToken ct) => GuardedAsync(async () =>
        {
            var since = DateTime.UtcNow.AddHours(-1);
            var events = await _db.KRPTEvents.Where(e => e.RaisedAtUtc >= since)
                .GroupBy(e => e.EventType).Select(g => new { type = g.Key, count = g.Count(), last = g.Max(x => x.RaisedAtUtc) }).ToListAsync(ct);
            return (object)new { windowMinutes = 60, sources = events };
        }, "krpt_events");

        /// <summary>GET /api/v1/runbooks/status</summary>
        [HttpGet("/api/v1/runbooks/status")]
        public Task<IActionResult> RunbooksStatus(CancellationToken ct) => GuardedAsync(async () =>
        {
            var byStatus = await _db.KRPTQueue.GroupBy(q => q.Status).Select(g => new { status = g.Key, count = g.Count() }).ToListAsync(ct);
            return (object)new { byStatus };
        }, "krpt_queue");

        /// <summary>GET /api/v1/launch/check</summary>
        [HttpGet("/api/v1/launch/check")]
        public Task<IActionResult> LaunchCheck(CancellationToken ct) => GuardedAsync(async () =>
        {
            var canConnect = await _db.Database.CanConnectAsync(ct);
            var pendingQueue = await _db.KRPTQueue.CountAsync(q => q.Status == "pending", ct);
            var unposted = await _db.SettlementTransactions.CountAsync(t => !t.GlPosted, ct);
            return (object)new { databaseConnected = canConnect, pendingQueue, glUnposted = unposted, checksPassed = canConnect };
        }, "live_probe");

        /// <summary>GET /api/v1/ops/pnr/status — DB/KRPT probe; canonical PNR gate status is served by KoreOps.PNR.Module PnrGoLiveController at /api/v1/pnr/go-live/status</summary>
        [HttpGet("/api/v1/ops/pnr/status")]
        public Task<IActionResult> PnrGoLiveStatus(CancellationToken ct) => GuardedAsync(async () =>
        {
            var canConnect = await _db.Database.CanConnectAsync(ct);
            var pendingQueue = await _db.KRPTQueue.CountAsync(q => q.Status == "pending", ct);
            return (object)new { databaseConnected = canConnect, pendingQueue, state = canConnect ? "READY" : "DEGRADED" };
        }, "live_probe");

        // ======================== Chain / blockchain ========================

        /// <summary>GET /api/v1/korechain/status</summary>
        [HttpGet("/api/v1/korechain/status")]
        public Task<IActionResult> KoreChainStatus(CancellationToken ct) => GuardedAsync(async () =>
        {
            var networks = await _db.KoreNetworks.CountAsync(ct);
            var currents = await _db.KoreNetworkCurrents.CountAsync(ct);
            var snapshot = await _db.ULLSnapshots.OrderByDescending(s => s.SnapshotAt).Select(s => new { s.SnapshotAt, s.UllValue }).FirstOrDefaultAsync(ct);
            return (object)new { networks, currents, latestUllSnapshot = snapshot };
        }, "chain_ledger");

        /// <summary>GET /api/v1/blockchain/status</summary>
        [HttpGet("/api/v1/blockchain/status")]
        public Task<IActionResult> BlockchainStatus(CancellationToken ct) => GuardedAsync(async () =>
        {
            var latest = await _db.ULLSnapshots.OrderByDescending(s => s.SnapshotAt)
                .Select(s => new { s.SnapshotAt, s.UllValue, s.Aggregated }).FirstOrDefaultAsync(ct);
            var anchors = await _db.KoreIdAnchors.CountAsync(ct);
            return (object)new { latestUllSnapshot = latest, koreIdAnchors = anchors };
        }, "chain_ledger");

        // ======================== Infra status ========================

        /// <summary>GET /api/v1/bridges/status</summary>
        [HttpGet("/api/v1/bridges/status")]
        public Task<IActionResult> BridgesStatus(CancellationToken ct) => GuardedAsync(async () =>
        {
            var vaultLinked = await _db.CryptoWallets.CountAsync(w => w.VaultId != null, ct);
            return (object)new { bridgeWallets = vaultLinked, state = vaultLinked > 0 ? "LINKED" : "NO_VAULT_LINKED_WALLETS" };
        }, "crypto_ledger");

        /// <summary>GET /api/v1/gateways/status</summary>
        [HttpGet("/api/v1/gateways/status")]
        public Task<IActionResult> GatewaysStatus(CancellationToken ct) => GuardedAsync(async () =>
        {
            var institutions = await _db.FabricInstitutionTopologies.CountAsync(ct);
            var nostro = await _db.NostroAccounts.CountAsync(n => n.IsActive, ct);
            return (object)new { institutions, activeNostroGateways = nostro };
        }, "fabric_topology");

        /// <summary>GET /api/v1/signalr/broadcast</summary>
        [HttpGet("/api/v1/signalr/broadcast")]
        public IActionResult SignalrBroadcastInfo() => Ok(Envelope(false, "no_broadcast_registry", new { channels = Array.Empty<string>(), note = "live broadcast state is held in-process by SignalR hubs" }));

        /// <summary>GET /api/v1/stablecoins/reserves</summary>
        [HttpGet("/api/v1/stablecoins/reserves")]
        public Task<IActionResult> StablecoinReserves(CancellationToken ct) => GuardedAsync(async () =>
        {
            var wallets = await _db.CryptoWallets.CountAsync(w => w.IsActive, ct);
            return (object)new { activeWallets = wallets, reserves = Array.Empty<object>(), note = "no reserve attestations recorded" };
        }, "crypto_ledger");

        // ======================== Trading (no backing feed) ========================

        /// <summary>GET /api/v1/trading/market-data</summary>
        [HttpGet("/api/v1/trading/market-data")]
        public IActionResult TradingMarketData() => Ok(Envelope(false, "no_market_feed", new { instruments = Array.Empty<object>(), note = "no market data feed wired to this API" }));

        /// <summary>GET /api/v1/trading/order-book</summary>
        [HttpGet("/api/v1/trading/order-book")]
        public IActionResult TradingOrderBook() => Ok(Envelope(false, "no_matching_engine", new { bids = Array.Empty<object>(), asks = Array.Empty<object>() }));

        /// <summary>GET /api/v1/trading/positions</summary>
        [HttpGet("/api/v1/trading/positions")]
        public IActionResult TradingPositions() => Ok(Envelope(false, "no_positions_ledger", new { positions = Array.Empty<object>() }));
    }
}
