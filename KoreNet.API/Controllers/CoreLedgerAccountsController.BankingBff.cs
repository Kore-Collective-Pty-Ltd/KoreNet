<<<<<<< HEAD
using System;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http;
using System.Threading;
using System.Threading.Tasks;
using Dapper;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Npgsql;
using Sentinel.LedgerFinality.Enums;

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

        private NpgsqlConnection OpenFabricConnection()
        {
            var cs = _configuration.GetConnectionString("Default")
                     ?? _configuration["ConnectionStrings:Default"]
                     ?? _configuration.GetConnectionString("FabricDb")
                     ?? _configuration["ConnectionStrings:FabricDb"]
                     ?? _configuration.GetConnectionString("PostgresConnection")
                     ?? _configuration["ConnectionStrings:PostgresConnection"]
                     ?? Environment.GetEnvironmentVariable("DATABASE_URL")
                     ?? Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING")
                     ?? Environment.GetEnvironmentVariable("DATABASE_CONNECTION_STRING");

            if (string.IsNullOrWhiteSpace(cs))
                throw new InvalidOperationException("PostgreSQL connection string not configured");

            return new NpgsqlConnection(cs);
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

            try
            {
                await using var conn = OpenFabricConnection();
                var sql = """
                    SELECT id, vault_id, kore_id, role, account_name, bank_name,
                           swift_code, account_number, currency, jurisdiction,
                           available_balance AS balance, pending_balance,
                           is_reconciled, linked_at AS last_activity_at, linked_by
                    FROM linked_bank_accounts
                    WHERE (@email = '' OR lower(linked_by) = @email OR lower(kore_id) = @email)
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
            var take = Math.Clamp(limit, 1, 500);

            try
            {
                await using var conn = OpenFabricConnection();
                var sql = """
                    SELECT "Id" AS id, "Corridor" AS corridor,
                           ("AmountMinorUnits"::numeric / 100.0) AS amount,
                           "Currency" AS currency, "Uetr" AS reference,
                           "CreatedAt" AS created_at, "CurrentState" AS status
                    FROM ledger_finality.transactions
                    ORDER BY "CreatedAt" DESC
                    LIMIT @take
                    """;

                var rows = (await conn.QueryAsync(sql, new { take }, commandTimeout: 30)).AsList();

                return Ok(new
                {
                    status = "success",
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
                _logger.LogError(ex, "{CorrelationId} banking transactions unavailable", correlationId);
                return StatusCode(503, new { success = false, error = "transactions_unavailable", correlationId });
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

            try
            {
                await using var conn = OpenFabricConnection();
                var sql = """
                    SELECT *
                    FROM (
                        SELECT id,
                               role AS card_type,
                               CASE WHEN is_reconciled THEN 'active' ELSE 'pending' END AS card_status,
                               currency,
                               account_name AS holder_name,
                               account_number AS masked_number,
                               bank_name AS network,
                               available_balance AS available_credit,
                               pending_balance AS credit_limit,
                               vault_id,
                               linked_at,
                               NULL::text AS expiry,
                               'linked_bank_accounts' AS source
                        FROM linked_bank_accounts
                        WHERE (@email = '' OR lower(linked_by) = @email OR lower(kore_id) = @email)
                          AND role IN ('virtual_card', 'card', 'treasury', 'nostro', 'correspondent')

                        UNION ALL

                        SELECT cr."Id" AS id,
                               CASE WHEN cr."IsVirtual" THEN 'virtual_card'
                                    ELSE lower(COALESCE(cr."CardType", 'card')) END AS card_type,
                               CASE WHEN lower(COALESCE(cr."Status", '')) IN ('active', 'activated')
                                         OR lower(COALESCE(cr."CardBrand", '')) LIKE '%koreone%'
                                    THEN 'active'
                                    ELSE lower(COALESCE(cr."Status", 'pending')) END AS card_status,
                               cr."Currency" AS currency,
                               cr."CardholderName" AS holder_name,
                               ('**** **** **** ' || COALESCE(cr."LastFourDigits", '0000')) AS masked_number,
                               cr."CardBrand" AS network,
                               COALESCE(cr."MonthlyLimit", 0)::numeric AS available_credit,
                               COALESCE(cr."DailyLimit", 0)::numeric AS credit_limit,
                               cr."VaultId" AS vault_id,
                               COALESCE(cr."ActivatedAt", cr."CreatedAt") AS linked_at,
                               CASE WHEN cr."ExpiryMonth" IS NOT NULL AND cr."ExpiryYear" IS NOT NULL
                                    THEN lpad(cr."ExpiryMonth"::text, 2, '0') || '/' || right(cr."ExpiryYear"::text, 2)
                                    ELSE NULL END AS expiry,
                               'CardRecords' AS source
                        FROM "CardRecords" cr
                        WHERE @email <> ''
                          AND (
                              lower(COALESCE(cr."CardholderEmail", '')) = @email
                              OR lower(COALESCE(cr."CardholderEmail", '')) = replace(@email, '@korenet.cloud', '@korecollective.co.za')
                              OR lower(COALESCE(cr."CardholderEmail", '')) = replace(@email, '@korecollective.co.za', '@korenet.cloud')
                              OR (
                                  lower(COALESCE(cr."CardholderName", '')) <> ''
                                  AND lower(COALESCE(cr."CardholderName", '')) LIKE '%' || split_part(@email, '@', 1) || '%'
                              )
                          )
                    ) cards
                    ORDER BY
                        CASE WHEN lower(network) LIKE '%koreone%' THEN 0
                             WHEN card_type = 'virtual_card' THEN 1
                             ELSE 2 END,
                        linked_at DESC NULLS LAST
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

            try
            {
                await using var conn = OpenFabricConnection();
                var sql = """
                    SELECT DISTINCT bank_name, swift_code AS swift_bic, jurisdiction AS corridor, currency,
                           COUNT(*) AS account_count
                    FROM linked_bank_accounts
                    WHERE (@email = '' OR lower(linked_by) = @email OR lower(kore_id) = @email)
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

            try
            {
                await using var conn = OpenFabricConnection();
                var sql = """
                    SELECT id, bank_name, account_name, account_number AS account_number_masked, currency,
                           available_balance AS balance, jurisdiction AS corridor, linked_at AS last_activity_at
                    FROM linked_bank_accounts
                    WHERE (@email = '' OR lower(linked_by) = @email OR lower(kore_id) = @email)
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
            var take = Math.Clamp(limit, 1, 500);

            try
            {
                await using var conn = OpenFabricConnection();
                var sql = """
                    SELECT "Id" AS id, "Corridor" AS corridor,
                           ("AmountMinorUnits"::numeric / 100.0) AS amount,
                           "Currency" AS currency, "Uetr" AS reference,
                           "CreatedAt" AS created_at, "CurrentState" AS status,
                           'ledger_finality' AS statement_type
                    FROM ledger_finality.transactions
                    ORDER BY "CreatedAt" DESC
                    LIMIT @take
                    """;

                var rows = (await conn.QueryAsync(sql, new { take }, commandTimeout: 30)).AsList();

                return Ok(new
                {
                    status = "success",
                    correlationId,
                    email = normalizedEmail,
                    statements = rows,
                    items = rows,
                    count = rows.Count,
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "{CorrelationId} banking/statements unavailable", correlationId);
                return StatusCode(503, new { success = false, error = "statements_unavailable", correlationId });
            }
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
                    SELECT from_currency, to_currency, rate, updated_at
                    FROM fx_rates
                    ORDER BY updated_at DESC NULLS LAST
                    LIMIT @take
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
            catch (PostgresException ex) when (ex.SqlState is "42P01")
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
                    SELECT rate FROM fx_rates
                    WHERE upper(from_currency) = @fromC AND upper(to_currency) = @toC
                    ORDER BY updated_at DESC NULLS LAST
                    LIMIT 1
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

        [HttpPost("api/banking/transfers")]
        [HttpPost("banking/transfers")]
        [AllowAnonymous]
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

            try
            {
                await using var conn = OpenFabricConnection();
                var senderBank = (_configuration["BankingBff:SenderBankCode"]
                                  ?? Environment.GetEnvironmentVariable("BANKING_BFF_SENDER_BANK")
                                  ?? "KORENET").Trim();
                var receiverBank = (_configuration["BankingBff:ReceiverBankCode"]
                                    ?? Environment.GetEnvironmentVariable("BANKING_BFF_RECEIVER_BANK")
                                    ?? "KORENETHQ").Trim();
                var accountType = "RETAIL";
                var railType = string.IsNullOrWhiteSpace(corridor) ? "internal" : corridor.Trim();
                var initiatedState = (int)LedgerState.INITIATED;
                var sql = """
                    INSERT INTO ledger_finality.transactions
                        ("Id", "KoreId", "Uetr", "CurrentState", "StateVersion",
                         "AmountMinorUnits", "Currency", "SenderBankCode", "ReceiverBankCode",
                         "Corridor", "AccountType", "RailType",
                         "InitiatedAt", "IsInViolation", "IsFrozen", "EscalationTier",
                         "CreatedAt", "UpdatedAt")
                    VALUES
                        (gen_random_uuid(), @koreId, @reference, @initiatedState, 1,
                         (@amount * 100)::bigint, @currency, @senderBank, @receiverBank,
                         @corridor, @accountType, @railType,
                         NOW() AT TIME ZONE 'utc', false, false, 0,
                         NOW() AT TIME ZONE 'utc', NOW() AT TIME ZONE 'utc')
                    RETURNING "Id" AS id, "Corridor" AS corridor, ("AmountMinorUnits"::numeric / 100.0) AS amount,
                              "Currency" AS currency, "Uetr" AS reference, "CurrentState" AS status, "CreatedAt" AS created_at
                    """;

                var row = await conn.QuerySingleAsync(sql, new
                {
                    koreId = reference,
                    corridor = railType,
                    amount,
                    currency,
                    reference,
                    initiatedState,
                    senderBank,
                    receiverBank,
                    accountType,
                    railType
                }, commandTimeout: 30);

                _logger.LogInformation(
                    "{CorrelationId} banking transfer persisted reference={Reference} beneficiary={Beneficiary} originator={Originator}",
                    correlationId, reference, beneficiary, originator);

                return Ok(new
                {
                    status = "accepted",
                    correlationId,
                    reference,
                    id = row.id?.ToString() ?? reference,
                    transaction = row,
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "{CorrelationId} banking transfer failed reference={Reference}", correlationId, reference);
                return StatusCode(503, new
                {
                    success = false,
                    error = "transfer_failed",
                    correlationId,
                    reference,
                    timestamp = DateTime.UtcNow
                });
            }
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
=======
using System;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http;
using System.Threading;
using System.Threading.Tasks;
using Dapper;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Npgsql;
using Sentinel.LedgerFinality.Enums;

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

        private NpgsqlConnection OpenFabricConnection()
        {
            var cs = _configuration.GetConnectionString("Default")
                     ?? _configuration["ConnectionStrings:Default"]
                     ?? _configuration.GetConnectionString("FabricDb")
                     ?? _configuration["ConnectionStrings:FabricDb"]
                     ?? _configuration.GetConnectionString("PostgresConnection")
                     ?? _configuration["ConnectionStrings:PostgresConnection"]
                     ?? Environment.GetEnvironmentVariable("DATABASE_URL")
                     ?? Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING")
                     ?? Environment.GetEnvironmentVariable("DATABASE_CONNECTION_STRING");

            if (string.IsNullOrWhiteSpace(cs))
                throw new InvalidOperationException("PostgreSQL connection string not configured");

            return new NpgsqlConnection(cs);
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

            try
            {
                await using var conn = OpenFabricConnection();
                var sql = """
                    SELECT id, vault_id, kore_id, role, account_name, bank_name,
                           swift_code, account_number, currency, jurisdiction,
                           available_balance AS balance, pending_balance,
                           is_reconciled, linked_at AS last_activity_at, linked_by
                    FROM linked_bank_accounts
                    WHERE (@email = '' OR lower(linked_by) = @email OR lower(kore_id) = @email)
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
            var take = Math.Clamp(limit, 1, 500);

            try
            {
                await using var conn = OpenFabricConnection();
                var sql = """
                    SELECT "Id" AS id, "Corridor" AS corridor,
                           ("AmountMinorUnits"::numeric / 100.0) AS amount,
                           "Currency" AS currency, "Uetr" AS reference,
                           "CreatedAt" AS created_at, "CurrentState" AS status
                    FROM ledger_finality.transactions
                    ORDER BY "CreatedAt" DESC
                    LIMIT @take
                    """;

                var rows = (await conn.QueryAsync(sql, new { take }, commandTimeout: 30)).AsList();

                return Ok(new
                {
                    status = "success",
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
                _logger.LogError(ex, "{CorrelationId} banking transactions unavailable", correlationId);
                return StatusCode(503, new { success = false, error = "transactions_unavailable", correlationId });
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

            try
            {
                await using var conn = OpenFabricConnection();
                var sql = """
                    SELECT *
                    FROM (
                        SELECT id,
                               role AS card_type,
                               CASE WHEN is_reconciled THEN 'active' ELSE 'pending' END AS card_status,
                               currency,
                               account_name AS holder_name,
                               account_number AS masked_number,
                               bank_name AS network,
                               available_balance AS available_credit,
                               pending_balance AS credit_limit,
                               vault_id,
                               linked_at,
                               NULL::text AS expiry,
                               'linked_bank_accounts' AS source
                        FROM linked_bank_accounts
                        WHERE (@email = '' OR lower(linked_by) = @email OR lower(kore_id) = @email)
                          AND role IN ('virtual_card', 'card', 'treasury', 'nostro', 'correspondent')

                        UNION ALL

                        SELECT cr."Id" AS id,
                               CASE WHEN cr."IsVirtual" THEN 'virtual_card'
                                    ELSE lower(COALESCE(cr."CardType", 'card')) END AS card_type,
                               CASE WHEN lower(COALESCE(cr."Status", '')) IN ('active', 'activated')
                                         OR lower(COALESCE(cr."CardBrand", '')) LIKE '%koreone%'
                                    THEN 'active'
                                    ELSE lower(COALESCE(cr."Status", 'pending')) END AS card_status,
                               cr."Currency" AS currency,
                               cr."CardholderName" AS holder_name,
                               ('**** **** **** ' || COALESCE(cr."LastFourDigits", '0000')) AS masked_number,
                               cr."CardBrand" AS network,
                               COALESCE(cr."MonthlyLimit", 0)::numeric AS available_credit,
                               COALESCE(cr."DailyLimit", 0)::numeric AS credit_limit,
                               cr."VaultId" AS vault_id,
                               COALESCE(cr."ActivatedAt", cr."CreatedAt") AS linked_at,
                               CASE WHEN cr."ExpiryMonth" IS NOT NULL AND cr."ExpiryYear" IS NOT NULL
                                    THEN lpad(cr."ExpiryMonth"::text, 2, '0') || '/' || right(cr."ExpiryYear"::text, 2)
                                    ELSE NULL END AS expiry,
                               'CardRecords' AS source
                        FROM "CardRecords" cr
                        WHERE @email <> ''
                          AND (
                              lower(COALESCE(cr."CardholderEmail", '')) = @email
                              OR lower(COALESCE(cr."CardholderEmail", '')) = replace(@email, '@korenet.cloud', '@korecollective.co.za')
                              OR lower(COALESCE(cr."CardholderEmail", '')) = replace(@email, '@korecollective.co.za', '@korenet.cloud')
                              OR (
                                  lower(COALESCE(cr."CardholderName", '')) <> ''
                                  AND lower(COALESCE(cr."CardholderName", '')) LIKE '%' || split_part(@email, '@', 1) || '%'
                              )
                          )
                    ) cards
                    ORDER BY
                        CASE WHEN lower(network) LIKE '%koreone%' THEN 0
                             WHEN card_type = 'virtual_card' THEN 1
                             ELSE 2 END,
                        linked_at DESC NULLS LAST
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

            try
            {
                await using var conn = OpenFabricConnection();
                var sql = """
                    SELECT DISTINCT bank_name, swift_code AS swift_bic, jurisdiction AS corridor, currency,
                           COUNT(*) AS account_count
                    FROM linked_bank_accounts
                    WHERE (@email = '' OR lower(linked_by) = @email OR lower(kore_id) = @email)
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

            try
            {
                await using var conn = OpenFabricConnection();
                var sql = """
                    SELECT id, bank_name, account_name, account_number AS account_number_masked, currency,
                           available_balance AS balance, jurisdiction AS corridor, linked_at AS last_activity_at
                    FROM linked_bank_accounts
                    WHERE (@email = '' OR lower(linked_by) = @email OR lower(kore_id) = @email)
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
            var take = Math.Clamp(limit, 1, 500);

            try
            {
                await using var conn = OpenFabricConnection();
                var sql = """
                    SELECT "Id" AS id, "Corridor" AS corridor,
                           ("AmountMinorUnits"::numeric / 100.0) AS amount,
                           "Currency" AS currency, "Uetr" AS reference,
                           "CreatedAt" AS created_at, "CurrentState" AS status,
                           'ledger_finality' AS statement_type
                    FROM ledger_finality.transactions
                    ORDER BY "CreatedAt" DESC
                    LIMIT @take
                    """;

                var rows = (await conn.QueryAsync(sql, new { take }, commandTimeout: 30)).AsList();

                return Ok(new
                {
                    status = "success",
                    correlationId,
                    email = normalizedEmail,
                    statements = rows,
                    items = rows,
                    count = rows.Count,
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "{CorrelationId} banking/statements unavailable", correlationId);
                return StatusCode(503, new { success = false, error = "statements_unavailable", correlationId });
            }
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
                    SELECT from_currency, to_currency, rate, updated_at
                    FROM fx_rates
                    ORDER BY updated_at DESC NULLS LAST
                    LIMIT @take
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
            catch (PostgresException ex) when (ex.SqlState is "42P01")
            {
                _logger.LogWarning(ex, "{CorrelationId} fx_rates table missing", correlationId);
                return StatusCode(503, new
                {
                    success = false,
                    correlationId,
                    error = "fx_rates_table_missing",
                    rates = Array.Empty<object>(),
                    items = Array.Empty<object>(),
                    count = 0,
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "{CorrelationId} fx rates unavailable", correlationId);
                return StatusCode(503, new
                {
                    success = false,
                    correlationId,
                    error = "fx_rates_unavailable",
                    rates = Array.Empty<object>(),
                    items = Array.Empty<object>(),
                    count = 0,
                    timestamp = DateTime.UtcNow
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
                    SELECT rate FROM fx_rates
                    WHERE upper(from_currency) = @fromC AND upper(to_currency) = @toC
                    ORDER BY updated_at DESC NULLS LAST
                    LIMIT 1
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

        [HttpPost("api/banking/transfers")]
                [AllowAnonymous]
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

            try
            {
                await using var conn = OpenFabricConnection();
                var senderBank = (_configuration["BankingBff:SenderBankCode"]
                                  ?? Environment.GetEnvironmentVariable("BANKING_BFF_SENDER_BANK")
                                  ?? "KORENET").Trim();
                var receiverBank = (_configuration["BankingBff:ReceiverBankCode"]
                                    ?? Environment.GetEnvironmentVariable("BANKING_BFF_RECEIVER_BANK")
                                    ?? "KORENETHQ").Trim();
                var accountType = "RETAIL";
                var railType = string.IsNullOrWhiteSpace(corridor) ? "internal" : corridor.Trim();
                var initiatedState = (int)LedgerState.INITIATED;
                var sql = """
                    INSERT INTO ledger_finality.transactions
                        ("Id", "KoreId", "Uetr", "CurrentState", "StateVersion",
                         "AmountMinorUnits", "Currency", "SenderBankCode", "ReceiverBankCode",
                         "Corridor", "AccountType", "RailType",
                         "InitiatedAt", "IsInViolation", "IsFrozen", "EscalationTier",
                         "CreatedAt", "UpdatedAt")
                    VALUES
                        (gen_random_uuid(), @koreId, @reference, @initiatedState, 1,
                         (@amount * 100)::bigint, @currency, @senderBank, @receiverBank,
                         @corridor, @accountType, @railType,
                         NOW() AT TIME ZONE 'utc', false, false, 0,
                         NOW() AT TIME ZONE 'utc', NOW() AT TIME ZONE 'utc')
                    RETURNING "Id" AS id, "Corridor" AS corridor, ("AmountMinorUnits"::numeric / 100.0) AS amount,
                              "Currency" AS currency, "Uetr" AS reference, "CurrentState" AS status, "CreatedAt" AS created_at
                    """;

                var row = await conn.QuerySingleAsync(sql, new
                {
                    koreId = reference,
                    corridor = railType,
                    amount,
                    currency,
                    reference,
                    initiatedState,
                    senderBank,
                    receiverBank,
                    accountType,
                    railType
                }, commandTimeout: 30);

                _logger.LogInformation(
                    "{CorrelationId} banking transfer persisted reference={Reference} beneficiary={Beneficiary} originator={Originator}",
                    correlationId, reference, beneficiary, originator);

                return Ok(new
                {
                    status = "accepted",
                    correlationId,
                    reference,
                    id = row.id?.ToString() ?? reference,
                    transaction = row,
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "{CorrelationId} banking transfer failed reference={Reference}", correlationId, reference);
                return StatusCode(503, new
                {
                    success = false,
                    error = "transfer_failed",
                    correlationId,
                    reference,
                    timestamp = DateTime.UtcNow
                });
            }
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
>>>>>>> origin/main
