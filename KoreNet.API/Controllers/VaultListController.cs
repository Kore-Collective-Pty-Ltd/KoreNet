using Fabric.Data.Data;
using KoreNet.API.Handlers;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/vaults")]
    public class VaultListController : ControllerBase
    {
        private readonly FabricDbContext _db;
        private readonly ILogger<VaultListController> _logger;
        private readonly IConfiguration _configuration;

        public VaultListController(FabricDbContext db, ILogger<VaultListController> logger, IConfiguration configuration)
        {
            _db = db;
            _logger = logger;
            _configuration = configuration;
        }
        [HttpGet]
        [AllowAnonymous]
        [ProducesResponseType(typeof(VaultListResponse), 200)]
        public async Task<IActionResult> ListVaults(
            [FromQuery] string? currency = null,
            [FromQuery] string? owner = null,
            [FromQuery] string? type = null,
            [FromQuery] int page = 1,
            [FromQuery] int pageSize = 100)
        {
            try
            {
                if (page < 1) page = 1;
                if (pageSize < 1) pageSize = 1;
                if (pageSize > 1000) pageSize = 1000;

                var query = _db.Vaults.AsNoTracking().AsQueryable();

                if (!string.IsNullOrWhiteSpace(currency))
                    query = query.Where(v => v.Currency.ToLower() == currency.ToLower());

                if (!string.IsNullOrWhiteSpace(owner))
                    query = query.Where(v => v.OwnerId.ToLower().Contains(owner.ToLower()));

                if (!string.IsNullOrWhiteSpace(type))
                    query = query.Where(v => v.VaultName.ToLower().Contains(type.ToLower()));

                var totalCount = await query.CountAsync();

                // NULL array columns (IssuedCards/PairedWallets) must be read into
                // nullable buffers — materialising NULL into string[] throws and
                // takes the whole page down. Coalesce client-side.
                var rows = await query
                    .OrderBy(v => v.Id)
                    .Skip((page - 1) * pageSize)
                    .Take(pageSize)
                    .Select(v => new
                    {
                        v.Id,
                        v.VaultName,
                        v.Balance,
                        v.Currency,
                        v.OwnerId,
                        IssuedCards = (string[]?)v.IssuedCards,
                        PairedWallets = (string[]?)v.PairedWallets,
                        v.CreatedAt
                    })
                    .ToListAsync();

                var noneIssued = Array.Empty<string>();
                var vaults = rows.Select(r => new VaultSummary
                {
                    VaultId = r.Id,
                    VaultName = r.VaultName,
                    Balance = r.Balance,
                    Currency = r.Currency,
                    Owner = r.OwnerId,
                    IssuedCards = r.IssuedCards ?? noneIssued,
                    PairedWallets = r.PairedWallets ?? noneIssued,
                    CreatedAt = r.CreatedAt
                }).ToList();

                var shadow = await ShadowOmegaFinalAsync(vaults, currency, owner, type, totalCount);
                return Ok(new VaultListResponse
                {
                    TotalCount = totalCount,
                    Page = page,
                    PageSize = pageSize,
                    Vaults = vaults,
                    OmegaFinalShadow = shadow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to list vaults");
                return StatusCode(500, new { error = "Failed to retrieve vault list", detail = ex.Message });
            }
        }

        /// <summary>
        /// Stage-5 shadow read: compares the Postgres-served page against the
        /// migrated omegafinal.vault_pair rows sourced from public."Vaults".
        /// Postgres remains authoritative — this only observes drift. Balance
        /// differences are expected (source is live) and reported separately
        /// from structural drift (missing rows / currency mismatch).
        /// </summary>
        private async Task<object?> ShadowOmegaFinalAsync(
            List<VaultSummary> vaults, string? currency, string? owner, string? type, int pgFilteredTotal)
        {
            var cs = _configuration.GetConnectionString("OmegaFinalSql");
            var dualServe = _configuration.GetValue<bool>("OmegaFinal:DualServe");
            if (string.IsNullOrWhiteSpace(cs))
                return new { enabled = false, dualServe = false, reason = "not_configured" };
            try
            {
                await using var conn = new Microsoft.Data.SqlClient.SqlConnection(cs);
                await conn.OpenAsync();
                var migrated = new Dictionary<string, (string? Ccy, decimal? Bal, string? Status)>(StringComparer.OrdinalIgnoreCase);
                await using (var cmd = conn.CreateCommand())
                {
                    cmd.CommandText = "SELECT vaultPairId, currency, openingBalance, status FROM omegafinal.vault_pair WHERE korenetVaultRef=@ref";
                    cmd.Parameters.AddWithValue("@ref", "\"public\".\"Vaults\"");
                    cmd.CommandTimeout = 30;
                    await using var rdr = await cmd.ExecuteReaderAsync();
                    while (await rdr.ReadAsync())
                    {
                        var id = rdr.IsDBNull(0) ? null : rdr.GetString(0);
                        if (id is null) continue;
                        migrated[id] = (
                            rdr.IsDBNull(1) ? null : rdr.GetString(1),
                            rdr.IsDBNull(2) ? null : Convert.ToDecimal(rdr.GetValue(2)),
                            rdr.IsDBNull(3) ? null : rdr.GetString(3));
                    }
                }

                var missing = new List<string>();
                var currencyDrift = new List<object>();
                var balanceDrift = new List<object>();
                foreach (var v in vaults)
                {
                    if (!migrated.TryGetValue(v.VaultId, out var m))
                    {
                        missing.Add(v.VaultId);
                        continue;
                    }
                    if (!string.Equals(m.Ccy, v.Currency, StringComparison.OrdinalIgnoreCase))
                        currencyDrift.Add(new { vaultId = v.VaultId, migrated = m.Ccy, sourceNow = v.Currency });
                    if (m.Bal is not null && m.Bal.Value != (decimal)v.Balance)
                        balanceDrift.Add(new { vaultId = v.VaultId, migrated = m.Bal, sourceNow = v.Balance });
                }

                // owner/type filters cannot map to vault_pair columns — scope is page rows
                var unmappableFilters = !string.IsNullOrWhiteSpace(owner) || !string.IsNullOrWhiteSpace(type);
                var verdict = missing.Count == 0 && currencyDrift.Count == 0 ? "MATCH" : "STRUCTURAL_DRIFT";
                // Stage B dual-serve (off unless OmegaFinal:DualServe=true): on a clean
                // MATCH with mappable filters, omegafinal-owned columns are served
                // from vault_pair. vault_pair has no vaultName/owner arrays — those
                // fields stay Postgres-sourced until the target schema covers them.
                // Stage D demote (OmegaFinal:VaultAuthoritative=true, set only by the
                // gated demote runbook): omegafinal owns the read path outright —
                // no MATCH precondition, currency AND balance served from vault_pair.
                var vaultAuthoritative = _configuration.GetValue<bool>("OmegaFinal:VaultAuthoritative");
                var servedFromOmega = (dualServe || vaultAuthoritative)
                    && (vaultAuthoritative || verdict == "MATCH")
                    && !unmappableFilters
                    && vaults.Count > 0;
                if (servedFromOmega)
                {
                    foreach (var v in vaults)
                    {
                        if (!migrated.TryGetValue(v.VaultId, out var m)) continue;
                        if (m.Ccy is not null) v.Currency = m.Ccy;
                        // balance stays PG-sourced in dual-serve (snapshot column);
                        // only authoritative mode serves the omegafinal balance.
                        if (vaultAuthoritative && m.Bal is not null) v.Balance = (double)m.Bal.Value;
                    }
                }
                Response.Headers["X-Data-Source"] = servedFromOmega
                    ? (vaultAuthoritative ? "omegafinal-authoritative" : "omegafinal")
                    : "postgres";

                _logger.LogInformation(
                    "[VaultList] omegafinal shadow: page={Count} missing={Missing} ccyDrift={CcyDrift} balDrift={BalDrift} verdict={Verdict} dualServe={DualServe} authoritative={Auth} servedFrom={ServedFrom}",
                    vaults.Count, missing.Count, currencyDrift.Count, balanceDrift.Count, verdict, dualServe, vaultAuthoritative, servedFromOmega ? "omegafinal" : "postgres");
                return new
                {
                    enabled = true,
                    dualServe,
                    vaultAuthoritative,
                    servedFrom = servedFromOmega ? (vaultAuthoritative ? "omegafinal-authoritative" : "omegafinal") : "postgres",
                    servedFields = servedFromOmega ? (vaultAuthoritative ? new[] { "currency", "balance" } : new[] { "currency" }) : Array.Empty<string>(),
                    scope = unmappableFilters ? "page_rows_unmappable_filters" : "page_rows",
                    migratedVaultsSourceRows = migrated.Count,
                    pgFilteredTotal,
                    pageRows = vaults.Count,
                    missingInOmegaFinal = missing.Take(25).ToList(),
                    missingCount = missing.Count,
                    currencyDrift = currencyDrift.Take(25).ToList(),
                    balanceDriftExpected = balanceDrift.Take(25).ToList(),
                    verdict
                };
            }
            catch (Exception ex)
            {
                Response.Headers["X-Data-Source"] = "postgres";
                _logger.LogWarning(ex, "[VaultList] omegafinal shadow read failed (non-fatal)");
                return new { enabled = false, dualServe = false, reason = "shadow_error", detail = ex.Message };
            }
        }
    }

    public class VaultListResponse
    {
        public int TotalCount { get; set; }
        public int Page { get; set; }
        public int PageSize { get; set; }
        public List<VaultSummary> Vaults { get; set; } = new();
        /// <summary>Stage-5 OmegaFinal shadow-read metadata; null when not evaluated.</summary>
        public object? OmegaFinalShadow { get; set; }
    }
}
