using System;
using System.Data.Common;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Fabric.Data.Data;
using KoreNet.API.Messaging;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Ledger pipeline monitoring endpoint consumed by Inspector Gadget and ops dashboards.
    /// GET /api/v1/ledger/monitoring
    /// Read-only aggregate counts over the Fabric settlement/ledger stores.
    /// Anonymous so fleet agents can poll without minting a token; exposes counts only.
    /// Version: 7.7.7
    /// </summary>
    [ApiController]
    [Route("api/v1/ledger")]
    public class LedgerMonitoringController : ControllerBase
    {
        private readonly FabricDbContext _dbContext;
        private readonly IConfiguration _configuration;
        private readonly ILogger<LedgerMonitoringController> _logger;
        private readonly IEventPublisher _eventPublisher;

        public LedgerMonitoringController(
            FabricDbContext dbContext,
            IConfiguration configuration,
            ILogger<LedgerMonitoringController> logger,
            IEventPublisher eventPublisher)
        {
            _dbContext = dbContext;
            _configuration = configuration;
            _logger = logger;
            _eventPublisher = eventPublisher;
        }

        /// <summary>
        /// Ledger finality snapshot over ledger_finality.transactions.
        /// GET /api/v1/ledger/finality
        /// Counts only. Like /monitoring this fails closed: a query failure returns 503
        /// rather than zeros, because a zero finality count is a material claim.
        /// </summary>
        [HttpGet("finality")]
        [AllowAnonymous]
        public async Task<IActionResult> GetFinality(CancellationToken ct = default)
        {
            var correlationId = Request.Headers["X-Correlation-Id"].FirstOrDefault()
                ?? HttpContext.TraceIdentifier
                ?? Guid.NewGuid().ToString("N");

            const string sql =
                "SELECT COUNT(*) AS total, " +
                "SUM(CASE WHEN SettledAt IS NOT NULL THEN 1 ELSE 0 END) AS settled, " +
                "SUM(CASE WHEN PostedAt IS NOT NULL THEN 1 ELSE 0 END) AS posted, " +
                "SUM(CASE WHEN AvailableAt IS NOT NULL THEN 1 ELSE 0 END) AS available, " +
                "SUM(CASE WHEN SpendableAt IS NOT NULL THEN 1 ELSE 0 END) AS spendable, " +
                "SUM(CASE WHEN IsInViolation = 1 THEN 1 ELSE 0 END) AS inViolation, " +
                "SUM(CASE WHEN IsFrozen = 1 THEN 1 ELSE 0 END) AS frozen, " +
                "SUM(CASE WHEN LickSignature IS NULL OR LickSignature = '' THEN 1 ELSE 0 END) AS unsigned, " +
                "SUM(CASE WHEN StateChainHash IS NULL OR StateChainHash = '' THEN 1 ELSE 0 END) AS missingChainHash, " +
                "COUNT(DISTINCT Uetr) AS distinctUetrs " +
                "FROM ledger_finality.transactions";

            try
            {
                var conn = _dbContext.Database.GetDbConnection();
                if (conn.State != System.Data.ConnectionState.Open)
                    await conn.OpenAsync(ct);
                try
                {
                    await using var cmd = conn.CreateCommand();
                    cmd.CommandText = sql;
                    await using var reader = await cmd.ExecuteReaderAsync(ct);
                    if (!await reader.ReadAsync(ct))
                        throw new InvalidOperationException("finality aggregate returned no row");

                    long Read(string name)
                    {
                        var value = reader[name];
                        return value == null || value == DBNull.Value ? 0 : Convert.ToInt64(value);
                    }

                    var total = Read("total");
                    var settled = Read("settled");
                    var inViolation = Read("inViolation");
                    var frozen = Read("frozen");
                    var unsigned = Read("unsigned");
                    var missingChainHash = Read("missingChainHash");

                    return Ok(new
                    {
                        source = "ledger_finality.transactions",
                        total,
                        settled,
                        posted = Read("posted"),
                        available = Read("available"),
                        spendable = Read("spendable"),
                        notSettled = total - settled,
                        inViolation,
                        frozen,
                        unsigned,
                        missingChainHash,
                        distinctUetrs = Read("distinctUetrs"),
                        finalityIntegrityClean = total > 0 && inViolation == 0 && frozen == 0
                            && unsigned == 0 && missingChainHash == 0,
                        correlationId,
                        timestamp = DateTime.UtcNow.ToString("O")
                    });
                }
                finally
                {
                    await conn.CloseAsync();
                }
            }
            catch (Exception ex) when (ex is not OperationCanceledException)
            {
                _logger.LogError(ex, "Ledger finality query failed. CorrelationId: {CorrelationId}", correlationId);
                try
                {
                    await _eventPublisher.PublishAsync("korenet-settlement-errors", new
                    {
                        correlationId,
                        severity = "HIGH",
                        source = "ledger-monitoring-controller",
                        timestamp = DateTime.UtcNow,
                        error = new { code = "FINALITY_QUERY_FAILED", message = ex.Message, category = "settlement" }
                    }, ct);
                }
                catch (Exception publishEx)
                {
                    _logger.LogError(publishEx, "{CorrelationId} Failed to publish finality error", correlationId);
                }
                return StatusCode(503, new { error = "FINALITY_UNAVAILABLE", correlationId });
            }
        }

        /// <summary>Authenticated MCP reporting shares the live pipeline counters.</summary>
        [HttpGet("reporting/snapshot")]
        [Authorize]
        public Task<IActionResult> GetReportingSnapshot(CancellationToken ct = default)
            => GetMonitoring(ct);

        /// <summary>
        /// Ledger monitoring snapshot.
        /// Returns posted/settled/synced/anchored/verified counts plus compliance,
        /// schema-reject and beneficiary-mapping counters and an overall health flag.
        /// </summary>
        [HttpGet("monitoring")]
        [AllowAnonymous]
        public async Task<IActionResult> GetMonitoring(CancellationToken ct = default)
        {
            var correlationId = Request.Headers["X-Correlation-Id"].FirstOrDefault()
                ?? HttpContext.TraceIdentifier
                ?? Guid.NewGuid().ToString("N");

            long postedCount, settledCount, syncedCount, anchoredCount, verifiedCount,
                 complianceBlockedCount, schemaRejectCount, beneficiaryUnmappedCount;

            try
            {
                var conn = _dbContext.Database.GetDbConnection();
                if (conn.State != System.Data.ConnectionState.Open)
                    await conn.OpenAsync(ct);

                try
                {
                    postedCount = await CountAsync(conn,
                        "SELECT COUNT(*) FROM fabric.settlement_transactions WHERE gl_posted = 1", ct);
                    settledCount = await CountAsync(conn,
                        "SELECT COUNT(*) FROM fabric.settlement_transactions WHERE settled_at IS NOT NULL", ct);
                    syncedCount = await CountAsync(conn,
                        "SELECT COUNT(*) FROM fabric.settlement_transactions WHERE reconciled_at IS NOT NULL", ct);
                    anchoredCount = await CountAsync(conn,
                        "SELECT COUNT(*) FROM fabric.kore_id_anchors", ct);
                    verifiedCount = await CountAsync(conn,
                        "SELECT COUNT(*) FROM fabric.fabric_ledger_reconciliations", ct);
                    complianceBlockedCount = await CountAsync(conn,
                        "SELECT COUNT(*) FROM certification.compliance_violations", ct);
                    schemaRejectCount = await CountAsync(conn,
                        "SELECT COUNT(*) FROM dbo.mlg_rejections", ct);
                    beneficiaryUnmappedCount = await CountAsync(conn,
                        "SELECT COUNT(*) FROM fabric.settlement_transactions " +
                        "WHERE account_number IS NULL OR LTRIM(RTRIM(account_number)) = ''", ct);
                }
                finally
                {
                    await conn.CloseAsync();
                }
            }
            catch (Exception ex) when (ex is not OperationCanceledException)
            {
                _logger.LogError(ex, "Ledger monitoring unavailable. CorrelationId: {CorrelationId}", correlationId);
                try
                {
                    await _eventPublisher.PublishAsync("korenet-settlement-errors", new
                    {
                        correlationId,
                        severity = "HIGH",
                        source = "ledger-monitoring-controller",
                        timestamp = DateTime.UtcNow,
                        error = new { code = "LEDGER_COUNTERS_UNAVAILABLE", category = "settlement" }
                    }, ct);
                }
                catch (Exception publishEx) when (publishEx is not OperationCanceledException)
                {
                    _logger.LogError(publishEx, "{CorrelationId} Failed to publish monitoring error", correlationId);
                }
                return StatusCode(503, new { error = "LEDGER_COUNTERS_UNAVAILABLE", correlationId });
            }

            var ledgerHealthy = postedCount > 0 && settledCount > 0;

            return Ok(new
            {
                postedCount,
                settledCount,
                syncedCount,
                anchoredCount,
                verifiedCount,
                complianceBlockedCount,
                schemaRejectCount,
                beneficiaryUnmappedCount,
                ledgerHealthy,
                healthy = ledgerHealthy,
                ledgerHealthyState = "REPORTED",
                correlationId,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        private static async Task<long> CountAsync(DbConnection conn, string sql, CancellationToken ct)
        {
            await using var cmd = conn.CreateCommand();
            cmd.CommandText = sql;
            var result = await cmd.ExecuteScalarAsync(ct);
            if (result is null || result is DBNull)
                throw new InvalidOperationException("Required ledger count is unavailable");
            return Convert.ToInt64(result);
        }
    }
}
