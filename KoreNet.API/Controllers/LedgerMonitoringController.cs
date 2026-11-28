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

        public LedgerMonitoringController(
            FabricDbContext dbContext,
            IConfiguration configuration,
            ILogger<LedgerMonitoringController> logger)
        {
            _dbContext = dbContext;
            _configuration = configuration;
            _logger = logger;
        }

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

            var dbHealthy = false;
            long postedCount = 0, settledCount = 0, syncedCount = 0, anchoredCount = 0,
                 verifiedCount = 0, complianceBlockedCount = 0, schemaRejectCount = 0,
                 beneficiaryUnmappedCount = 0;

            try
            {
                var conn = _dbContext.Database.GetDbConnection();
                if (conn.State != System.Data.ConnectionState.Open)
                    await conn.OpenAsync(ct);

                try
                {
                    postedCount = await CountAsync(conn,
                        "SELECT COUNT(*) FROM fabric.settlement_transactions WHERE gl_posted <> 0", ct);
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
                    dbHealthy = true;
                }
                finally
                {
                    await conn.CloseAsync();
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Ledger monitoring query failed. CorrelationId: {CorrelationId}", correlationId);
            }

            // Healthy when the store is reachable and the pipeline shows posted+settled flow.
            var ledgerHealthy = dbHealthy && postedCount > 0 && settledCount > 0;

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
                correlationId,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        private async Task<long> CountAsync(DbConnection conn, string sql, CancellationToken ct)
        {
            try
            {
                await using var cmd = conn.CreateCommand();
                cmd.CommandText = sql;
                var result = await cmd.ExecuteScalarAsync(ct);
                return result == null || result == DBNull.Value ? 0 : Convert.ToInt64(result);
            }
            catch (Exception ex)
            {
                // Honest zero: a missing/renamed table must not 500 the poll.
                _logger.LogWarning(ex, "Ledger monitoring count query failed: {Sql}", sql);
                return 0;
            }
        }
    }
}
