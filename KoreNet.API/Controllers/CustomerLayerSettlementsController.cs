using System;
using System.Collections.Generic;
using System.IO;
using System.Linq;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Dapper;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Npgsql;
using System.Data.Common;
using KoreNet.Common.Persistence;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Customer-account visible layer settlements feed for portal.korenet.cloud.
    /// Serves SPENDABLE / FULLY_VISIBLE rows promoted via omega777 eternal visibility lift.
    ///
    /// Source of truth is the live settlement ledger (PostgreSQL settlement_transactions).
    /// The on-disk visibility registry is only used as a resilience fallback when the
    /// database is unreachable, and the response always reports which source was used so
    /// downstream consumers never mistake cached/registry data for live treasury truth.
    /// </summary>
    [ApiController]
    [Authorize]
    public class CustomerLayerSettlementsController : ControllerBase
    {
        private const string ApoPipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE";
        private const string SovereignProfile = "OMEGA_ULTRA omega777 godmode eternal";

        private readonly ILogger<CustomerLayerSettlementsController> _logger;
        private readonly IConfiguration _config;

        public CustomerLayerSettlementsController(
            ILogger<CustomerLayerSettlementsController> logger,
            IConfiguration config)
        {
            _logger = logger;
            _config = config;
        }

        [HttpGet("/api/v1/settlements")]
        [HttpGet("/settlements")]
        public async Task<IActionResult> GetCustomerLayerSettlements(CancellationToken ct = default)
        {
            // 1. Live ledger first — this is the authoritative source.
            var (liveOk, liveSettlements, liveError) = await TryLoadFromLedgerAsync(ct);
            if (liveOk)
            {
                return Ok(new
                {
                    success = true,
                    source = "postgres-live",
                    live = true,
                    count = liveSettlements!.Count,
                    settlements = liveSettlements,
                    apoPipeline = ApoPipeline,
                    sovereignProfile = SovereignProfile,
                    customerLayer = "VISIBLE",
                    timestamp = DateTime.UtcNow,
                });
            }

            // 2. Fallback to on-disk visibility registry (cache only). Clearly flagged.
            _logger.LogWarning(
                "Live settlement ledger unavailable ({Error}); falling back to visibility registry (non-authoritative).",
                liveError);

            var path = ResolveRegistryPath();
            if (string.IsNullOrEmpty(path) || !System.IO.File.Exists(path))
            {
                _logger.LogWarning("Customer layer settlements registry not found");
                return Ok(new
                {
                    success = true,
                    source = "empty",
                    live = false,
                    count = 0,
                    settlements = Array.Empty<object>(),
                    ledgerError = liveError,
                    apoPipeline = ApoPipeline,
                    sovereignProfile = SovereignProfile,
                    timestamp = DateTime.UtcNow,
                });
            }

            try
            {
                var json = await System.IO.File.ReadAllTextAsync(path, ct);
                using var docJson = JsonDocument.Parse(json);
                var root = docJson.RootElement;
                var settlements = root.TryGetProperty("settlements", out var arr)
                    ? JsonSerializer.Deserialize<List<Dictionary<string, object>>>(arr.GetRawText())
                    : new List<Dictionary<string, object>>();

                return Ok(new
                {
                    success = true,
                    source = root.TryGetProperty("source", out var src) ? src.GetString() : "visibility-registry",
                    live = false,
                    generatedAt = root.TryGetProperty("generatedAt", out var gen) ? gen.GetString() : null,
                    count = settlements?.Count ?? 0,
                    settlements,
                    ledgerError = liveError,
                    apoPipeline = ApoPipeline,
                    sovereignProfile = SovereignProfile,
                    customerLayer = "VISIBLE",
                    timestamp = DateTime.UtcNow,
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to read customer layer settlements registry from {Path}", path);
                return StatusCode(500, new { success = false, error = "registry_read_failed" });
            }
        }

        /// <summary>
        /// Reads the customer-visible settlement rows from the live PostgreSQL ledger.
        /// Returns (false, null, reason) when the database is not configured or unreachable
        /// so the caller can fall back to the registry without surfacing a 500.
        /// </summary>
        private async Task<(bool ok, List<Dictionary<string, object>>? settlements, string? error)> TryLoadFromLedgerAsync(CancellationToken ct)
        {
            var cs = _config.GetConnectionString("Default")
                ?? _config["ConnectionStrings:Default"]
                ?? Environment.GetEnvironmentVariable("KORENET_PG_CONNECTION_STRING")
                ?? Environment.GetEnvironmentVariable("DATABASE_URL");

            if (string.IsNullOrWhiteSpace(cs))
                return (false, null, "ledger_connection_not_configured");

            try
            {
                await using var conn = KoreDb.CreateResolved(cs);
                await conn.OpenAsync(ct);

                // Customer-visible layer = settlements promoted to a spendable/visible state.
                // Columns mirror the proven KoreNetToolsController query against the same table.
                const string sql = """
                    SELECT id,
                           corridor,
                           amount,
                           currency,
                           reference,
                           settlement_status AS status,
                           recon_status,
                           created_at,
                           completed_at
                    FROM settlement_transactions
                    WHERE settlement_status IN ('completed','posted','POSTED','SPENDABLE','FULLY_VISIBLE','VISIBLE')
                    ORDER BY COALESCE(completed_at, created_at) DESC
                    LIMIT 1000
                    """;

                var rows = await conn.QueryAsync(new CommandDefinition(sql, cancellationToken: ct, commandTimeout: 30));
                var settlements = rows
                    .Select(r => (Dictionary<string, object>)((IDictionary<string, object>)r)
                        .ToDictionary(kv => kv.Key, kv => kv.Value))
                    .ToList();

                return (true, settlements, null);
            }
            catch (Exception ex)
            {
                // Fail soft to the registry; never fabricate live data.
                return (false, null, $"ledger_unavailable: {ex.GetType().Name}");
            }
        }

        private static string ResolveRegistryPath()
        {
            var candidates = new[]
            {
                Environment.GetEnvironmentVariable("VISIBILITY_SETTLEMENTS_PATH"),
                "/config/portal/visibility_settlements.json",
                Path.Combine(AppContext.BaseDirectory, "config", "portal", "visibility_settlements.json"),
                Path.Combine(Directory.GetCurrentDirectory(), "config", "portal", "visibility_settlements.json"),
            };

            foreach (var candidate in candidates)
            {
                if (!string.IsNullOrWhiteSpace(candidate) && System.IO.File.Exists(candidate))
                    return candidate;
            }

            return string.Empty;
        }
    }
}
