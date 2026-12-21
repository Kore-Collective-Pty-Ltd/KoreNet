using System;
using System.Data.Common;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.Common.Persistence;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    /// <summary>
    /// SQL Server (Azure SQL / KoreNetProd) persistence for the M1 settlement
    /// finalization legs. Writes the authoritative settlement row and per-stage
    /// ledger entries; idempotent on deterministic entry_id values.
    /// </summary>
    public interface IM1SettlementStore
    {
        Task<M1SettlementLegResult> RecordSettlementLockAsync(M1SettlementLeg leg, CancellationToken ct = default);
        Task<M1SettlementLegResult> RecordClassificationAsync(M1SettlementLeg leg, CancellationToken ct = default);
        Task<M1SettlementLegResult> RecordUllBroadcastAsync(M1SettlementLeg leg, CancellationToken ct = default);
        Task<M1SettlementLegResult> RecordSystemBroadcastAsync(M1SettlementLeg leg, string system, bool success, string? error, CancellationToken ct = default);
    }

    public class M1SettlementLeg
    {
        public string? SettlementId { get; set; }
        public string? TransactionId { get; set; }
        public string? LedgerId { get; set; }
        public string? VaultId { get; set; }
        public decimal? Amount { get; set; }
        public string? Currency { get; set; }
        public string? LockId { get; set; }
        public string? ClassificationId { get; set; }
        public string? BroadcastId { get; set; }
        public string? KoreId { get; set; }
        public string? Uetr { get; set; }
        public string? TxHash { get; set; }
        public string? StageStatus { get; set; }
        public bool ApiOk { get; set; }
        public string? ApiResultJson { get; set; }
        public string? DetailJson { get; set; }
    }

    public class M1SettlementLegResult
    {
        public bool Persisted { get; set; }
        public string? SettlementId { get; set; }
        public string? Error { get; set; }
    }

    public class M1SettlementStore : IM1SettlementStore
    {
        private const string LockEntryType = "SETTLEMENT_LOCK";
        private const string ClassificationEntryType = "M1_CLASSIFICATION";
        private const string UllEntryType = "ULL_BROADCAST";
        private const string SystemBroadcastEntryType = "KORENET_BROADCAST";

        private readonly IConfiguration _config;
        private readonly ILogger<M1SettlementStore> _logger;

        public M1SettlementStore(IConfiguration config, ILogger<M1SettlementStore> logger)
        {
            _config = config;
            _logger = logger;
        }

        public Task<M1SettlementLegResult> RecordSettlementLockAsync(M1SettlementLeg leg, CancellationToken ct = default)
            => RecordAsync(leg, LockEntryType, "SETTLEMENT_LOCK",
                leg.ApiOk ? "LOCKED" : "LOCK_RECORDED_API_FAILED",
                leg.StageStatus ?? "SETTLEMENT_LOCK", ct);

        public Task<M1SettlementLegResult> RecordClassificationAsync(M1SettlementLeg leg, CancellationToken ct = default)
            => RecordAsync(leg, ClassificationEntryType, "M1_CLASSIFIED",
                leg.ApiOk ? "M1_CLASSIFIED" : "M1_CLASSIFICATION_API_FAILED",
                leg.StageStatus ?? "M1_CLASSIFICATION", ct);

        public Task<M1SettlementLegResult> RecordUllBroadcastAsync(M1SettlementLeg leg, CancellationToken ct = default)
            => RecordAsync(leg, UllEntryType, "ULL_BROADCAST",
                leg.ApiOk ? "ULL_BROADCAST" : "ULL_BROADCAST_API_FAILED",
                leg.StageStatus ?? "ULL_BROADCAST", ct);

        public async Task<M1SettlementLegResult> RecordSystemBroadcastAsync(
            M1SettlementLeg leg, string system, bool success, string? error, CancellationToken ct = default)
        {
            var entryId = $"{leg.BroadcastId ?? leg.SettlementId ?? leg.TransactionId}-{Sanitize(system)}-LEDGER";
            var metadata = JsonSerializer.Serialize(new
            {
                operation = "korenet_system_broadcast",
                system,
                success,
                error,
                settlementId = leg.SettlementId,
                transactionId = leg.TransactionId,
                vaultId = leg.VaultId,
                amount = leg.Amount,
                currency = leg.Currency,
                detail = leg.DetailJson,
            });

            var description = $"KoreNet system broadcast {system} for {leg.TransactionId}: {(success ? "SUCCESS" : "FAILED")}";
            return await InsertLedgerEntryAsync(entryId, leg, SystemBroadcastEntryType,
                description, metadata, leg.BroadcastId, ct);
        }

        private async Task<M1SettlementLegResult> RecordAsync(
            M1SettlementLeg leg, string entryType, string statusValue,
            string settlementStatus, string stage, CancellationToken ct)
        {
            var settlementId = ResolveSettlementId(leg);
            var entryId = $"{leg.LockId ?? leg.ClassificationId ?? leg.BroadcastId ?? settlementId}-LEDGER";

            var metadata = JsonSerializer.Serialize(new
            {
                operation = stage,
                settlementId,
                transactionId = leg.TransactionId,
                ledgerId = leg.LedgerId,
                vaultId = leg.VaultId,
                amount = leg.Amount,
                currency = leg.Currency,
                lockId = leg.LockId,
                classificationId = leg.ClassificationId,
                broadcastId = leg.BroadcastId,
                koreId = leg.KoreId,
                uetr = leg.Uetr,
                txHash = leg.TxHash,
                apiOk = leg.ApiOk,
                apiResult = leg.ApiResultJson,
                detail = leg.DetailJson,
            });

            var result = new M1SettlementLegResult { SettlementId = settlementId };

            try
            {
                var cs = KoreDb.ResolveConnectionString(_config, "FabricSqlDb")
                    ?? throw new InvalidOperationException(
                        "No SQL Server connection string resolvable (KORENET_SQL_CONNECTION_STRING / ConnectionStrings:FabricSqlDb).");

                await using var conn = await KoreDb.OpenAsync(cs, ct: ct);
                await using var tx = await conn.BeginTransactionAsync(ct);

                await UpsertSettlementRowAsync(conn, tx, settlementId, leg, settlementStatus, metadata, ct);
                await InsertLedgerEntryAsync(conn, tx, entryId, leg, entryType,
                    $"M1 {stage} {leg.TransactionId} ({statusValue})", metadata,
                    leg.LockId ?? leg.BroadcastId ?? settlementId, ct);

                await tx.CommitAsync(ct);
                result.Persisted = true;
                _logger.LogInformation(
                    "M1 settlement leg persisted: stage={Stage} settlementId={SettlementId} entryId={EntryId}",
                    stage, settlementId, entryId);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "M1 settlement leg persistence failed: stage={Stage} settlementId={SettlementId}",
                    stage, settlementId);
                result.Error = ex.Message;
            }

            return result;
        }

        private async Task<M1SettlementLegResult> InsertLedgerEntryAsync(
            string entryId, M1SettlementLeg leg, string entryType,
            string description, string metadata, string? referenceId, CancellationToken ct)
        {
            var settlementId = ResolveSettlementId(leg);
            var result = new M1SettlementLegResult { SettlementId = settlementId };
            try
            {
                var cs = KoreDb.ResolveConnectionString(_config, "FabricSqlDb")
                    ?? throw new InvalidOperationException("No SQL Server connection string resolvable.");
                await using var conn = await KoreDb.OpenAsync(cs, ct: ct);
                await using var tx = await conn.BeginTransactionAsync(ct);
                await InsertLedgerEntryAsync(conn, tx, entryId, leg, entryType,
                    description, metadata, referenceId ?? entryId, ct);
                await tx.CommitAsync(ct);
                result.Persisted = true;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "M1 ledger entry persistence failed: entryId={EntryId}", entryId);
                result.Error = ex.Message;
            }
            return result;
        }

        private static string ResolveSettlementId(M1SettlementLeg leg)
        {
            if (!string.IsNullOrWhiteSpace(leg.SettlementId) && Guid.TryParse(leg.SettlementId, out _))
                return leg.SettlementId!;
            if (!string.IsNullOrWhiteSpace(leg.TransactionId))
            {
                // Deterministic UUIDv5 equivalent is produced client-side; server-side
                // fallback is a stable name-based GUID via MD5 of the transaction id.
                using var md5 = System.Security.Cryptography.MD5.Create();
                var hash = md5.ComputeHash(System.Text.Encoding.UTF8.GetBytes($"korenet:{leg.LedgerId}:{leg.TransactionId}"));
                return new Guid(hash).ToString();
            }
            return Guid.NewGuid().ToString();
        }

        private static async Task UpsertSettlementRowAsync(
            DbConnection conn, DbTransaction tx, string settlementId,
            M1SettlementLeg leg, string settlementStatus, string metadata, CancellationToken ct)
        {
            var existing = await ScalarAsync(conn, tx,
                "SELECT metadata FROM fabric.settlement_transactions WHERE id = @id",
                ("@id", settlementId), ct);
            var merged = MergeMetadata(existing as string, metadata);

            await using var cmd = conn.CreateCommand();
            cmd.Transaction = tx;
            cmd.CommandText = @"
IF EXISTS (SELECT 1 FROM fabric.settlement_transactions WHERE id = @id)
    UPDATE fabric.settlement_transactions
       SET settlement_status = @settlementStatus,
           metadata = @metadata
     WHERE id = @id
ELSE
    INSERT INTO fabric.settlement_transactions
        (id, payment_id, status, gl_posted, amount, currency, vault_id,
         settlement_reference, metadata, created_at, settlement_status,
         last_error, retry_count)
    VALUES (@id, @paymentId, @status, 0, @amount, @currency, @vaultId,
            @settlementRef, @metadata, SYSUTCDATETIME(), @settlementStatus, NULL, 0)";
            AddParam(cmd, "@id", settlementId);
            AddParam(cmd, "@status", "SETTLEMENT_LOCK");
            AddParam(cmd, "@settlementStatus", settlementStatus);
            AddParam(cmd, "@metadata", merged);
            AddParam(cmd, "@paymentId", leg.TransactionId ?? settlementId);
            AddParam(cmd, "@amount", leg.Amount ?? 0m);
            AddParam(cmd, "@currency", leg.Currency ?? "USD");
            AddParam(cmd, "@vaultId", leg.VaultId ?? "UNKNOWN");
            AddParam(cmd, "@settlementRef", leg.LockId ?? leg.BroadcastId ?? settlementId);
            await cmd.ExecuteNonQueryAsync(ct);
        }

        private static async Task InsertLedgerEntryAsync(
            DbConnection conn, DbTransaction tx, string entryId, M1SettlementLeg leg,
            string entryType, string description, string metadata, string? referenceId, CancellationToken ct)
        {
            var exists = await ScalarAsync(conn, tx,
                "SELECT 1 FROM ledger.ledger_entries WHERE entry_id = @entryId",
                ("@entryId", entryId), ct);
            if (exists is not null) return; // idempotent

            var cents = leg.Amount.HasValue ? leg.Amount.Value * 100m : (decimal?)null;
            var centsFits = cents.HasValue
                && cents.Value == decimal.Truncate(cents.Value)
                && cents.Value <= 9_223_372_036_854_775_807m
                && cents.Value >= -9_223_372_036_854_775_808m;

            await using var cmd = conn.CreateCommand();
            cmd.Transaction = tx;
            cmd.CommandText = @"
INSERT INTO ledger.ledger_entries
    (id, entry_id, account_id, entry_type, amount_cents, amount_decimal,
     currency, balance_after_cents, description, reference_id, transaction_id,
     vault_id, kore_id, metadata, created_at)
VALUES (@id, @entryId, @accountId, @entryType, @amountCents, @amountDecimal,
        @currency, 0, @description, @referenceId, @transactionId, @vaultId,
        @koreId, @metadata, SYSUTCDATETIME())";
            AddParam(cmd, "@id", Guid.NewGuid().ToString());
            AddParam(cmd, "@entryId", entryId);
            AddParam(cmd, "@accountId", leg.VaultId ?? "M1-SETTLEMENT");
            AddParam(cmd, "@entryType", entryType);
            AddParam(cmd, "@amountCents", centsFits ? (object?)(long)cents!.Value : null);
            AddParam(cmd, "@amountDecimal", leg.Amount ?? 0m);
            AddParam(cmd, "@currency", leg.Currency ?? "USD");
            AddParam(cmd, "@description", description);
            AddParam(cmd, "@referenceId", referenceId ?? entryId);
            AddParam(cmd, "@transactionId", leg.TransactionId ?? entryId);
            AddParam(cmd, "@vaultId", leg.VaultId ?? "UNKNOWN");
            AddParam(cmd, "@koreId", leg.KoreId);
            AddParam(cmd, "@metadata", metadata);
            await cmd.ExecuteNonQueryAsync(ct);
        }

        private static string MergeMetadata(string? existing, string patchJson)
        {
            try
            {
                using var doc = JsonDocument.Parse(string.IsNullOrWhiteSpace(existing) ? "{}" : existing);
                using var ms = new System.IO.MemoryStream();
                using (var writer = new Utf8JsonWriter(ms))
                {
                    writer.WriteStartObject();
                    foreach (var prop in doc.RootElement.EnumerateObject())
                        prop.WriteTo(writer);
                    using var patch = JsonDocument.Parse(patchJson);
                    foreach (var prop in patch.RootElement.EnumerateObject())
                    {
                        if (doc.RootElement.TryGetProperty(prop.Name, out _)) continue;
                        prop.WriteTo(writer);
                    }
                    writer.WriteEndObject();
                }
                return System.Text.Encoding.UTF8.GetString(ms.ToArray());
            }
            catch
            {
                return patchJson;
            }
        }

        private static async Task<object?> ScalarAsync(
            DbConnection conn, DbTransaction tx, string sql,
            (string Name, object? Value) param, CancellationToken ct)
        {
            await using var cmd = conn.CreateCommand();
            cmd.Transaction = tx;
            cmd.CommandText = sql;
            AddParam(cmd, param.Name, param.Value);
            var result = await cmd.ExecuteScalarAsync(ct);
            return result == DBNull.Value ? null : result;
        }

        private static void AddParam(DbCommand cmd, string name, object? value)
        {
            var p = cmd.CreateParameter();
            p.ParameterName = name;
            p.Value = value ?? DBNull.Value;
            cmd.Parameters.Add(p);
        }

        private static string Sanitize(string system) =>
            string.Concat(system.Where(char.IsLetterOrDigit)).ToUpperInvariant();
    }
}
