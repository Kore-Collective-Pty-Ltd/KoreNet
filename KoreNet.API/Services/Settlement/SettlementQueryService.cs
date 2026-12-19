using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services.Settlement
{
    /// <summary>
    /// Read-only settlement reporting backed by the Fabric data layer
    /// (<see cref="FabricDbContext.SettlementTransactions"/> over the PostgreSQL
    /// <c>settlement_transactions</c> table). Replaces the previous raw-Dapper
    /// queries that referenced columns (corridor, settlement_status,
    /// settlement_exceptions) which do not exist in the real schema.
    /// </summary>
    public interface ISettlementQueryService
    {
        Task<object> GetTotalsAsync(string? window, string? currency, CancellationToken ct = default);
        Task<object> GetPendingAsync(string? window, CancellationToken ct = default);
        Task<object> GetExceptionsAsync(string? window, CancellationToken ct = default);
        Task<object> GetReconciliationAsync(string? window, CancellationToken ct = default);
        Task<object> GetSlaAsync(string? window, CancellationToken ct = default);
    }

    public sealed class SettlementQueryService : ISettlementQueryService
    {
        private readonly FabricDbContext _db;
        private readonly ILogger<SettlementQueryService> _logger;

        // Status values that represent a completed settlement (case-insensitive).
        private static readonly string[] SettledStatuses =
            { "settled", "posted", "completed", "settled_confirmed", "final_settled" };

        public SettlementQueryService(FabricDbContext db, ILogger<SettlementQueryService> logger)
        {
            _db = db;
            _logger = logger;
        }

        public async Task<object> GetTotalsAsync(string? window, string? currency, CancellationToken ct = default)
        {
            var (from, to) = ParseWindow(window);

            var query = _db.SettlementTransactions.AsNoTracking()
                .Where(t => t.CreatedAt >= from && t.CreatedAt <= to);
            if (!string.IsNullOrWhiteSpace(currency))
            {
                var cur = currency.ToUpperInvariant();
                query = query.Where(t => t.Currency.ToUpper() == cur);
            }

            var grouped = await query
                .GroupBy(t => new { t.Currency, t.Status })
                .Select(g => new
                {
                    currency = g.Key.Currency,
                    status = g.Key.Status,
                    totalAmount = g.Sum(x => x.Amount),
                    txCount = g.Count(),
                    windowOpen = g.Min(x => x.CreatedAt),
                    windowClose = g.Max(x => x.CreatedAt)
                })
                .OrderByDescending(r => r.totalAmount)
                .ToListAsync(ct);

            var byCurrency = grouped
                .GroupBy(r => r.currency)
                .Select(g => new { currency = g.Key, totalAmount = g.Sum(x => x.totalAmount), txCount = g.Sum(x => x.txCount) })
                .OrderByDescending(x => x.totalAmount)
                .ToList();

            return new
            {
                window = window ?? "all",
                windowFrom = from,
                windowTo = to,
                grandTotalAmount = grouped.Sum(r => r.totalAmount),
                grandTotalCount = grouped.Sum(r => r.txCount),
                byCurrency,
                totals = grouped
            };
        }

        public async Task<object> GetPendingAsync(string? window, CancellationToken ct = default)
        {
            var (from, to) = ParseWindow(window);
            var now = DateTime.UtcNow;

            // Pending = created in window, not settled and not cancelled.
            var pending = await _db.SettlementTransactions.AsNoTracking()
                .Where(t => t.CreatedAt >= from && t.CreatedAt <= to && t.SettledAt == null
                            && t.Status.ToUpper() != "CANCELLED"
                            && t.Status.ToUpper() != "CANCELED")
                .Select(t => new { t.CreatedAt, t.Amount, t.Currency })
                .ToListAsync(ct);

            object Bucket(Func<double, bool> pred) => new
            {
                count = pending.Count(p => pred((now - p.CreatedAt).TotalHours)),
                amount = pending.Where(p => pred((now - p.CreatedAt).TotalHours)).Sum(p => p.Amount)
            };

            return new
            {
                window = window ?? "all",
                windowFrom = from,
                windowTo = to,
                totalPending = pending.Count,
                totalPendingAmount = pending.Sum(p => p.Amount),
                agingBuckets = new
                {
                    under1h = Bucket(h => h < 1),
                    h1to4 = Bucket(h => h >= 1 && h < 4),
                    h4to24 = Bucket(h => h >= 4 && h < 24),
                    over24h = Bucket(h => h >= 24)
                }
            };
        }

        public async Task<object> GetExceptionsAsync(string? window, CancellationToken ct = default)
        {
            var (from, to) = ParseWindow(window);

            // Reconciled rows (reconciled_at set) are resolved — their last_error /
            // retry_count are historical residue, not open exceptions.
            var rows = await _db.SettlementTransactions.AsNoTracking()
                .Where(t => t.CreatedAt >= from && t.CreatedAt <= to
                            && t.ReconciledAt == null
                            && (t.LastError != null || t.RetryCount > 0))
                .Select(t => new { t.LastError, t.RetryCount, t.CreatedAt, t.Amount, t.Currency })
                .ToListAsync(ct);

            var byType = rows
                .GroupBy(r => string.IsNullOrWhiteSpace(r.LastError) ? "RETRY_PENDING" : r.LastError!)
                .Select(g => new
                {
                    type = g.Key,
                    count = g.Count(),
                    amount = g.Sum(x => x.Amount),
                    oldest = g.Min(x => x.CreatedAt)
                })
                .OrderByDescending(x => x.count)
                .ToList();

            return new
            {
                window = window ?? "all",
                windowFrom = from,
                windowTo = to,
                totalExceptions = rows.Count,
                exceptions = byType
            };
        }

        public async Task<object> GetReconciliationAsync(string? window, CancellationToken ct = default)
        {
            var (from, to) = ParseWindow(window);

            var rows = await _db.SettlementTransactions.AsNoTracking()
                .Where(t => t.CreatedAt >= from && t.CreatedAt <= to)
                .Select(t => new { t.Amount, t.SettledAt, t.PostedAt, t.ReconciledAt })
                .ToListAsync(ct);

            var total = rows.Count;
            var totalAmount = rows.Sum(x => x.Amount);
            var settled = rows.Count(x => x.SettledAt != null);
            var posted = rows.Count(x => x.PostedAt != null);
            var reconciled = rows.Count(x => x.ReconciledAt != null);
            var settledNotReconciled = rows.Count(x => x.SettledAt != null && x.ReconciledAt == null);

            return new
            {
                window = window ?? "all",
                windowFrom = from,
                windowTo = to,
                total,
                totalAmount,
                settled,
                posted,
                reconciled,
                unreconciled = settledNotReconciled,
                reconciliationRate = settled == 0 ? 1.0 : Math.Round((double)reconciled / settled, 4)
            };
        }

        public async Task<object> GetSlaAsync(string? window, CancellationToken ct = default)
        {
            var (from, to) = ParseWindow(window);

            var rows = await _db.SettlementTransactions.AsNoTracking()
                .Where(t => t.CreatedAt >= from && t.CreatedAt <= to)
                .Select(t => new { t.SettledAt, t.PostedAt })
                .ToListAsync(ct);

            var total = rows.Count;
            var settled = rows.Count(x => x.SettledAt != null);
            var posted = rows.Count(x => x.PostedAt != null);
            var breached = rows.Count(x => x.SettledAt == null);

            return new
            {
                window = window ?? "all",
                windowFrom = from,
                windowTo = to,
                total,
                settled,
                posted,
                breached,
                slaCompliance = total == 0 ? 1.0 : Math.Round((double)settled / total, 4),
                target = 0.99
            };
        }

        /// <summary>
        /// Resolve a window keyword to a UTC (from, to) range. Defaults to all-time
        /// so cumulative dashboards reflect real totals rather than an empty "today".
        /// </summary>
        private static (DateTime from, DateTime to) ParseWindow(string? window)
        {
            var w = window?.Trim().ToLowerInvariant();

            // ISO-8601 interval form "2026-06-21T00:00:00Z/P1D" or "<start>/<end>".
            if (!string.IsNullOrEmpty(w) && w.Contains('/'))
            {
                var parts = window!.Split('/', 2);
                if (DateTime.TryParse(parts[0], null, System.Globalization.DateTimeStyles.AdjustToUniversal | System.Globalization.DateTimeStyles.AssumeUniversal, out var start))
                {
                    var end = DateTime.UtcNow;
                    if (parts.Length == 2 && !string.IsNullOrWhiteSpace(parts[1]))
                    {
                        if (DateTime.TryParse(parts[1], null, System.Globalization.DateTimeStyles.AdjustToUniversal | System.Globalization.DateTimeStyles.AssumeUniversal, out var explicitEnd))
                        {
                            end = explicitEnd;
                        }
                        else
                        {
                            // ISO-8601 duration (e.g. "P1D", "PT1H").
                            try { end = start.Add(System.Xml.XmlConvert.ToTimeSpan(parts[1])); }
                            catch { end = DateTime.UtcNow; }
                        }
                    }
                    return (start, end);
                }
            }

            return w switch
            {
                "today" => (DateTime.UtcNow.Date, DateTime.UtcNow),
                "24h" => (DateTime.UtcNow.AddHours(-24), DateTime.UtcNow),
                "yesterday" => (DateTime.UtcNow.Date.AddDays(-1), DateTime.UtcNow.Date),
                "week" or "7d" => (DateTime.UtcNow.AddDays(-7), DateTime.UtcNow),
                "month" or "30d" => (DateTime.UtcNow.AddDays(-30), DateTime.UtcNow),
                "year" or "365d" => (DateTime.UtcNow.AddDays(-365), DateTime.UtcNow),
                "all" or null or "" => (new DateTime(2000, 1, 1, 0, 0, 0, DateTimeKind.Utc), DateTime.UtcNow.AddDays(1)),
                _ => (new DateTime(2000, 1, 1, 0, 0, 0, DateTimeKind.Utc), DateTime.UtcNow.AddDays(1))
            };
        }
    }
}
