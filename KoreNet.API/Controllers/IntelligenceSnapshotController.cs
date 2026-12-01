using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Fabric.Data.Data;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Read-only intelligence snapshot feeds consumed by the omega30 intelligence
    /// services (sanctions screening and AML transaction monitoring). Both endpoints
    /// are SHADOW-MODE: they expose screening/monitoring views only and never move
    /// money, block, hold, or freeze anything.
    ///
    /// GET /api/v1/sanc/snapshot — parties (active beneficiaries) + watchlist
    ///   (OFAC SDN / UN SC consolidated / EU consolidated, cached by
    ///   <see cref="SanctionsWatchlistFeed"/>; seed list when live sources are down).
    /// GET /api/v1/aml/snapshot — monitoring subjects grouped from settlement
    ///   transactions over a trailing window, with per-transaction detail.
    /// </summary>
    [ApiController]
    [Route("api/v1")]
    [Authorize]
    public class IntelligenceSnapshotController : ControllerBase
    {
        private const int MaxParties = 500;
        private const int AmlWindowDays = 30;
        private const int MaxTransactions = 10000;
        private const int MaxSubjects = 200;

        private readonly FabricDbContext _db;
        private readonly SanctionsWatchlistFeed _watchlistFeed;
        private readonly ILogger<IntelligenceSnapshotController> _logger;

        public IntelligenceSnapshotController(
            FabricDbContext db,
            SanctionsWatchlistFeed watchlistFeed,
            ILogger<IntelligenceSnapshotController> logger)
        {
            _db = db;
            _watchlistFeed = watchlistFeed;
            _logger = logger;
        }

        /// <summary>
        /// Sanctions screening snapshot: screenable parties plus the current
        /// watchlist. Consumed by omega30-sanctions-intelligence.
        /// </summary>
        [HttpGet("sanc/snapshot")]
        public async Task<IActionResult> GetSanctionsSnapshot(CancellationToken ct = default)
        {
            try
            {
                var beneficiaries = await _db.Beneficiaries
                    .AsNoTracking()
                    .Where(b => b.IsActive)
                    .OrderByDescending(b => b.CreatedAt)
                    .Take(MaxParties)
                    .ToListAsync(ct);

                var parties = beneficiaries
                    .Where(b => !string.IsNullOrWhiteSpace(b.BeneficiaryName))
                    .Select(b => new
                    {
                        id = b.BeneficiaryId,
                        name = b.BeneficiaryName,
                        country = b.CountryCode ?? string.Empty,
                        identifiers = new[] { b.KoreId, b.Iban, b.SwiftCode }
                            .Where(i => !string.IsNullOrWhiteSpace(i))
                            .Cast<string>()
                            .ToArray()
                    })
                    .ToList();

                var watchlist = await _watchlistFeed.GetEntriesAsync(ct);

                _logger.LogInformation(
                    "sanc.snapshot served: {PartyCount} parties, {WatchlistCount} watchlist entries",
                    parties.Count, watchlist.Count);

                return Ok(new
                {
                    parties,
                    watchlist = watchlist.Select(w => new
                    {
                        id = w.Id,
                        name = w.Name,
                        source = w.Source,
                        program = w.Program,
                        country = w.Country,
                        aliases = w.Aliases
                    }),
                    capturedAt = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "sanc.snapshot failed");
                return StatusCode(503, new { error = "snapshot_unavailable" });
            }
        }

        /// <summary>
        /// AML monitoring snapshot: subjects (accounts grouped from settlement
        /// transactions) with their trailing-window transaction detail.
        /// Consumed by omega30-aml-intelligence.
        /// </summary>
        [HttpGet("aml/snapshot")]
        public async Task<IActionResult> GetAmlSnapshot(CancellationToken ct = default)
        {
            try
            {
                var since = DateTime.UtcNow.AddDays(-AmlWindowDays);
                var transactions = await _db.SettlementTransactions
                    .AsNoTracking()
                    .Where(t => t.CreatedAt >= since)
                    .OrderBy(t => t.CreatedAt)
                    .Take(MaxTransactions)
                    .Select(t => new
                    {
                        t.PaymentId,
                        t.Amount,
                        t.Currency,
                        t.CustomerId,
                        t.CustomerName,
                        t.BankName,
                        t.CreatedAt
                    })
                    .ToListAsync(ct);

                var windowStart = transactions.Count > 0
                    ? transactions.Min(t => t.CreatedAt)
                    : since;

                var subjects = transactions
                    .GroupBy(t => string.IsNullOrWhiteSpace(t.CustomerId)
                        ? (t.CustomerName ?? "unknown")
                        : t.CustomerId!)
                    .OrderByDescending(g => g.Count())
                    .Take(MaxSubjects)
                    .Select(g => new
                    {
                        account = g.Key,
                        riskRating = "unrated",
                        muleLinks = 0,
                        transactions = g.Select(t => new
                        {
                            id = t.PaymentId,
                            counterparty = t.BankName
                                ?? t.CustomerName
                                ?? "unknown",
                            amount = t.Amount,
                            direction = "debit",
                            day = Math.Max(0, (t.CreatedAt - windowStart).Days),
                            country = "unknown"
                        }).ToList()
                    })
                    .ToList();

                _logger.LogInformation(
                    "aml.snapshot served: {SubjectCount} subjects, {TransactionCount} transactions",
                    subjects.Count, transactions.Count);

                return Ok(new
                {
                    subjects,
                    capturedAt = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "aml.snapshot failed");
                return StatusCode(503, new { error = "snapshot_unavailable" });
            }
        }
    }
}
