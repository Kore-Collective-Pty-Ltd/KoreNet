using System;
using System.Data.Common;
using System.Net.Http;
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
    /// UETR pipeline monitoring endpoint consumed by Inspector Gadget and ops dashboards.
    /// GET /api/v1/uetr/monitoring
    /// Read-only aggregates over the Fabric settlement/UETR/UV stores plus a
    /// liveness probe of the UETR hub node (this API's KoreNet hub).
    /// Anonymous so fleet agents can poll without minting a token; exposes counts only.
    /// Version: 7.7.7
    /// </summary>
    [ApiController]
    [Route("api/v1/uetr")]
    public class UetrMonitoringController : ControllerBase
    {
        private readonly FabricDbContext _dbContext;
        private readonly IConfiguration _configuration;
        private readonly IHttpClientFactory _httpClientFactory;
        private readonly ILogger<UetrMonitoringController> _logger;

        public UetrMonitoringController(
            FabricDbContext dbContext,
            IConfiguration configuration,
            IHttpClientFactory httpClientFactory,
            ILogger<UetrMonitoringController> logger)
        {
            _dbContext = dbContext;
            _configuration = configuration;
            _httpClientFactory = httpClientFactory;
            _logger = logger;
        }

        /// <summary>
        /// UETR monitoring snapshot.
        /// activeUETRs/pendingApprovals/completedToday come from the settlement and
        /// approval stores; incomingCreditsVisible/outgoingDebitsVisible reflect the
        /// UV (credit-posted) and posted-debit visibility pipelines.
        /// </summary>
        [HttpGet("monitoring")]
        [AllowAnonymous]
        public async Task<IActionResult> GetMonitoring(CancellationToken ct = default)
        {
            var correlationId = Request.Headers["X-Correlation-Id"].FirstOrDefault()
                ?? HttpContext.TraceIdentifier
                ?? Guid.NewGuid().ToString("N");

            long activeUetrs = 0, pendingApprovals = 0, completedToday = 0,
                 incomingCreditsVisible = 0, outgoingDebitsVisible = 0;

            try
            {
                var conn = _dbContext.Database.GetDbConnection();
                if (conn.State != System.Data.ConnectionState.Open)
                    await conn.OpenAsync(ct);

                try
                {
                    activeUetrs = await CountAsync(conn,
                        "SELECT COUNT(*) FROM fabric.settlement_transactions " +
                        "WHERE uetr IS NOT NULL AND CAST(uetr AS NVARCHAR(64)) <> '' " +
                        "AND status NOT IN ('SETTLED','CANCELLED','FAILED','COMPLETED','FINAL')", ct);

                    pendingApprovals = await CountAsync(conn,
                        "SELECT COUNT(*) FROM fabric.approvals " +
                        "WHERE status = 0 AND (expires_at IS NULL OR expires_at > SYSUTCDATETIME())", ct);

                    completedToday = await CountAsync(conn,
                        "SELECT COUNT(*) FROM fabric.settlement_transactions " +
                        "WHERE settled_at >= CAST(SYSUTCDATETIME() AS DATE)", ct);

                    incomingCreditsVisible = await CountAsync(conn,
                        "SELECT COUNT(*) FROM fabric.uv_sync_ledger WHERE current_state = 'CREDIT_POSTED'", ct);

                    outgoingDebitsVisible = await CountAsync(conn,
                        "SELECT COUNT(*) FROM fabric.settlement_transactions WHERE gl_posted <> 0", ct);
                }
                finally
                {
                    await conn.CloseAsync();
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "UETR monitoring query failed. CorrelationId: {CorrelationId}", correlationId);
            }

            var (hubConnected, hubStatus) = await ProbeHubNodeAsync(ct);

            return Ok(new
            {
                activeUETRs = activeUetrs,
                pendingApprovals,
                completedToday,
                hubNodeConnected = hubConnected,
                hubNodeStatus = hubStatus,
                incomingCreditsVisible,
                outgoingDebitsVisible,
                correlationId,
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        /// <summary>
        /// Probes the UETR hub node — the KoreNet API hub that owns UETR search/track.
        /// URL resolution: UetrMonitoring:HubNodeUrl config, UETR_HUB_NODE_URL env,
        /// then the in-cluster korenet-korenet-api health endpoint.
        /// </summary>
        private async Task<(bool connected, string status)> ProbeHubNodeAsync(CancellationToken ct)
        {
            var hubUrl = _configuration["UetrMonitoring:HubNodeUrl"]
                ?? Environment.GetEnvironmentVariable("UETR_HUB_NODE_URL")
                ?? "http://korenet-korenet-api.default.svc.cluster.local:8080/health";

            try
            {
                using var timeoutCts = CancellationTokenSource.CreateLinkedTokenSource(ct);
                timeoutCts.CancelAfter(TimeSpan.FromSeconds(5));
                var client = _httpClientFactory.CreateClient("uetr-monitoring");
                using var response = await client.GetAsync(hubUrl, timeoutCts.Token);
                return (response.IsSuccessStatusCode, $"HTTP_{(int)response.StatusCode}");
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "UETR hub node probe failed for {HubUrl}", hubUrl);
                return (false, "UNREACHABLE");
            }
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
                _logger.LogWarning(ex, "UETR monitoring count query failed: {Sql}", sql);
                return 0;
            }
        }
    }
}
