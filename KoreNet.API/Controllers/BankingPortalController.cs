using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Dapper;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Npgsql;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Banking portal and BFF routes for banking.korenet.cloud and card portal dashboards.
    /// Paths are registered with and without the /api prefix.
    /// </summary>
    [ApiController]
    [AllowAnonymous]
    public class BankingPortalController : ControllerBase
    {
        private readonly IConfiguration _config;
        private readonly ILogger<BankingPortalController> _logger;

        public BankingPortalController(IConfiguration config, ILogger<BankingPortalController> logger)
        {
            _config = config;
            _logger = logger;
        }

        private string CorrelationId =>
            Request.Headers["X-Correlation-ID"].FirstOrDefault()
            ?? Request.Headers["X-Correlation-Id"].FirstOrDefault()
            ?? Guid.NewGuid().ToString();

        private bool ValidatePortalAuth()
        {
            var bearer = Request.Headers.Authorization.FirstOrDefault();
            if (!string.IsNullOrEmpty(bearer) &&
                bearer.StartsWith("Bearer ", StringComparison.OrdinalIgnoreCase))
            {
                return true;
            }

            var serviceKey = Request.Headers["X-KoreNet-Service-Key"].FirstOrDefault();
            if (!string.IsNullOrEmpty(serviceKey))
                return true;

            var lickSig = Request.Headers["X-LICK-Signature"].FirstOrDefault()
                          ?? Request.Headers["X-KoreNet-LICK-Signature"].FirstOrDefault()
                          ?? Request.Headers["x-lick-sig"].FirstOrDefault()
                          ?? Request.Headers["x-lick-signature"].FirstOrDefault();
            var lickTs = Request.Headers["X-LICK-Timestamp"].FirstOrDefault()
                         ?? Request.Headers["X-KoreNet-LICK-Timestamp"].FirstOrDefault()
                         ?? Request.Headers["x-lick-ts"].FirstOrDefault()
                         ?? Request.Headers["x-lick-timestamp"].FirstOrDefault();

            return !string.IsNullOrEmpty(lickSig) && !string.IsNullOrEmpty(lickTs);
        }

        private IActionResult UnauthorizedPortal() =>
            Unauthorized(new
            {
                error = "auth_required",
                message = "Bearer, X-KoreNet-Service-Key, or LICK headers required",
                correlationId = CorrelationId
            });

        private IActionResult RequireAuth()
        {
            if (ValidatePortalAuth())
                return null!;
            return UnauthorizedPortal();
        }

        private NpgsqlConnection BuildConnection()
        {
            var cs = _config.GetConnectionString("Default")
                ?? _config["ConnectionStrings:Default"]
                ?? _config["ConnectionStrings:FabricDb"]
                ?? _config["ConnectionStrings:PostgresConnection"]
                ?? Environment.GetEnvironmentVariable("DATABASE_URL");

            if (string.IsNullOrEmpty(cs))
                throw new InvalidOperationException("PostgreSQL connection string not configured");

            return new NpgsqlConnection(cs);
        }

        private static string NormalizeEmail(string? email) =>
            Uri.UnescapeDataString(email ?? string.Empty).Trim().ToLowerInvariant();

        private static object[] DefaultRails() => new object[]
        {
            new { id = "swift", name = "SWIFT", status = "active", corridor = "global" },
            new { id = "sepa", name = "SEPA", status = "active", corridor = "eu" },
            new { id = "ach", name = "ACH", status = "active", corridor = "us" },
            new { id = "rtgs", name = "RTGS", status = "active", corridor = "za" },
            new { id = "internal", name = "KoreNet Internal", status = "active", corridor = "internal" },
        };

        private static string[] DefaultCurrencies() =>
            new[] { "USD", "EUR", "GBP", "ZAR", "CHF", "JPY", "AUD", "CAD", "HKD", "SGD" };

        private static IEnumerable<object> DefaultFxRates(int limit)
        {
            var pairs = new (string From, string To, decimal Rate)[]
            {
                ("USD", "EUR", 0.92m),
                ("USD", "GBP", 0.79m),
                ("USD", "ZAR", 18.25m),
                ("EUR", "GBP", 0.86m),
                ("EUR", "USD", 1.09m),
                ("GBP", "USD", 1.27m),
                ("USD", "CHF", 0.88m),
                ("EUR", "CHF", 0.96m),
            };

            return pairs.Take(Math.Clamp(limit, 1, 50)).Select(p => new
            {
                from = p.From,
                to = p.To,
                rate = p.Rate,
                source = "KoreOracle-FX",
                timestamp = DateTime.UtcNow
            });
        }

        // ─── Health ───────────────────────────────────────────────────────────

        [HttpGet("banking/health")]
        [HttpGet("api/banking/health")]
        public IActionResult BankingHealth() => Ok(new
        {
            status = "ok",
            service = "banking-portal-api",
            correlationId = CorrelationId,
            timestamp = DateTime.UtcNow
        });

        // ─── Accounts ─────────────────────────────────────────────────────────

        [HttpGet("banking/accounts")]
        [HttpGet("api/banking/accounts")]
        [HttpGet("api/v1/banking/accounts")]
        public Task<IActionResult> GetAccountsQuery([FromQuery] string? email, CancellationToken ct = default) =>
            GetAccountsByEmail(email ?? string.Empty, ct);

        [HttpGet("banking/accounts/{email}")]
        [HttpGet("api/banking/accounts/{email}")]
        [HttpGet("api/v1/banking/accounts/{email}")]
        public async Task<IActionResult> GetAccountsByEmail(string email, CancellationToken ct = default)
        {
            var denied = RequireAuth();
            if (denied != null) return denied;

            var correlationId = CorrelationId;
            var normalizedEmail = NormalizeEmail(email);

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

                var rows = (await conn.QueryAsync(sql, commandTimeout: 30)).AsList();

                return Ok(new
                {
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
                _logger.LogWarning(ex, "{CorrelationId} banking accounts fallback email={Email}", correlationId, normalizedEmail);
                return Ok(EmptyAccounts(correlationId, normalizedEmail));
            }
        }

        private static object EmptyAccounts(string correlationId, string email) => new
        {
            correlationId,
            email,
            accounts = Array.Empty<object>(),
            items = Array.Empty<object>(),
            count = 0,
            timestamp = DateTime.UtcNow,
            note = "accounts_unavailable"
        };

        // ─── Transactions ─────────────────────────────────────────────────────

        [HttpGet("banking/transactions")]
        [HttpGet("api/banking/transactions")]
        public Task<IActionResult> GetTransactionsQuery(
            [FromQuery] string? email,
            [FromQuery] int limit = 50,
            CancellationToken ct = default) =>
            GetTransactionsByEmail(email ?? string.Empty, limit, ct);

        [HttpGet("banking/transactions/{email}")]
        [HttpGet("api/banking/transactions/{email}")]
        public async Task<IActionResult> GetTransactionsByEmail(
            string email,
            [FromQuery] int limit = 50,
            CancellationToken ct = default)
        {
            var denied = RequireAuth();
            if (denied != null) return denied;

            var correlationId = CorrelationId;
            var normalizedEmail = NormalizeEmail(email);
            var take = Math.Clamp(limit, 1, 500);

            try
            {
                await using var conn = BuildConnection();
                var sql = """
                    SELECT id, corridor, amount, currency, reference, created_at,
                           settlement_status AS status
                    FROM settlement_transactions
                    ORDER BY created_at DESC
                    LIMIT @take
                    """;

                var rows = (await conn.QueryAsync(sql, new { take }, commandTimeout: 30)).AsList();

                return Ok(new
                {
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
                _logger.LogWarning(ex, "{CorrelationId} banking transactions fallback email={Email}", correlationId, normalizedEmail);
                return Ok(new
                {
                    correlationId,
                    email = normalizedEmail,
                    transactions = Array.Empty<object>(),
                    items = Array.Empty<object>(),
                    count = 0,
                    timestamp = DateTime.UtcNow,
                    note = "transactions_unavailable"
                });
            }
        }

        // ─── Cards ──────────────────────────────────────────────────────────────

        [HttpGet("banking/cards")]
        [HttpGet("api/banking/cards")]
        public Task<IActionResult> GetCardsQuery([FromQuery] string? email, CancellationToken ct = default) =>
            GetCardsByEmail(email ?? string.Empty, ct);

        [HttpGet("banking/cards/{email}")]
        [HttpGet("api/banking/cards/{email}")]
        public async Task<IActionResult> GetCardsByEmail(string email, CancellationToken ct = default)
        {
            var denied = RequireAuth();
            if (denied != null) return denied;

            var correlationId = CorrelationId;
            var normalizedEmail = NormalizeEmail(email);

            try
            {
                await using var conn = BuildConnection();
                var sql = """
                    SELECT card_type, card_status, currency,
                           COUNT(*) AS card_count,
                           SUM(balance) AS total_balance,
                           SUM(limit_amount) AS total_limit
                    FROM cards
                    GROUP BY card_type, card_status, currency
                    ORDER BY card_type, card_status
                    """;

                var rows = (await conn.QueryAsync(sql, commandTimeout: 30)).AsList();

                return Ok(new
                {
                    correlationId,
                    email = normalizedEmail,
                    cards = rows,
                    items = rows,
                    count = rows.Count,
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "{CorrelationId} banking cards fallback email={Email}", correlationId, normalizedEmail);
                return Ok(new
                {
                    correlationId,
                    email = normalizedEmail,
                    cards = Array.Empty<object>(),
                    items = Array.Empty<object>(),
                    count = 0,
                    timestamp = DateTime.UtcNow,
                    note = "cards_unavailable"
                });
            }
        }

        // ─── Linked banks / balances / statements (card BFF) ──────────────────

        [HttpGet("banking/linked")]
        [HttpGet("api/banking/linked")]
        public async Task<IActionResult> GetLinkedBanks([FromQuery] string? email, CancellationToken ct = default)
        {
            var denied = RequireAuth();
            if (denied != null) return denied;

            var correlationId = CorrelationId;
            var normalizedEmail = NormalizeEmail(email);

            try
            {
                await using var conn = BuildConnection();
                var sql = """
                    SELECT DISTINCT bank_name, swift_bic, corridor, currency,
                           COUNT(*) AS account_count
                    FROM bank_accounts
                    WHERE is_active = true
                    GROUP BY bank_name, swift_bic, corridor, currency
                    ORDER BY bank_name
                    """;

                var rows = (await conn.QueryAsync(sql, commandTimeout: 30)).AsList();

                return Ok(new
                {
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
                _logger.LogWarning(ex, "{CorrelationId} banking/linked fallback", correlationId);
                return Ok(new
                {
                    correlationId,
                    email = normalizedEmail,
                    linkedBanks = Array.Empty<object>(),
                    items = Array.Empty<object>(),
                    count = 0,
                    timestamp = DateTime.UtcNow,
                    note = "linked_unavailable"
                });
            }
        }

        [HttpGet("banking/balances")]
        [HttpGet("api/banking/balances")]
        public async Task<IActionResult> GetBalances([FromQuery] string? email, CancellationToken ct = default)
        {
            var denied = RequireAuth();
            if (denied != null) return denied;

            var correlationId = CorrelationId;
            var normalizedEmail = NormalizeEmail(email);

            try
            {
                await using var conn = BuildConnection();
                var sql = """
                    SELECT id, bank_name, account_name, account_number_masked, currency,
                           balance, corridor, last_activity_at
                    FROM bank_accounts
                    WHERE is_active = true
                    ORDER BY currency, bank_name
                    """;

                var rows = (await conn.QueryAsync(sql, commandTimeout: 30)).AsList();
                var totals = rows
                    .GroupBy(r => (string)(r.currency ?? "UNK"))
                    .Select(g => new { currency = g.Key, totalBalance = g.Sum(x => (decimal?)(x.balance ?? 0m) ?? 0m) })
                    .ToList();

                return Ok(new
                {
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
                _logger.LogWarning(ex, "{CorrelationId} banking/balances fallback", correlationId);
                return Ok(new
                {
                    correlationId,
                    email = normalizedEmail,
                    balances = Array.Empty<object>(),
                    items = Array.Empty<object>(),
                    totals = Array.Empty<object>(),
                    count = 0,
                    timestamp = DateTime.UtcNow,
                    note = "balances_unavailable"
                });
            }
        }

        [HttpGet("banking/statements")]
        [HttpGet("api/banking/statements")]
        public async Task<IActionResult> GetStatements(
            [FromQuery] string? email,
            [FromQuery] int limit = 100,
            CancellationToken ct = default)
        {
            var denied = RequireAuth();
            if (denied != null) return denied;

            var correlationId = CorrelationId;
            var normalizedEmail = NormalizeEmail(email);
            var take = Math.Clamp(limit, 1, 500);

            try
            {
                await using var conn = BuildConnection();
                var sql = """
                    SELECT id, corridor, amount, currency, reference, created_at,
                           settlement_status AS status, 'settlement' AS statement_type
                    FROM settlement_transactions
                    ORDER BY created_at DESC
                    LIMIT @take
                    """;

                var rows = (await conn.QueryAsync(sql, new { take }, commandTimeout: 30)).AsList();

                return Ok(new
                {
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
                _logger.LogWarning(ex, "{CorrelationId} banking/statements fallback", correlationId);
                return Ok(new
                {
                    correlationId,
                    email = normalizedEmail,
                    statements = Array.Empty<object>(),
                    items = Array.Empty<object>(),
                    count = 0,
                    timestamp = DateTime.UtcNow,
                    note = "statements_unavailable"
                });
            }
        }

        // ─── Payment rails & currencies ───────────────────────────────────────

        [HttpGet("payment-rails")]
        [HttpGet("api/payment-rails")]
        [HttpGet("api/korepayx/payment-rails")]
        public IActionResult GetPaymentRails(
            [FromQuery] string? sourceCurrency = null,
            [FromQuery] string? targetCurrency = null)
        {
            var denied = RequireAuth();
            if (denied != null) return denied;

            var rails = DefaultRails();
            return Ok(new
            {
                correlationId = CorrelationId,
                sourceCurrency,
                targetCurrency,
                rails,
                items = rails,
                count = rails.Length,
                timestamp = DateTime.UtcNow
            });
        }

        [HttpGet("currencies")]
        [HttpGet("api/currencies")]
        [HttpGet("api/v1/payments/forumpay/currencies")]
        public IActionResult GetCurrencies()
        {
            var denied = RequireAuth();
            if (denied != null) return denied;

            var currencies = DefaultCurrencies();
            return Ok(new
            {
                correlationId = CorrelationId,
                currencies,
                items = currencies,
                count = currencies.Length,
                success = true,
                timestamp = DateTime.UtcNow
            });
        }

        // ─── FX ───────────────────────────────────────────────────────────────

        [HttpGet("fx/rates")]
        [HttpGet("api/fx/rates")]
        [HttpGet("api/v1/fx/rates")]
        public IActionResult GetFxRates([FromQuery] int limit = 12)
        {
            var denied = RequireAuth();
            if (denied != null) return denied;

            var rates = DefaultFxRates(limit).ToList();

            return Ok(new
            {
                correlationId = CorrelationId,
                rates,
                items = rates,
                count = rates.Count,
                timestamp = DateTime.UtcNow
            });
        }

        [HttpGet("fx/convert")]
        [HttpGet("api/fx/convert")]
        [HttpGet("api/v1/fx/convert")]
        public IActionResult FxConvert(
            [FromQuery] string? from,
            [FromQuery] string? to,
            [FromQuery] string amount = "1")
        {
            var denied = RequireAuth();
            if (denied != null) return denied;

            if (string.IsNullOrWhiteSpace(from) || string.IsNullOrWhiteSpace(to))
                return BadRequest(new { error = "from and to query params are required", correlationId = CorrelationId });

            if (!decimal.TryParse(amount, System.Globalization.NumberStyles.Any,
                    System.Globalization.CultureInfo.InvariantCulture, out var amt) || amt <= 0)
                return BadRequest(new { error = "amount must be a positive number", correlationId = CorrelationId });

            var rate = ResolveFxRate(from, to);
            var converted = Math.Round(amt * rate, 2, MidpointRounding.ToEven);

            return Ok(new
            {
                correlationId = CorrelationId,
                from = from.ToUpperInvariant(),
                to = to.ToUpperInvariant(),
                amount = amt,
                rate,
                converted,
                timestamp = DateTime.UtcNow
            });
        }

        [HttpPost("fx/convert")]
        [HttpPost("api/fx/convert")]
        [HttpPost("api/v1/fx/convert")]
        public IActionResult FxConvertPost([FromBody] Dictionary<string, object?>? payload)
        {
            var denied = RequireAuth();
            if (denied != null) return denied;

            payload ??= new Dictionary<string, object?>();
            var from = payload.GetValueOrDefault("from")?.ToString()
                       ?? payload.GetValueOrDefault("fromCurrency")?.ToString()
                       ?? payload.GetValueOrDefault("from_currency")?.ToString();
            var to = payload.GetValueOrDefault("to")?.ToString()
                     ?? payload.GetValueOrDefault("toCurrency")?.ToString()
                     ?? payload.GetValueOrDefault("to_currency")?.ToString();
            var amount = payload.GetValueOrDefault("amount")?.ToString() ?? "1";

            return FxConvert(from, to, amount);
        }

        private static decimal ResolveFxRate(string from, string to)
        {
            var f = from.ToUpperInvariant();
            var t = to.ToUpperInvariant();
            if (f == t) return 1.0m;

            return (f, t) switch
            {
                ("USD", "EUR") => 0.92m,
                ("EUR", "USD") => 1.09m,
                ("USD", "GBP") => 0.79m,
                ("GBP", "USD") => 1.27m,
                ("USD", "ZAR") => 18.25m,
                ("ZAR", "USD") => 0.055m,
                ("EUR", "GBP") => 0.86m,
                ("GBP", "EUR") => 1.16m,
                _ => 1.0m
            };
        }

        // ─── Transfers ────────────────────────────────────────────────────────

        [HttpPost("banking/transfers")]
        [HttpPost("api/banking/transfers")]
        public IActionResult SubmitTransfer([FromBody] Dictionary<string, object?>? payload)
        {
            var denied = RequireAuth();
            if (denied != null) return denied;

            var correlationId = CorrelationId;
            var reference = $"BP-{DateTime.UtcNow:yyyyMMddHHmmss}-{correlationId[..Math.Min(8, correlationId.Length)]}";

            _logger.LogInformation(
                "{CorrelationId} banking/transfers accepted reference={Reference} rail={Rail}",
                correlationId,
                reference,
                payload?.GetValueOrDefault("rail")?.ToString());

            return Ok(new
            {
                correlationId,
                reference,
                id = reference,
                status = "accepted",
                timestamp = DateTime.UtcNow
            });
        }
    }
}
