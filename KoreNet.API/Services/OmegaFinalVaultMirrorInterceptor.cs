using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Linq;
using System.Runtime.CompilerServices;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using Fabric.Data.Data.Models;
using Microsoft.Data.SqlClient;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Diagnostics;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    /// <summary>
    /// Stage C dual-write: mirrors VaultRecord changes committed through
    /// FabricDbContext into omegafinal.vault_pair (Azure SQL) so the OmegaFinal
    /// ledger converges on live state instead of stale migration snapshots.
    ///
    /// Azure SQL remains authoritative. A mirror failure is logged loud and
    /// swallowed — the Stage A shadow comparator (GET /api/v1/vaults) surfaces
    /// the divergence rather than breaking vault writes when Azure SQL is down.
    ///
    /// Idempotent: upsert is a MERGE keyed on (vaultPairId, korenetVaultRef);
    /// deletes remove the mirrored row. Deterministic sourceRowSha256 lets
    /// auditors distinguish mirror writes from migration-pack writes.
    /// Gated by OmegaFinal:DualWrite (default off).
    /// </summary>
    public sealed class OmegaFinalVaultMirrorInterceptor : SaveChangesInterceptor
    {
        private const string SourceRef = "\"public\".\"Vaults\"";

        private static readonly ConditionalWeakTable<DbContext, List<(VaultRecord Entity, EntityState State, string? BankLeg)>> Pending =
            new();

        private readonly IConfiguration _configuration;
        private readonly ILogger<OmegaFinalVaultMirrorInterceptor> _logger;

        public OmegaFinalVaultMirrorInterceptor(IConfiguration configuration, ILogger<OmegaFinalVaultMirrorInterceptor> logger)
        {
            _configuration = configuration;
            _logger = logger;
        }

        private bool Enabled =>
            _configuration.GetValue<bool>("OmegaFinal:DualWrite")
            && !string.IsNullOrWhiteSpace(_configuration.GetConnectionString("OmegaFinalSql"));

        public override ValueTask<InterceptionResult<int>> SavingChangesAsync(
            DbContextEventData eventData, InterceptionResult<int> result, CancellationToken cancellationToken = default)
        {
            if (Enabled && eventData.Context is not null)
            {
                var touched = new List<(VaultRecord, EntityState, string?)>();
                foreach (var e in eventData.Context.ChangeTracker.Entries<VaultRecord>())
                {
                    if (e.State is EntityState.Added or EntityState.Modified or EntityState.Deleted)
                        touched.Add((e.Entity, e.State, null));
                }
                if (touched.Count > 0)
                    Pending.AddOrUpdate(eventData.Context, touched);
            }
            return base.SavingChangesAsync(eventData, result, cancellationToken);
        }

        public override async ValueTask<int> SavedChangesAsync(
            SaveChangesCompletedEventData eventData, int result, CancellationToken cancellationToken = default)
        {
            var saved = await base.SavedChangesAsync(eventData, result, cancellationToken);
            if (!Enabled || eventData.Context is null)
                return saved;

            if (!Pending.TryGetValue(eventData.Context, out var touched) || touched.Count == 0)
                return saved;
            Pending.Remove(eventData.Context);

            // Resolve each vault's bank leg from its active account pairing so
            // the mirror row carries bankLegRef/status consistent with the
            // migration semantics (ACTIVE when a bank leg exists, else ORPHAN).
            for (var i = 0; i < touched.Count; i++)
            {
                if (touched[i].State == EntityState.Deleted)
                    continue;
                touched[i] = (touched[i].Entity, touched[i].State,
                    await ResolveBankLegAsync(eventData.Context, touched[i].Entity.Id, cancellationToken));
            }

            try
            {
                await MirrorAsync(touched, cancellationToken);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex,
                    "[OmegaFinal] vault mirror failed (non-fatal; shadow compare will surface drift) trace={TraceId} rows={Rows}",
                    Activity.Current?.Id, touched.Count);
            }
            return saved;
        }

        // A failed save leaves pending entries behind; drop them so a later
        // successful save on the same context does not mirror phantom changes.
        public override void SaveChangesFailed(DbContextErrorEventData eventData)
        {
            if (eventData.Context is not null)
                Pending.Remove(eventData.Context);
            base.SaveChangesFailed(eventData);
        }

        public override Task SaveChangesFailedAsync(
            DbContextErrorEventData eventData, CancellationToken cancellationToken = default)
        {
            if (eventData.Context is not null)
                Pending.Remove(eventData.Context);
            return base.SaveChangesFailedAsync(eventData, cancellationToken);
        }

        private static async Task<string?> ResolveBankLegAsync(DbContext context, string vaultId, CancellationToken ct)
        {
            var pairing = await context.Set<BankAccountPairing>()
                .AsNoTracking()
                .Where(p => p.VaultId == vaultId && p.IsActive)
                .OrderByDescending(p => p.IsNostroAccount)
                .ThenByDescending(p => p.LastModified)
                .Select(p => new { p.NostroAccountReference, p.AccountNumber, p.Id })
                .FirstOrDefaultAsync(ct);
            if (pairing is null)
                return null;
            return !string.IsNullOrWhiteSpace(pairing.NostroAccountReference) ? pairing.NostroAccountReference
                : !string.IsNullOrWhiteSpace(pairing.AccountNumber) ? pairing.AccountNumber
                : pairing.Id;
        }

        private async Task MirrorAsync(List<(VaultRecord Entity, EntityState State, string? BankLeg)> touched, CancellationToken ct)
        {
            var cs = _configuration.GetConnectionString("OmegaFinalSql")!;
            await using var conn = new SqlConnection(cs);
            await conn.OpenAsync(ct);

            foreach (var (entity, state, bankLeg) in touched)
            {
                await using var cmd = conn.CreateCommand();
                cmd.CommandTimeout = 15;

                if (state == EntityState.Deleted)
                {
                    cmd.CommandText =
                        "DELETE FROM omegafinal.vault_pair WHERE vaultPairId=@id AND korenetVaultRef=@ref";
                    cmd.Parameters.AddWithValue("@id", entity.Id);
                    cmd.Parameters.AddWithValue("@ref", SourceRef);
                }
                else
                {
                    // A resolved bank leg stamps bankLegRef and lifts the row
                    // to ACTIVE (same semantics the migration pack applied:
                    // ORPHAN = no bank leg). An unresolved leg leaves any
                    // existing bankLegRef/status untouched — the mirror never
                    // demotes a leg it cannot see.
                    // sourceRowSha256 uses the dualwrite| canonical form, which
                    // the Stage D reconciliation gate recomputes to prove a row
                    // flowed through this mirror (pack rows carry pack hashes).
                    // packSha is NOT NULL (loader stamps pack provenance); a
                    // live mirror row carries its own sourceRowSha256 as the
                    // pack identity — it was not produced by any pack load.
                    cmd.CommandText = @"
MERGE omegafinal.vault_pair AS t
USING (SELECT @id AS vaultPairId) AS s
  ON t.vaultPairId = s.vaultPairId AND t.korenetVaultRef = @ref
WHEN MATCHED THEN UPDATE SET
    currency = @ccy, openingBalance = @bal, sourceRowSha256 = @hash,
    bankLegRef = COALESCE(@leg, t.bankLegRef),
    status = CASE WHEN @leg IS NOT NULL AND t.status = 'ORPHAN' THEN 'ACTIVE' ELSE t.status END
WHEN NOT MATCHED THEN INSERT
    (vaultPairId, bankLegRef, korenetVaultRef, currency, openingBalance, status, sourceRowSha256, packSha)
    VALUES (@id, @leg, @ref, @ccy, @bal, CASE WHEN @leg IS NULL THEN 'ORPHAN' ELSE 'ACTIVE' END, @hash, @hash);";
                    cmd.Parameters.AddWithValue("@id", entity.Id);
                    cmd.Parameters.AddWithValue("@ref", SourceRef);
                    cmd.Parameters.AddWithValue("@ccy", (object?)entity.Currency ?? DBNull.Value);
                    cmd.Parameters.AddWithValue("@bal", (decimal)entity.Balance);
                    cmd.Parameters.AddWithValue("@hash", RowHash(entity));
                    cmd.Parameters.AddWithValue("@leg", (object?)bankLeg ?? DBNull.Value);
                }

                var n = await cmd.ExecuteNonQueryAsync(ct);
                _logger.LogInformation(
                    "[OmegaFinal] vault mirror {Action} vault={VaultId} rows={Rows} trace={TraceId}",
                    state == EntityState.Deleted ? "delete" : "upsert", entity.Id, n, Activity.Current?.Id);
            }
        }

        private static string RowHash(VaultRecord v)
        {
            var canonical = $"dualwrite|public.Vaults|{v.Id}|{v.Currency}|{v.Balance:0.########}";
            return Convert.ToHexString(SHA256.HashData(Encoding.UTF8.GetBytes(canonical))).ToLowerInvariant();
        }
    }
}
