using Dapper;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Npgsql;
using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Messaging;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/korenet")]
    [Authorize]
    public class KoreNetToolsController : ControllerBase
    {
        private readonly IEventPublisher _eventPublisher;
        private readonly IConfiguration _config;
        private readonly ILogger<KoreNetToolsController> _logger;

        public KoreNetToolsController(IEventPublisher eventPublisher, IConfiguration config, ILogger<KoreNetToolsController> logger)
        {
            _eventPublisher = eventPublisher;
            _config         = config;
            _logger         = logger;
        }

        // -------------------------------------------------------------------------
        // Settlement
        // -------------------------------------------------------------------------
        /// <summary>
        /// Get settlement totals by window and corridor.
        /// </summary>
        [HttpGet("settlement/totals")]
        public async Task<IActionResult> GetSettlementTotals(
            [FromQuery] string? window    = "today",
            [FromQuery] string? corridor  = null,
            CancellationToken ct = default)
        {
            var correlationId = Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? Guid.NewGuid().ToString();
            _logger.LogInformation("{CorrelationId} getSettlementTotals window={Window} corridor={Corridor}", correlationId, window, corridor);

            try
            {
                await using var conn = BuildConnection();
                var sql = """
                    SELECT corridor, currency, SUM(amount) AS total_amount, COUNT(*) AS tx_count,
                           MIN(created_at) AS window_open, MAX(created_at) AS window_close,
                           settlement_status AS status
                    FROM settlement_transactions
                    WHERE created_at >= @from AND created_at <= @to
                          AND (@corridor IS NULL OR corridor = @corridor)
                    GROUP BY corridor, currency, settlement_status
                    ORDER BY total_amount DESC
                    """;

                var (from, to) = ParseWindow(window);
                var rows = await conn.QueryAsync(sql, new { from, to, corridor = (object?)corridor ?? DBNull.Value }, commandTimeout: 30);

                return Ok(new
                {
                    correlationId,
                    window,
                    corridor,
                    windowFrom  = from,
                    windowTo    = to,
                    totals      = rows,
                    timestamp   = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "{CorrelationId} getSettlementTotals failed", correlationId);
                await PublishError("RECON_QUERY_FAILED", ex.Message, correlationId, "korenet-settlement-errors", ct);
                return StatusCode(500, new { correlationId, error = "Settlement totals query failed. Error event published." });
            }
        }
        /// <summary>
        /// Get pending settlement queue with aging buckets.
        /// </summary>
        [HttpGet("settlement/pending")]
        public async Task<IActionResult> GetPendingSettlements(CancellationToken ct = default)
        {
            var correlationId = Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? Guid.NewGuid().ToString();
            _logger.LogInformation("{CorrelationId} getPendingSettlements", correlationId);

            try
            {
                await using var conn = BuildConnection();
                var sql = """
                    SELECT id, corridor, amount, currency, reference, created_at,
                           EXTRACT(EPOCH FROM (NOW() - created_at)) / 3600 AS age_hours
                    FROM settlement_transactions
                    WHERE settlement_status = 'pending'
                    ORDER BY created_at ASC
                    LIMIT 500
                    """;

                var rows = (await conn.QueryAsync(sql, commandTimeout: 30)).AsList();

                var aging = new
                {
                    under1h  = rows.Count(r => (double)r.age_hours < 1),
                    h1To4    = rows.Count(r => (double)r.age_hours >= 1  && (double)r.age_hours < 4),
                    h4To24   = rows.Count(r => (double)r.age_hours >= 4  && (double)r.age_hours < 24),
                    over24h  = rows.Count(r => (double)r.age_hours >= 24),
                };

                return Ok(new
                {
                    correlationId,
                    pendingCount = rows.Count,
                    agingBuckets = aging,
                    oldest       = rows.FirstOrDefault(),
                    queue        = rows,
                    timestamp    = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "{CorrelationId} getPendingSettlements failed", correlationId);
                await PublishError("RECON_QUERY_FAILED", ex.Message, correlationId, "korenet-settlement-errors", ct);
                return StatusCode(500, new { correlationId, error = "Pending settlements query failed. Error event published." });
            }
        }
        /// <summary>
        /// Get reconciliation summary.
        /// </summary>
        [HttpGet("settlement/reconciliation")]
        public async Task<IActionResult> GetReconciliationSummary(CancellationToken ct = default)
        {
            var correlationId = Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? Guid.NewGuid().ToString();
            _logger.LogInformation("{CorrelationId} getReconciliationSummary", correlationId);

            try
            {
                await using var conn = BuildConnection();
                var sql = """
                    SELECT recon_status, COUNT(*) AS count, SUM(amount) AS total_amount, currency
                    FROM settlement_transactions
                    WHERE created_at >= NOW() - INTERVAL '24 hours'
                    GROUP BY recon_status, currency
                    ORDER BY recon_status
                    """;

                var rows = await conn.QueryAsync(sql, commandTimeout: 30);

                return Ok(new
                {
                    correlationId,
                    windowHours = 24,
                    recon       = rows,
                    timestamp   = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "{CorrelationId} getReconciliationSummary failed", correlationId);
                await PublishError("RECON_QUERY_FAILED", ex.Message, correlationId, "korenet-settlement-errors", ct);
                return StatusCode(500, new { correlationId, error = "Reconciliation query failed. Error event published." });
            }
        }
        /// <summary>
        /// Get settlement exception summary.
        /// </summary>
        [HttpGet("settlement/exceptions")]
        public async Task<IActionResult> GetExceptionSummary(CancellationToken ct = default)
        {
            var correlationId = Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? Guid.NewGuid().ToString();
            _logger.LogInformation("{CorrelationId} getExceptionSummary", correlationId);

            try
            {
                await using var conn = BuildConnection();
                var sql = """
                    SELECT exception_type, COUNT(*) AS count, MIN(created_at) AS oldest_at, MAX(created_at) AS newest_at
                    FROM settlement_exceptions
                    WHERE resolved_at IS NULL
                    GROUP BY exception_type
                    ORDER BY count DESC
                    """;

                var rows = await conn.QueryAsync(sql, commandTimeout: 30);

                return Ok(new
                {
                    correlationId,
                    openExceptions = rows,
                    timestamp      = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "{CorrelationId} getExceptionSummary failed", correlationId);
                await PublishError("RECON_QUERY_FAILED", ex.Message, correlationId, "korenet-settlement-errors", ct);
                return StatusCode(500, new { correlationId, error = "Exception summary query failed. Error event published." });
            }
        }
        /// <summary>
        /// Get SLA compliance status.
        /// </summary>
        [HttpGet("settlement/sla")]
        public async Task<IActionResult> GetSlaStatus(CancellationToken ct = default)
        {
            var correlationId = Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? Guid.NewGuid().ToString();
            _logger.LogInformation("{CorrelationId} getSlaStatus", correlationId);

            try
            {
                await using var conn = BuildConnection();
                var sql = """
                    SELECT corridor,
                           COUNT(*) FILTER (WHERE settlement_status = 'completed') AS completed,
                           COUNT(*) FILTER (WHERE settlement_status = 'pending')   AS pending,
                           COUNT(*) FILTER (WHERE sla_breached = true)             AS sla_breached,
                           COUNT(*)                                                AS total,
                           AVG(EXTRACT(EPOCH FROM (completed_at - created_at))/60) AS avg_settlement_mins
                    FROM settlement_transactions
                    WHERE created_at >= NOW() - INTERVAL '24 hours'
                    GROUP BY corridor
                    ORDER BY sla_breached DESC
                    """;

                var rows = await conn.QueryAsync(sql, commandTimeout: 30);

                return Ok(new
                {
                    correlationId,
                    windowHours = 24,
                    slaTarget   = "T+2 hours",
                    corridors   = rows,
                    timestamp   = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "{CorrelationId} getSlaStatus failed", correlationId);
                await PublishError("RECON_QUERY_FAILED", ex.Message, correlationId, "korenet-settlement-errors", ct);
                return StatusCode(500, new { correlationId, error = "SLA status query failed. Error event published." });
            }
        }

        // -------------------------------------------------------------------------
        // Banking
        // -------------------------------------------------------------------------
        /// <summary>
        /// Get banking dashboard overview.
        /// </summary>
        [HttpGet("banking")]
        public async Task<IActionResult> GetBankingDashboard(
            [FromQuery] string? corridor = null,
            CancellationToken ct = default)
        {
            var correlationId = Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? Guid.NewGuid().ToString();
            _logger.LogInformation("{CorrelationId} getBankingDashboard corridor={Corridor}", correlationId, corridor);

            try
            {
                await using var conn = BuildConnection();
                var sql = """
                    SELECT bank_name, corridor, currency,
                           SUM(balance) AS total_balance,
                           COUNT(*)     AS account_count,
                           MAX(last_activity_at) AS last_activity
                    FROM bank_accounts
                    WHERE is_active = true
                          AND (@corridor IS NULL OR corridor = @corridor)
                    GROUP BY bank_name, corridor, currency
                    ORDER BY total_balance DESC
                    """;

                var rows = await conn.QueryAsync(sql, new { corridor = (object?)corridor ?? DBNull.Value }, commandTimeout: 30);

                return Ok(new { correlationId, corridor, banking = rows, timestamp = DateTime.UtcNow });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "{CorrelationId} getBankingDashboard failed", correlationId);
                await PublishError("BANK_QUERY_FAILED", ex.Message, correlationId, "korenet-payment-errors", ct);
                return StatusCode(500, new { correlationId, error = "Banking dashboard query failed. Error event published." });
            }
        }
        /// <summary>
        /// Get all bank accounts.
        /// </summary>
        [HttpGet("banking/accounts")]
        public async Task<IActionResult> GetBankAccounts(CancellationToken ct = default)
        {
            var correlationId = Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? Guid.NewGuid().ToString();
            _logger.LogInformation("{CorrelationId} getBankAccounts", correlationId);

            try
            {
                await using var conn = BuildConnection();
                var sql = """
                    SELECT id, bank_name, account_name, account_number_masked, sort_code, swift_bic,
                           iban_masked, currency, balance, is_active, corridor, account_type,
                           last_activity_at
                    FROM bank_accounts
                    WHERE is_active = true
                    ORDER BY bank_name, currency
                    """;

                var rows = await conn.QueryAsync(sql, commandTimeout: 30);

                return Ok(new { correlationId, accounts = rows, count = rows.Count(), timestamp = DateTime.UtcNow });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "{CorrelationId} getBankAccounts failed", correlationId);
                await PublishError("BANK_QUERY_FAILED", ex.Message, correlationId, "korenet-payment-errors", ct);
                return StatusCode(500, new { correlationId, error = "Bank accounts query failed. Error event published." });
            }
        }

        // -------------------------------------------------------------------------
        // Cards, Overdrafts, Admin, NCD, CRM
        // -------------------------------------------------------------------------
        /// <summary>
        /// Get cards dashboard.
        /// </summary>
        [HttpGet("cards")]
        public async Task<IActionResult> GetCardsDashboard(CancellationToken ct = default)
        {
            var correlationId = Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? Guid.NewGuid().ToString();
            _logger.LogInformation("{CorrelationId} getCardsDashboard", correlationId);

            try
            {
                await using var conn = BuildConnection();
                var sql = """
                    SELECT card_type, card_status, currency,
                           COUNT(*)      AS card_count,
                           SUM(balance)  AS total_balance,
                           SUM(limit_amount) AS total_limit
                    FROM cards
                    GROUP BY card_type, card_status, currency
                    ORDER BY card_type, card_status
                    """;

                var rows = await conn.QueryAsync(sql, commandTimeout: 30);

                return Ok(new { correlationId, cards = rows, timestamp = DateTime.UtcNow });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "{CorrelationId} getCardsDashboard failed", correlationId);
                await PublishError("BANK_QUERY_FAILED", ex.Message, correlationId, "korenet-payment-errors", ct);
                return StatusCode(500, new { correlationId, error = "Cards dashboard query failed. Error event published." });
            }
        }
        /// <summary>
        /// Get overdrafts dashboard.
        /// </summary>
        [HttpGet("overdrafts")]
        public async Task<IActionResult> GetOverdraftsDashboard(CancellationToken ct = default)
        {
            var correlationId = Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? Guid.NewGuid().ToString();
            _logger.LogInformation("{CorrelationId} getOverdraftsDashboard", correlationId);

            try
            {
                await using var conn = BuildConnection();
                var sql = """
                    SELECT account_id, corridor, currency, overdraft_amount, interest_rate,
                           overdue_days, status, created_at
                    FROM overdraft_facilities
                    WHERE status IN ('active','overdue')
                    ORDER BY overdue_days DESC, overdraft_amount DESC
                    LIMIT 200
                    """;

                var rows = await conn.QueryAsync(sql, commandTimeout: 30);

                return Ok(new { correlationId, overdrafts = rows, count = rows.Count(), timestamp = DateTime.UtcNow });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "{CorrelationId} getOverdraftsDashboard failed", correlationId);
                await PublishError("BANK_QUERY_FAILED", ex.Message, correlationId, "korenet-payment-errors", ct);
                return StatusCode(500, new { correlationId, error = "Overdrafts dashboard query failed. Error event published." });
            }
        }
        /// <summary>
        /// Get admin dashboard summary.
        /// </summary>
        [HttpGet("admin")]
        public async Task<IActionResult> GetAdminDashboard(CancellationToken ct = default)
        {
            var correlationId = Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? Guid.NewGuid().ToString();
            _logger.LogInformation("{CorrelationId} getAdminDashboard", correlationId);

            try
            {
                await using var conn = BuildConnection();

                var userCountSql   = "SELECT COUNT(*) FROM admin_users WHERE is_active = true";
                var pendingSql     = "SELECT COUNT(*) FROM admin_tasks WHERE status = 'pending'";
                var configSql      = "SELECT key, value, updated_at FROM system_config ORDER BY updated_at DESC LIMIT 20";

                var userCount  = await conn.ExecuteScalarAsync<long>(userCountSql);
                var pendingCnt = await conn.ExecuteScalarAsync<long>(pendingSql);
                var config     = await conn.QueryAsync(configSql, commandTimeout: 15);

                return Ok(new
                {
                    correlationId,
                    activeAdminUsers = userCount,
                    pendingTasks     = pendingCnt,
                    systemConfig     = config,
                    timestamp        = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "{CorrelationId} getAdminDashboard failed", correlationId);
                await PublishError("UNHANDLED_EXCEPTION", ex.Message, correlationId, "korenet-infrastructure-errors", ct);
                return StatusCode(500, new { correlationId, error = "Admin dashboard query failed. Error event published." });
            }
        }
        /// <summary>
        /// Get NCD (National Currency Derivatives) data.
        /// </summary>
        [HttpGet("ncd")]
        public async Task<IActionResult> GetNcdData(CancellationToken ct = default)
        {
            var correlationId = Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? Guid.NewGuid().ToString();
            _logger.LogInformation("{CorrelationId} getNcdData", correlationId);

            try
            {
                await using var conn = BuildConnection();
                var sql = """
                    SELECT instrument_code, issuer, currency, face_value, maturity_date,
                           coupon_rate, status, balance, last_revalued_at
                    FROM ncd_instruments
                    WHERE status != 'matured'
                    ORDER BY maturity_date ASC
                    LIMIT 200
                    """;

                var rows = await conn.QueryAsync(sql, commandTimeout: 30);

                return Ok(new { correlationId, ncdInstruments = rows, count = rows.Count(), timestamp = DateTime.UtcNow });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "{CorrelationId} getNcdData failed", correlationId);
                await PublishError("UNHANDLED_EXCEPTION", ex.Message, correlationId, "korenet-settlement-errors", ct);
                return StatusCode(500, new { correlationId, error = "NCD data query failed. Error event published." });
            }
        }
        /// <summary>
        /// Get CRM data by segment.
        /// </summary>
        [HttpGet("crm")]
        public async Task<IActionResult> GetCrmData(
            [FromQuery] string? segment = null,
            CancellationToken ct = default)
        {
            var correlationId = Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? Guid.NewGuid().ToString();
            _logger.LogInformation("{CorrelationId} getCrmData segment={Segment}", correlationId, segment);

            try
            {
                await using var conn = BuildConnection();
                var sql = """
                    SELECT segment, status, country,
                           COUNT(*)           AS entity_count,
                           SUM(total_volume)  AS total_volume,
                           MAX(last_active_at) AS last_active
                    FROM crm_entities
                    WHERE (@segment IS NULL OR segment = @segment)
                    GROUP BY segment, status, country
                    ORDER BY total_volume DESC NULLS LAST
                    """;

                var rows = await conn.QueryAsync(sql, new { segment = (object?)segment ?? DBNull.Value }, commandTimeout: 30);

                return Ok(new { correlationId, segment, crm = rows, timestamp = DateTime.UtcNow });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "{CorrelationId} getCrmData failed", correlationId);
                await PublishError("UNHANDLED_EXCEPTION", ex.Message, correlationId, "korenet-infrastructure-errors", ct);
                return StatusCode(500, new { correlationId, error = "CRM data query failed. Error event published." });
            }
        }

        // -------------------------------------------------------------------------
        // Helpers
        // -------------------------------------------------------------------------

        private NpgsqlConnection BuildConnection()
        {
            var cs = _config.GetConnectionString("Default")
                ?? _config["ConnectionStrings:Default"]
                ?? Environment.GetEnvironmentVariable("DATABASE_URL");

            if (string.IsNullOrEmpty(cs))
                throw new InvalidOperationException("PostgreSQL connection string not configured");

            return new NpgsqlConnection(cs);
        }

        private static (DateTime from, DateTime to) ParseWindow(string? window) => window?.ToLowerInvariant() switch
        {
            "today"      => (DateTime.UtcNow.Date, DateTime.UtcNow),
            "yesterday"  => (DateTime.UtcNow.Date.AddDays(-1), DateTime.UtcNow.Date),
            "week"  or "7d"  => (DateTime.UtcNow.AddDays(-7), DateTime.UtcNow),
            "month" or "30d" => (DateTime.UtcNow.AddDays(-30), DateTime.UtcNow),
            _ => (DateTime.UtcNow.Date, DateTime.UtcNow)
        };

        private async Task PublishError(string code, string message, string correlationId, string topic, CancellationToken ct)
        {
            try
            {
                await _eventPublisher.PublishAsync(topic, new
                {
                    correlationId,
                    severity  = "HIGH",
                    source    = "korenet-tools-controller",
                    timestamp = DateTime.UtcNow,
                    error     = new { code, message, category = ResolveCategory(topic) }
                }, ct);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "{CorrelationId} Failed to publish error to {Topic}", correlationId, topic);
            }
        }

        private static string ResolveCategory(string topic) => topic switch
        {
            var t when t.Contains("settlement") => "settlement",
            var t when t.Contains("payment")    => "payment",
            var t when t.Contains("compliance") => "compliance",
            var t when t.Contains("vault")      => "vault",
            _ => "infrastructure"
        };
    }
}
