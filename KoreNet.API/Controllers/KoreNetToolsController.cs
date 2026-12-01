using Dapper;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Messaging;
using System.Data.Common;
using KoreNet.Common.Persistence;
namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/korenet")]
    [Authorize(AuthenticationSchemes = "Bearer,AgentApiKey")]
    public class KoreNetToolsController : ControllerBase
    {
        private readonly IEventPublisher _eventPublisher;
        private readonly IConfiguration _config;
        private readonly ILogger<KoreNetToolsController> _logger;
        private readonly KoreNet.API.Services.Settlement.ISettlementQueryService _settlement;
        public KoreNetToolsController(
            IEventPublisher eventPublisher,
            IConfiguration config,
            ILogger<KoreNetToolsController> logger,
            KoreNet.API.Services.Settlement.ISettlementQueryService settlement)
        {
            _eventPublisher = eventPublisher;
            _config         = config;
            _logger         = logger;
            _settlement     = settlement;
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
                var data = await _settlement.GetTotalsAsync(window, corridor, ct);
                return Ok(new { correlationId, window, corridor, data, timestamp = DateTime.UtcNow });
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
        public async Task<IActionResult> GetPendingSettlements([FromQuery] string? window = null, CancellationToken ct = default)
        {
            var correlationId = Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? Guid.NewGuid().ToString();
            _logger.LogInformation("{CorrelationId} getPendingSettlements", correlationId);
            try
            {
                var data = await _settlement.GetPendingAsync(window, ct);
                return Ok(new { correlationId, data, timestamp = DateTime.UtcNow });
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
        public async Task<IActionResult> GetReconciliationSummary([FromQuery] string? window = null, CancellationToken ct = default)
        {
            var correlationId = Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? Guid.NewGuid().ToString();
            _logger.LogInformation("{CorrelationId} getReconciliationSummary", correlationId);
            try
            {
                var data = await _settlement.GetReconciliationAsync(window, ct);
                var breaks = ReadInt(data, "unreconciled");
                return Ok(new { correlationId, data, breaks, timestamp = DateTime.UtcNow });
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
        public async Task<IActionResult> GetExceptionSummary([FromQuery] string? window = null, CancellationToken ct = default)
        {
            var correlationId = Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? Guid.NewGuid().ToString();
            _logger.LogInformation("{CorrelationId} getExceptionSummary", correlationId);
            try
            {
                var data = await _settlement.GetExceptionsAsync(window, ct);
                var open = ReadInt(data, "totalExceptions");
                return Ok(new { correlationId, data, open, timestamp = DateTime.UtcNow });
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
        public async Task<IActionResult> GetSlaStatus([FromQuery] string? window = null, CancellationToken ct = default)
        {
            var correlationId = Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? Guid.NewGuid().ToString();
            _logger.LogInformation("{CorrelationId} getSlaStatus", correlationId);
            try
            {
                var data = await _settlement.GetSlaAsync(window, ct);
                return Ok(new { correlationId, slaTarget = "T+0", data, timestamp = DateTime.UtcNow });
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
                    WHERE is_active = 1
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
                    WHERE is_active = 1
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
                // Shape follows the overdraft system-of-record (migration v006), not the
                // legacy overdraft_amount/corridor/overdue_days columns, which never existed.
                var sql = """
                    SELECT TOP 200 id, facility_ref, account_id, client_name, bank_name, currency,
                           limit_amount, drawn_amount,
                           (limit_amount - drawn_amount) AS available_amount,
                           interest_rate, risk_rating, status, expiry_date,
                           CASE WHEN expiry_date < CAST(SYSUTCDATETIME() AS date)
                                THEN DATEDIFF(day, expiry_date, CAST(SYSUTCDATETIME() AS date))
                                ELSE 0 END AS overdue_days,
                           created_at
                    FROM overdraft_facilities
                    WHERE lower(status) IN ('active','overdue')
                    ORDER BY drawn_amount DESC, limit_amount DESC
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
                var userCountSql   = "SELECT COUNT_BIG(*) FROM admin_users WHERE is_active = 1";
                var pendingSql     = "SELECT COUNT_BIG(*) FROM admin_tasks WHERE status = 'pending'";
                var configSql      = "SELECT TOP 20 [key], [value], updated_at FROM system_config ORDER BY updated_at DESC";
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
                    SELECT TOP 200 instrument_code, issuer, currency, face_value, maturity_date,
                           coupon_rate, status, balance, last_revalued_at
                    FROM ncd_instruments
                    WHERE status != 'matured'
                    ORDER BY maturity_date ASC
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
                    ORDER BY total_volume DESC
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
        private DbConnection BuildConnection()
        {
            // Every endpoint here reads CRM-domain tables (bank_accounts, cards,
            // overdraft_facilities, ncd_instruments, crm_entities), which live in
            // the CRM schema of the shared Fabric SQL Server database.
            var cs = _config["ConnectionStrings:Crm"]
                ?? _config.GetConnectionString("FabricSqlDb")
                ?? _config.GetConnectionString("FabricDb")
                ?? Environment.GetEnvironmentVariable("FABRIC_DB_CONNECTION_STRING")
                ?? Environment.GetEnvironmentVariable("AZURE_SQL_CONNECTION_STRING")
                ?? Environment.GetEnvironmentVariable("KORENET_SQL_CONNECTION_STRING")
                ?? Environment.GetEnvironmentVariable("ConnectionStrings__FabricDb")
                ?? _config.GetConnectionString("Default")
                ?? _config["ConnectionStrings:Default"];
            if (string.IsNullOrEmpty(cs))
                throw new InvalidOperationException("Azure SQL connection string not configured");
            return KoreDb.CreateResolved(cs);
        }
        private static (DateTime from, DateTime to) ParseWindow(string? window) => window?.ToLowerInvariant() switch
        {
            "today"      => (DateTime.UtcNow.Date, DateTime.UtcNow),
            "yesterday"  => (DateTime.UtcNow.Date.AddDays(-1), DateTime.UtcNow.Date),
            "week"  or "7d"  => (DateTime.UtcNow.AddDays(-7), DateTime.UtcNow),
            "month" or "30d" => (DateTime.UtcNow.AddDays(-30), DateTime.UtcNow),
            _ => (DateTime.UtcNow.Date, DateTime.UtcNow)
        };

        private static int? ReadInt(object data, string property)
        {
            try
            {
                var node = JsonSerializer.SerializeToElement(data);
                if (node.ValueKind == JsonValueKind.Object
                    && node.TryGetProperty(property, out var value)
                    && value.ValueKind == JsonValueKind.Number
                    && value.TryGetInt32(out var number))
                {
                    return number;
                }
            }
            catch (JsonException)
            {
            }
            return null;
        }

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
