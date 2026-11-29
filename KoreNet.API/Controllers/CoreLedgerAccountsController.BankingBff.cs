using System;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http;
using System.Threading;
using System.Threading.Tasks;
using Dapper;
using KoreNet.API.Models;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.DependencyInjection;
using Sentinel.LedgerFinality.Enums;
using System.Data.Common;
using KoreNet.Common.Persistence;
namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Banking portal BFF ? live DB-backed routes for banking.korenet.cloud.
    /// </summary>
    public partial class CoreLedgerAccountsController
    {
        private string BankingCorrelationId =>
            Request.Headers["X-Correlation-ID"].FirstOrDefault()
            ?? Request.Headers["X-Correlation-Id"].FirstOrDefault()
            ?? Guid.NewGuid().ToString();
        private DbConnection OpenFabricConnection()
        {
            // FabricDb is contractually PostgreSQL in this deployment; SQL Server
            // consumers must resolve via the shared helper which prefers FabricSqlDb.
            var cs = Fabric.Data.DependencyInjection.ResolveFabricDbConnectionString(_configuration, provider: null)
                     ?? _configuration.GetConnectionString("Default")
                     ?? _configuration["ConnectionStrings:Default"]
                     ?? _configuration.GetConnectionString("FabricDb")
                     ?? _configuration["ConnectionStrings:FabricDb"]
                     ?? Environment.GetEnvironmentVariable("DATABASE_URL")
                     ?? KoreDb.ResolveConnectionString(null, "FabricSqlDb")
                     ?? Environment.GetEnvironmentVariable("DATABASE_CONNECTION_STRING");
            if (string.IsNullOrWhiteSpace(cs))
                throw new InvalidOperationException("Database connection string not configured (KORENET_SQL_CONNECTION_STRING / ConnectionStrings:FabricSqlDb)");
            return KoreDb.CreateResolved(cs);
        }
        private static string NormalizeBankingEmail(string? email) =>
            Uri.UnescapeDataString(email ?? string.Empty).Trim().ToLowerInvariant();
        private async Task<IActionResult?> RequireBankingAuthAsync(CancellationToken ct = default)
        {
            if (await ValidateLickAuthAsync(ct: ct))
                return null;
            return LickAuthRequired();
        }
        private string BankingModuleBaseUrl =>
            (_configuration["BankingModule:BaseUrl"]
             ?? _configuration["Services:BankingModule:BaseUrl"]
             ?? Environment.GetEnvironmentVariable("BANKING_MODULE_URL")
             ?? "http://banking-module.default.svc.cluster.local").TrimEnd('/');
        private async Task<object?> PingBankingModuleHealthAsync(CancellationToken ct)
        {
            try
            {
                using var client = new HttpClient { Timeout = TimeSpan.FromSeconds(5) };
                using var response = await client.GetAsync($"{BankingModuleBaseUrl}/health", ct);
                if (!response.IsSuccessStatusCode)
                    return new { status = "unhealthy", httpStatus = (int)response.StatusCode };
                var json = await response.Content.ReadAsStringAsync(ct);
                // Do not Deserialize<object> — that yields JsonElement and breaks MVC JSON output (empty HTTP 500).
                return System.Text.Json.Nodes.JsonNode.Parse(json);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Banking module health probe failed base={Base}", BankingModuleBaseUrl);
                return new { status = "unreachable", error = ex.GetType().Name };
            }
        }
        // Health (banking portal + probes)
        [HttpGet("banking/health")]
        [HttpGet("api/banking/health")]
        [AllowAnonymous]
        public async Task<IActionResult> BankingBffHealth(CancellationToken ct = default)
        {
            try
            {
                var moduleHealth = await PingBankingModuleHealthAsync(ct);
                return Ok(new
                {
                    status = "ok",
                    service = "banking-bff",
                    bankingModule = new
                    {
                        baseUrl = BankingModuleBaseUrl,
                        health = moduleHealth
                    },
                    correlationId = BankingCorrelationId,
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Banking BFF health failed");
                return StatusCode(503, new
                {
                    status = "degraded",
                    service = "banking-bff",
                    error = ex.GetType().Name,
                    correlationId = BankingCorrelationId,
                    timestamp = DateTime.UtcNow
                });
            }
        }
        // ??? Accounts ?????????????????????????????????????????????????????????
        [HttpGet("banking/accounts")]
        [HttpGet("api/banking/accounts")]
        [HttpGet("api/v1/banking/accounts")]
        [AllowAnonymous]
        public Task<IActionResult> BankingAccountsQuery([FromQuery] string? email, CancellationToken ct = default) =>
            BankingAccountsByEmail(email ?? string.Empty, ct);
        [HttpGet("banking/accounts/{email}")]
        [HttpGet("api/banking/accounts/{email}")]
        [HttpGet("api/v1/banking/accounts/{email}")]
        [AllowAnonymous]
        public async Task<IActionResult> BankingAccountsByEmail(string email, CancellationToken ct = default)
        {
            var denied = await RequireBankingAuthAsync(ct);
            if (denied != null) return denied;
            var correlationId = BankingCorrelationId;
            var normalizedEmail = NormalizeBankingEmail(email);
            if (string.IsNullOrWhiteSpace(normalizedEmail))
                return BadRequest(new { error = "email_required", correlationId });
            try
            {
                await using var conn = OpenFabricConnection();
                var sql = """
                    SELECT id, vault_id, kore_id, role, account_name, bank_name,
                           swift_code, account_number, currency, jurisdiction,
                           available_balance AS balance, pending_balance,
                           is_reconciled, linked_at AS last_activity_at, linked_by
                    FROM linked_bank_accounts
                    WHERE (lower(linked_by) = @email OR lower(kore_id) = @email)
                    ORDER BY bank_name, currency
                    """;
                var rows = (await conn.QueryAsync(sql, new { email = normalizedEmail }, commandTimeout: 30)).AsList();
                return Ok(new
                {
                    status = "success",
                    source = "FabricDb",
                    correlationId,
                    email = normalizedEmail,
                    accounts = rows,
                    items = rows,
                    count = rows.Count,
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "{CorrelationId} banking accounts unavailable email={Email}", correlationId, normalizedEmail);
                return StatusCode(503, new
                {
                    success = false,
                    error = "accounts_unavailable",
                    correlationId,
                    email = normalizedEmail,
                    timestamp = DateTime.UtcNow
                });
            }
        }
        // ??? Transactions ?????????????????????????????????????????????????????
        [HttpGet("banking/transactions")]
        [HttpGet("api/banking/transactions")]
        [AllowAnonymous]
        public Task<IActionResult> BankingTransactionsQuery(
            [FromQuery] string? email,
            [FromQuery] int limit = 50,
            CancellationToken ct = default) =>
            BankingTransactionsByEmail(email ?? string.Empty, limit, ct);
        [HttpGet("banking/transactions/{email}")]
        [HttpGet("api/banking/transactions/{email}")]
        [AllowAnonymous]
        public async Task<IActionResult> BankingTransactionsByEmail(
            string email,
            [FromQuery] int limit = 50,
            CancellationToken ct = default)
        {
            var denied = await RequireBankingAuthAsync(ct);
            if (denied != null) return denied;
            var correlationId = BankingCorrelationId;
            var normalizedEmail = NormalizeBankingEmail(email);
            if (string.IsNullOrWhiteSpace(normalizedEmail))
                return BadRequest(new { error = "email_required", correlationId });
            try
            {
                await using var conn = OpenFabricConnection();
                var sql = """
                    SELECT * FROM (
                        SELECT lt.id,
                               lt.transaction_id,
                               lt.transaction_type,
                               lt.source_account,
                               lt.destination_account,
                               lt.amount,
                               lt.currency,
                               lt.status,
                               CAST(NULL AS nvarchar(200)) AS beneficiary_name,
                               lt.created_at AS posted_at,
                               'fabric_ledger' AS source
                        FROM fabric.fabric_ledger_transactions lt
                        WHERE lt.source_account IN (SELECT account_number FROM linked_bank_accounts
                                                     WHERE lower(linked_by) = @email OR lower(kore_id) = @email)
                           OR lt.destination_account IN (SELECT account_number FROM linked_bank_accounts
                                                          WHERE lower(linked_by) = @email OR lower(kore_id) = @email)
                        UNION ALL
                        SELECT t.id,
                               t.payment_id AS transaction_id,
                               COALESCE(t.current_state, 'SETTLEMENT') AS transaction_type,
                               t.sender_bic AS source_account,
                               t.beneficiary_account AS destination_account,
                               t.amount,
                               t.currency,
                               t.status,
                               t.beneficiary_name,
                               COALESCE(t.posted_at, t.created_at) AS posted_at,
                               'settlement' AS source
                        FROM fabric.transactions t
                        WHERE lower(t.kore_id) = @email
                    ) tx
                    ORDER BY posted_at DESC
                    OFFSET 0 ROWS FETCH NEXT @limit ROWS ONLY
                    """;
                var rows = (await conn.QueryAsync(sql, new { email = normalizedEmail, limit }, commandTimeout: 30)).AsList();
                return Ok(new
                {
                    status = "success",
                    source = "FabricDb",
                    correlationId,
                    email = normalizedEmail,
                    transactions = rows,
                    items = rows,
                    count = rows.Count,
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "{CorrelationId} banking transactions unavailable email={Email}", correlationId, normalizedEmail);
                return StatusCode(503, new
                {
                    success = false,
                    error = "transactions_unavailable",
                    correlationId,
                    email = normalizedEmail,
                    timestamp = DateTime.UtcNow
                });
            }
        }
        // ??? Cards ????????????????????????????????????????????????????????????
        [HttpGet("banking/cards")]
        [HttpGet("api/banking/cards")]
        [AllowAnonymous]
        public Task<IActionResult> BankingCardsQuery([FromQuery] string? email, CancellationToken ct = default) =>
            BankingCardsByEmail(email ?? string.Empty, ct);
        [HttpGet("banking/cards/{email}")]
        [HttpGet("api/banking/cards/{email}")]
        [AllowAnonymous]
        public async Task<IActionResult> BankingCardsByEmail(string email, CancellationToken ct = default)
        {
            var denied = await RequireBankingAuthAsync(ct);
            if (denied != null) return denied;
            var correlationId = BankingCorrelationId;
            var normalizedEmail = NormalizeBankingEmail(email);
            if (string.IsNullOrWhiteSpace(normalizedEmail))
                return BadRequest(new { error = "email_required", correlationId });
            try
            {
                await using var conn = OpenFabricConnection();
                var sql = """
                    SELECT *
                    FROM (
                        SELECT id,
                               role AS card_type,
                               CASE WHEN is_reconciled = 1 THEN 'active' ELSE 'pending' END AS card_status,
                               currency,
                               account_name AS holder_name,
                               account_number AS masked_number,
                               bank_name AS network,
                               available_balance AS available_credit,
                               pending_balance AS credit_limit,
                               vault_id,
                               linked_at,
                               CAST(NULL AS nvarchar(16)) AS expiry,
                               'linked_bank_accounts' AS source
                        FROM linked_bank_accounts
                                                WHERE (lower(linked_by) = @email OR lower(kore_id) = @email)
                          AND role IN ('virtual_card', 'card', 'treasury', 'nostro', 'correspondent')
                        UNION ALL
                        SELECT cr.[Id] AS id,
                               CASE WHEN cr.[IsVirtual] = 1 THEN 'virtual_card'
                                    ELSE lower(COALESCE(cr.[CardType], 'card')) END AS card_type,
                               CASE WHEN lower(COALESCE(cr.[Status], '')) IN ('active', 'activated')
                                         OR lower(COALESCE(cr.[CardBrand], '')) LIKE '%koreone%'
                                    THEN 'active'
                                    ELSE lower(COALESCE(cr."Status", 'pending')) END AS card_status,
                               cr."Currency" AS currency,
                               cr."CardholderName" AS holder_name,
                               ('**** **** **** ' + COALESCE(cr."LastFourDigits", '0000')) AS masked_number,
                               cr."CardBrand" AS network,
                               CAST(COALESCE(cr."MonthlyLimit", 0) AS decimal(18,2)) AS available_credit,
                               CAST(COALESCE(cr."DailyLimit", 0) AS decimal(18,2)) AS credit_limit,
                               cr."VaultId" AS vault_id,
                               COALESCE(cr."ActivatedAt", cr."CreatedAt") AS linked_at,
                               CASE WHEN cr."ExpiryMonth" IS NOT NULL AND cr."ExpiryYear" IS NOT NULL
                                    THEN RIGHT('00' + CAST(cr."ExpiryMonth" AS varchar(2)), 2) + '/' + RIGHT(CAST(cr."ExpiryYear" AS varchar(4)), 2)
                                    ELSE NULL END AS expiry,
                               'CardRecords' AS source
                        FROM [CardRecords] cr
                        WHERE @email <> ''
                                                    AND lower(COALESCE(cr.[CardholderEmail], '')) = @email
                    ) cards
                    ORDER BY
                        CASE WHEN lower(network) LIKE '%koreone%' THEN 0
                             WHEN card_type = 'virtual_card' THEN 1
                             ELSE 2 END,
                        linked_at DESC
                    """;
                var rows = (await conn.QueryAsync(sql, new { email = normalizedEmail }, commandTimeout: 30)).AsList();
                return Ok(new
                {
                    status = "success",
                    correlationId,
                    email = normalizedEmail,
                    cards = rows,
                    items = rows,
                    count = rows.Count,
                    primaryCardId = rows.FirstOrDefault()?.id,
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "{CorrelationId} banking cards unavailable", correlationId);
                return StatusCode(503, new { success = false, error = "cards_unavailable", correlationId });
            }
        }
        // ??? Linked / balances / statements ???????????????????????????????????
        [HttpGet("banking/linked")]
        [HttpGet("api/banking/linked")]
        [AllowAnonymous]
        public async Task<IActionResult> BankingLinked([FromQuery] string? email, CancellationToken ct = default)
        {
            var denied = await RequireBankingAuthAsync(ct);
            if (denied != null) return denied;
            var correlationId = BankingCorrelationId;
            var normalizedEmail = NormalizeBankingEmail(email);
            if (string.IsNullOrWhiteSpace(normalizedEmail))
                return BadRequest(new { error = "email_required", correlationId });
            try
            {
                await using var conn = OpenFabricConnection();
                var sql = """
                    SELECT DISTINCT bank_name, swift_code AS swift_bic, jurisdiction AS corridor, currency,
                           COUNT(*) AS account_count
                    FROM linked_bank_accounts
                    WHERE (lower(linked_by) = @email OR lower(kore_id) = @email)
                    GROUP BY bank_name, swift_code, jurisdiction, currency
                    ORDER BY bank_name
                    """;
                var rows = (await conn.QueryAsync(sql, new { email = normalizedEmail }, commandTimeout: 30)).AsList();
                return Ok(new
                {
                    status = "success",
                    correlationId,
                    email = normalizedEmail,
                    linkedBanks = rows,
                    items = rows,
                    count = rows.Count,
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "{CorrelationId} banking/linked unavailable", correlationId);
                return StatusCode(503, new { success = false, error = "linked_unavailable", correlationId });
            }
        }
        [HttpGet("banking/balances")]
        [HttpGet("api/banking/balances")]
        [AllowAnonymous]
        public async Task<IActionResult> BankingBalances([FromQuery] string? email, CancellationToken ct = default)
        {
            var denied = await RequireBankingAuthAsync(ct);
            if (denied != null) return denied;
            var correlationId = BankingCorrelationId;
            var normalizedEmail = NormalizeBankingEmail(email);
            if (string.IsNullOrWhiteSpace(normalizedEmail))
                return BadRequest(new { error = "email_required", correlationId });
            try
            {
                await using var conn = OpenFabricConnection();
                var sql = """
                    SELECT id, bank_name, account_name, account_number AS account_number_masked, currency,
                           available_balance AS balance, jurisdiction AS corridor, linked_at AS last_activity_at
                    FROM linked_bank_accounts
                    WHERE (lower(linked_by) = @email OR lower(kore_id) = @email)
                    ORDER BY currency, bank_name
                    """;
                var rows = (await conn.QueryAsync(sql, new { email = normalizedEmail }, commandTimeout: 30)).AsList();
                var totals = rows
                    .GroupBy(r => (string)(r.currency ?? "UNK"))
                    .Select(g => new { currency = g.Key, totalBalance = g.Sum(x => (decimal?)(x.balance ?? 0m) ?? 0m) })
                    .ToList();
                return Ok(new
                {
                    status = "success",
                    correlationId,
                    email = normalizedEmail,
                    balances = rows,
                    items = rows,
                    totals,
                    count = rows.Count,
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "{CorrelationId} banking/balances unavailable", correlationId);
                return StatusCode(503, new { success = false, error = "balances_unavailable", correlationId });
            }
        }
        [HttpGet("banking/statements")]
        [HttpGet("api/banking/statements")]
        [AllowAnonymous]
        public async Task<IActionResult> BankingStatements(
            [FromQuery] string? email,
            [FromQuery] int limit = 100,
            CancellationToken ct = default)
        {
            var denied = await RequireBankingAuthAsync(ct);
            if (denied != null) return denied;
            var correlationId = BankingCorrelationId;
            var normalizedEmail = NormalizeBankingEmail(email);
            if (string.IsNullOrWhiteSpace(normalizedEmail))
                return BadRequest(new { error = "email_required", correlationId });
            return await CustomerLedgerScopeUnavailableAsync("statements", correlationId);
        }
        private async Task<IActionResult> CustomerLedgerScopeUnavailableAsync(string resource, string correlationId)
        {
            Response.Headers.CacheControl = "no-store";
            var failure = new
            {
                eventType = "banking.customer_ledger_scope.unavailable",
                correlationId,
                causationId = correlationId,
                timestampUtc = DateTime.UtcNow,
                severity = "HIGH",
                source = "banking-bff",
                resource,
                error = "customer_ledger_scope_unavailable"
            };
            _logger.LogError("{BankingReadFailure}", System.Text.Json.JsonSerializer.Serialize(failure));
            await HttpContext.RequestServices.GetRequiredService<global::Common.Fabric.Messaging.IMessageBus>()
                .PublishAsync("korenet-infrastructure-errors", failure);
            return StatusCode(503, new { success = false, error = failure.error, correlationId });
        }
        // ??? Payment rails & currencies ???????????????????????????????????????
        [HttpGet("api/banking/payment-rails")]
        [HttpGet("api/korepayx/payment-rails")]
        [HttpGet("api/payment-rails")]
        [AllowAnonymous]
        public async Task<IActionResult> BankingPaymentRails(
            [FromQuery] string? sourceCurrency = null,
            [FromQuery] string? targetCurrency = null,
            CancellationToken ct = default)
        {
            var denied = await RequireBankingAuthAsync(ct);
            if (denied != null) return denied;
            var correlationId = BankingCorrelationId;
            try
            {
                await using var conn = OpenFabricConnection();
                var sql = """
                    SELECT rail_id AS id, rail_name AS name, status, corridor
                    FROM canonical_payment_rail_sync_state
                    WHERE status IS NULL OR lower(status) = 'active'
                    ORDER BY rail_name
                    """;
                var rows = (await conn.QueryAsync(sql, commandTimeout: 15)).AsList();
                if (rows.Count == 0)
                {
                    return StatusCode(503, new
                    {
                        success = false,
                        error = "payment_rails_unavailable",
                        correlationId,
                        timestamp = DateTime.UtcNow
                    });
                }
                return Ok(new
                {
                    status = "success",
                    correlationId,
                    sourceCurrency,
                    targetCurrency,
                    rails = rows,
                    items = rows,
                    count = rows.Count,
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "{CorrelationId} payment-rails unavailable", correlationId);
                return StatusCode(503, new
                {
                    success = false,
                    error = "payment_rails_unavailable",
                    correlationId,
                    timestamp = DateTime.UtcNow
                });
            }
        }
        [HttpGet("api/banking/currencies")]
        [HttpGet("api/v1/payments/forumpay/currencies")]
        [HttpGet("api/currencies")]
        [AllowAnonymous]
        public async Task<IActionResult> BankingCurrencies(CancellationToken ct = default)
        {
            var denied = await RequireBankingAuthAsync(ct);
            if (denied != null) return denied;
            var correlationId = BankingCorrelationId;
            try
            {
                await using var conn = OpenFabricConnection();
                var sql = """
                    SELECT DISTINCT currency
                    FROM linked_bank_accounts
                    WHERE currency IS NOT NULL AND currency <> ''
                    ORDER BY currency
                    """;
                var rows = (await conn.QueryAsync<string>(sql, commandTimeout: 15)).ToList();
                if (rows.Count == 0)
                    return StatusCode(503, new { success = false, error = "currencies_unavailable", correlationId });
                return Ok(new
                {
                    status = "success",
                    correlationId,
                    currencies = rows,
                    items = rows,
                    count = rows.Count,
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "{CorrelationId} currencies unavailable", correlationId);
                return StatusCode(503, new { success = false, error = "currencies_unavailable", correlationId });
            }
        }
        // ??? FX ???????????????????????????????????????????????????????????????
        [HttpGet("api/banking/fx/rates")]
        [HttpGet("api/v1/fx/rates")]
        [AllowAnonymous]
        public async Task<IActionResult> BankingFxRates([FromQuery] int limit = 12, CancellationToken ct = default)
        {
            var denied = await RequireBankingAuthAsync(ct);
            if (denied != null) return denied;
            var correlationId = BankingCorrelationId;
            var take = Math.Clamp(limit, 1, 50);
            try
            {
                await using var conn = OpenFabricConnection();
                var sql = """
                    SELECT TOP (@take) from_currency, to_currency, rate, updated_at
                    FROM fx_rates
                    ORDER BY updated_at DESC
                    """;
                var rows = (await conn.QueryAsync(sql, new { take }, commandTimeout: 15)).AsList();
                return Ok(new
                {
                    status = "success",
                    correlationId,
                    rates = rows,
                    items = rows,
                    count = rows.Count,
                    timestamp = DateTime.UtcNow,
                    source = rows.Count > 0 ? "FabricDb" : "empty"
                });
            }
            catch (Exception ex) when (ex is Microsoft.Data.SqlClient.SqlException { Number: 208 })
            {
                _logger.LogWarning(ex, "{CorrelationId} fx_rates table missing — returning empty snapshot", correlationId);
                return Ok(new
                {
                    status = "success",
                    correlationId,
                    rates = Array.Empty<object>(),
                    items = Array.Empty<object>(),
                    count = 0,
                    timestamp = DateTime.UtcNow,
                    source = "missing_table"
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "{CorrelationId} fx rates unavailable", correlationId);
                return Ok(new
                {
                    status = "success",
                    correlationId,
                    rates = Array.Empty<object>(),
                    items = Array.Empty<object>(),
                    count = 0,
                    timestamp = DateTime.UtcNow,
                    source = "error",
                    warning = "fx_rates_unavailable"
                });
            }
        }
        [HttpGet("api/banking/fx/convert")]
        [HttpGet("api/v1/fx/convert")]
        [AllowAnonymous]
        public async Task<IActionResult> BankingFxConvert(
            [FromQuery] string? from,
            [FromQuery] string? to,
            [FromQuery] string amount = "1",
            CancellationToken ct = default)
        {
            var denied = await RequireBankingAuthAsync(ct);
            if (denied != null) return denied;
            if (string.IsNullOrWhiteSpace(from) || string.IsNullOrWhiteSpace(to))
                return BadRequest(new { error = "from and to are required", correlationId = BankingCorrelationId });
            if (!decimal.TryParse(amount, System.Globalization.NumberStyles.Any,
                    System.Globalization.CultureInfo.InvariantCulture, out var amt) || amt <= 0)
                return BadRequest(new { error = "amount must be positive", correlationId = BankingCorrelationId });
            var correlationId = BankingCorrelationId;
            var fromC = from.ToUpperInvariant();
            var toC = to.ToUpperInvariant();
            try
            {
                await using var conn = OpenFabricConnection();
                var sql = """
                    SELECT TOP 1 rate FROM fx_rates
                    WHERE upper(from_currency) = @fromC AND upper(to_currency) = @toC
                    ORDER BY updated_at DESC
                    """;
                var rate = await conn.QuerySingleOrDefaultAsync<decimal?>(sql, new { fromC, toC }, commandTimeout: 15);
                if (rate is null or <= 0)
                    return StatusCode(503, new { success = false, error = "fx_pair_unavailable", from = fromC, to = toC, correlationId });
                var converted = Math.Round(amt * rate.Value, 2, MidpointRounding.ToEven);
                return Ok(new
                {
                    status = "success",
                    correlationId,
                    from = fromC,
                    to = toC,
                    amount = amt,
                    rate = rate.Value,
                    converted,
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "{CorrelationId} fx convert unavailable {From}->{To}", correlationId, fromC, toC);
                return StatusCode(503, new { success = false, error = "fx_convert_unavailable", correlationId });
            }
        }
        [HttpGet("api/banking/transfer-review/contract")]
        [AllowAnonymous]
        public async Task<IActionResult> BankingTransferReviewContract(CancellationToken ct = default)
        {
            var denied = await RequireBankingAuthAsync(ct);
            if (denied != null) return denied;
            return Ok(new { version = 2, sourceAccountValidation = true,
                financialExecution = false, approvalPolicy = "delegated-authority" });
        }
        [HttpPost("api/banking/insurance/record-assessment")]
        public async Task<IActionResult> BankingInsuranceRecordAssessment(
            [FromBody] InsuranceEvidenceRequest request, CancellationToken ct = default)
        {
            var denied = await RequireBankingAuthAsync(ct);
            if (denied != null) return denied;
            Response.Headers.CacheControl = "no-store";
            var correlationId = BankingCorrelationId;
            try
            {
                var result = await new InsuranceEvidenceService(_configuration, _dbConnections).AssessAsync(request, ct);
                if (result is null)
                    return NotFound(new { error = "claim_coverage_not_found_in_tenant_fund", correlationId });
                await HttpContext.RequestServices.GetRequiredService<global::Common.Fabric.Audit.IAuditTrail>()
                    .LogAsync("InsuranceRecordsAssessed", new {
                        correlationId, causationId = correlationId, tenantId = request.TenantId,
                        claimId = result.ClaimId, status = result.Status, timestampUtc = result.AsOfUtc,
                        financialExecution = false, coverageVerified = false,
                        backingStatus = result.BackingAssessment?.Status, backingVerified = false,
                        backingFailedChecks = result.BackingAssessment?.Checks.Where(check => !check.Passed).Select(check => check.Code).ToArray()
                    });
                await HttpContext.RequestServices.GetRequiredService<global::Common.Fabric.Messaging.IMessageBus>()
                    .PublishAsync("insurance.records.assessed", new {
                        eventType = "insurance.records.assessed", correlationId, causationId = correlationId,
                        tenantId = request.TenantId, claimId = result.ClaimId, status = result.Status,
                        timestampUtc = result.AsOfUtc, financialExecution = false, coverageVerified = false,
                        backingStatus = result.BackingAssessment?.Status, backingVerified = false,
                        backingFailedChecks = result.BackingAssessment?.Checks.Where(check => !check.Passed).Select(check => check.Code).ToArray()
                    });
                return Ok(result);
            }
            catch (ArgumentException)
            {
                return BadRequest(new { error = "invalid_insurance_assessment_request", correlationId });
            }
            catch (Exception ex)
            {
                _logger.LogError("Insurance assessment unavailable correlationId={CorrelationId} errorType={ErrorType}",
                    correlationId, ex.GetType().Name);
                try
                {
                    await HttpContext.RequestServices.GetRequiredService<global::Common.Fabric.Messaging.IMessageBus>()
                        .PublishAsync("korenet-infrastructure-errors", new {
                            eventType = "insurance.assessment.failed", correlationId, causationId = correlationId,
                            severity = "HIGH", source = "banking-insurance-evidence", timestampUtc = DateTime.UtcNow,
                            errorType = ex.GetType().Name
                        });
                }
                catch (Exception publishError)
                {
                    _logger.LogError("Insurance error publication failed correlationId={CorrelationId} errorType={ErrorType}",
                        correlationId, publishError.GetType().Name);
                }
                return StatusCode(503, new { error = "insurance_evidence_unavailable", correlationId });
            }
        }
        [HttpPost("api/banking/transfers")]
        [HttpPost("banking/transfers")]
        public async Task<IActionResult> BankingTransfer(
            [FromBody] Dictionary<string, object?>? payload,
            CancellationToken ct = default)
        {
            var denied = await RequireBankingAuthAsync(ct: ct);
            if (denied != null) return denied;
            payload ??= new Dictionary<string, object?>();
            var correlationId = BankingCorrelationId;
            var reference = payload.TryGetValue("reference", out var refObj) && refObj != null
                ? refObj.ToString()!.Trim()
                : string.Empty;
            if (string.IsNullOrWhiteSpace(reference))
                reference = $"BP-{DateTime.UtcNow:yyyyMMddHHmmss}-{correlationId[..Math.Min(8, correlationId.Length)]}";
            if (!TryParseTransferAmount(payload, out var amount))
                return BadRequest(new { error = "amount_required", correlationId });
            var currency = payload.TryGetValue("currency", out var cur) ? cur?.ToString()?.ToUpperInvariant() : null;
            if (string.IsNullOrWhiteSpace(currency))
                return BadRequest(new { error = "currency_required", correlationId });
            var corridor = payload.TryGetValue("rail", out var rail) ? rail?.ToString() : "internal";
            var beneficiary = payload.TryGetValue("beneficiary", out var ben) ? ben?.ToString() : null;
            var originator = payload.TryGetValue("originator_email", out var org) ? org?.ToString() : null;
            var beneficiaryName = payload.TryGetValue("beneficiary_name", out var benName) ? benName?.ToString() : null;
            var swiftBic = payload.TryGetValue("swift_bic", out var bic) ? bic?.ToString() : null;
            var sourceAccountId = payload.TryGetValue("source_account_id", out var source) ? source?.ToString() : null;
            if (string.IsNullOrWhiteSpace(beneficiary) || string.IsNullOrWhiteSpace(beneficiaryName) ||
                string.IsNullOrWhiteSpace(originator) || string.IsNullOrWhiteSpace(corridor))
                return BadRequest(new { error = "beneficiary_originator_and_rail_required", correlationId });
            try
            {
                if (sourceAccountId != null)
                {
                    if (!Guid.TryParse(sourceAccountId, out var sourceId))
                        return BadRequest(new { error = "invalid_source_account_id", correlationId });
                    await using var sourceConnection = OpenFabricConnection();
                    var authorizedSource = await sourceConnection.QuerySingleAsync<bool>(
                        """
                        SELECT CAST(CASE WHEN EXISTS (
                            SELECT 1 FROM linked_bank_accounts
                            WHERE id = @sourceId AND currency = @currency
                              AND (lower(linked_by) = @originator OR lower(kore_id) = @originator)
                        ) THEN 1 ELSE 0 END AS bit)
                        """,
                        new { sourceId, currency, originator = NormalizeBankingEmail(originator) },
                        commandTimeout: 30);
                    if (!authorizedSource)
                        return StatusCode(403, new { error = "source_account_not_authorized", correlationId });
                    sourceAccountId = sourceId.ToString();
                }
                var approvalValue = await ResolveApprovalValueZarAsync(amount, currency, ct);
                var approvalWorkflow = HttpContext.RequestServices.GetRequiredService<IApprovalWorkflowService>();
                var review = await approvalWorkflow.CreateKoreBankTransferReviewAsync(new KoreBankTransferReviewRequest
                {
                    SourceAccountId = sourceAccountId,
                    Amount = amount,
                    Currency = currency,
                    ApprovalAmountZar = approvalValue.AmountZar,
                    FxRateToZar = approvalValue.RateToZar,
                    BeneficiaryAccount = beneficiary,
                    BeneficiaryName = beneficiaryName,
                    Originator = originator,
                    Rail = corridor,
                    Reference = reference,
                    SwiftBic = swiftBic
                }, ct);
                _logger.LogInformation(
                    "{CorrelationId} KoreBank review requested requestId={RequestId} originator={Originator}",
                    correlationId, review.RequestId, originator);
                return Ok(new
                {
                    status = "pending_checker",
                    correlationId,
                    sourceAccountId,
                    reference,
                    requestId = review.RequestId,
                    paymentId = review.PaymentId,
                    approvalBand = review.ApprovalBand,
                    approvalAmountZar = review.ApprovalAmountZar,
                    requiredApprovalCount = review.RequiredApprovalCount,
                    requiredApproverRoles = review.RequiredApprovers,
                    expiresAt = review.ExpiresAt,
                    financialExecution = false,
                    timestamp = DateTime.UtcNow
                });
            }
            catch (KeyNotFoundException ex)
            {
                return StatusCode(503, new { error = ex.Message, correlationId });
            }
            catch (ArgumentException ex)
            {
                return BadRequest(new { error = ex.Message, correlationId });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "{CorrelationId} KoreBank review request failed reference={Reference}", correlationId, reference);
                return StatusCode(503, new
                {
                    success = false,
                    error = "review_request_failed",
                    correlationId,
                    reference,
                    timestamp = DateTime.UtcNow
                });
            }
        }
        private async Task<(decimal AmountZar, decimal RateToZar)> ResolveApprovalValueZarAsync(
            decimal amount,
            string currency,
            CancellationToken cancellationToken)
        {
            if (string.Equals(currency, "ZAR", StringComparison.OrdinalIgnoreCase))
                return (amount, 1m);
            await using var conn = OpenFabricConnection();
            const string sql = """
                SELECT TOP 1 rate FROM fx_rates
                WHERE upper(from_currency) = @currency AND upper(to_currency) = 'ZAR'
                ORDER BY updated_at DESC
                """;
            var command = new CommandDefinition(
                sql,
                new { currency = currency.ToUpperInvariant() },
                commandTimeout: 15,
                cancellationToken: cancellationToken);
            var rate = await conn.QuerySingleOrDefaultAsync<decimal?>(command);
            if (rate is null or <= 0)
                throw new KeyNotFoundException($"approval_fx_rate_unavailable:{currency.ToUpperInvariant()}-ZAR");
            return (amount * rate.Value, rate.Value);
        }
        private static bool TryParseTransferAmount(Dictionary<string, object?> payload, out decimal amount)
        {
            amount = 0m;
            if (!payload.TryGetValue("amount", out var raw) || raw is null)
                return false;
            return raw switch
            {
                decimal d => d > 0 && (amount = d) > 0,
                double dbl => dbl > 0 && (amount = (decimal)dbl) > 0,
                float f => f > 0 && (amount = (decimal)f) > 0,
                int i => i > 0 && (amount = i) > 0,
                long l => l > 0 && (amount = l) > 0,
                string s => decimal.TryParse(s, System.Globalization.NumberStyles.Any,
                    System.Globalization.CultureInfo.InvariantCulture, out amount) && amount > 0,
                System.Text.Json.JsonElement el when el.ValueKind == System.Text.Json.JsonValueKind.Number =>
                    el.TryGetDecimal(out amount) && amount > 0,
                _ => false
            };
        }
    }
}
