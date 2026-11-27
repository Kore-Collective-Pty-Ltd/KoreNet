using System;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using System.Data.Common;
using KoreNet.Common.Persistence;

namespace KoreNet.JPM.CallbackUnifier.Services
{
    /// <summary>
    /// PostgreSQL-backed durable archive. Rows carry no expiry: a counterparty bank's record of a
    /// payment or settlement is removed only by an explicit retention policy, never by the writer.
    /// </summary>
    public sealed class SqlCallbackArchive : ICallbackArchive
    {
        private const string Schema = @"
IF OBJECT_ID(N'dbo.jpm_callback_archive', 'U') IS NULL
CREATE TABLE dbo.jpm_callback_archive (
    callback_id          nvarchar(450) NOT NULL CONSTRAINT PK_jpm_callback_archive PRIMARY KEY,
    correlation_id       nvarchar(450) NOT NULL,
    payload_sha256       nvarchar(128) NOT NULL,
    source               nvarchar(100) NOT NULL,
    content_type         nvarchar(200) NOT NULL,
    signature_algorithm  nvarchar(100) NOT NULL,
    signature_hex        nvarchar(max) NOT NULL,
    raw_payload          nvarchar(max) NOT NULL,
    received_at_utc      datetime2(6) NOT NULL,
    disposition          nvarchar(50) NOT NULL,
    dead_letter_reason   nvarchar(500) NULL
);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'ix_jpm_callback_archive_correlation' AND object_id = OBJECT_ID(N'dbo.jpm_callback_archive'))
CREATE INDEX ix_jpm_callback_archive_correlation ON dbo.jpm_callback_archive (correlation_id, received_at_utc DESC);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'ux_jpm_callback_archive_dedupe' AND object_id = OBJECT_ID(N'dbo.jpm_callback_archive'))
CREATE UNIQUE INDEX ux_jpm_callback_archive_dedupe ON dbo.jpm_callback_archive (correlation_id, payload_sha256);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'ix_jpm_callback_archive_received' AND object_id = OBJECT_ID(N'dbo.jpm_callback_archive'))
CREATE INDEX ix_jpm_callback_archive_received ON dbo.jpm_callback_archive (received_at_utc);";

        private const string SelectColumns =
            "callback_id, correlation_id, payload_sha256, source, content_type, signature_algorithm, " +
            "signature_hex, raw_payload, received_at_utc, disposition, dead_letter_reason";

        private readonly ILogger<SqlCallbackArchive> _logger;
        private readonly string _connectionString;

        public SqlCallbackArchive(ILogger<SqlCallbackArchive> logger, string connectionString)
        {
            _logger = logger;
            _connectionString = connectionString;
        }

        public async Task InitializeAsync(CancellationToken ct = default)
        {
            await using var conn = KoreDb.CreateResolved(_connectionString);
            await conn.OpenAsync(ct);
            await using var cmd = conn.CreateCommand();
            cmd.CommandText = Schema;
            await cmd.ExecuteNonQueryAsync(ct);
            _logger.LogInformation("Callback archive schema ready (table jpm_callback_archive, no row expiry)");
        }

        public async Task<string> AppendAsync(ArchivedCallback record, CancellationToken ct = default)
        {
            const string sql = @"
INSERT INTO dbo.jpm_callback_archive (
    callback_id, correlation_id, payload_sha256, source, content_type,
    signature_algorithm, signature_hex, raw_payload, received_at_utc,
    disposition, dead_letter_reason)
OUTPUT INSERTED.callback_id
SELECT @id, @corr, @sha, @src, @ctype, @alg, @sig, @raw, @recv, @disp, @reason
WHERE NOT EXISTS (SELECT 1 FROM dbo.jpm_callback_archive
                  WHERE correlation_id = @corr AND payload_sha256 = @sha);";

            await using var conn = KoreDb.CreateResolved(_connectionString);
            await conn.OpenAsync(ct);
            await using var cmd = conn.Command(KoreDb.Sql(sql, null, null));
            cmd.AddParam("id", record.CallbackId);
            cmd.AddParam("corr", record.CorrelationId);
            cmd.AddParam("sha", record.PayloadSha256);
            cmd.AddParam("src", record.Source);
            cmd.AddParam("ctype", record.ContentType);
            cmd.AddParam("alg", record.SignatureAlgorithm);
            cmd.AddParam("sig", record.SignatureHex);
            cmd.AddParam("raw", record.RawPayload);
            cmd.AddParam("recv", record.ReceivedAtUtc);
            cmd.AddParam("disp", record.Disposition);
            cmd.AddParam("reason", (object?)record.DeadLetterReason ?? DBNull.Value);

            var persistedId = (string?)await cmd.ExecuteScalarAsync(ct);
            if (string.IsNullOrEmpty(persistedId))
            {
                // No committed id means no durable record; refuse to let the caller acknowledge.
                throw new InvalidOperationException(
                    $"Callback archive did not confirm a durable write for correlation id {record.CorrelationId}.");
            }

            return persistedId;
        }

        public async Task<ArchivedCallback?> GetByCorrelationIdAsync(string correlationId, CancellationToken ct = default)
        {
            var sql = $"SELECT {SelectColumns} FROM dbo.jpm_callback_archive " +
                      "WHERE correlation_id = @corr ORDER BY received_at_utc DESC LIMIT 1;";
            await using var conn = KoreDb.CreateResolved(_connectionString);
            await conn.OpenAsync(ct);
            await using var cmd = conn.Command(KoreDb.Sql(sql, null, null));
            cmd.AddParam("corr", correlationId);
            return await ReadSingleAsync(cmd, ct);
        }

        public async Task<ArchivedCallback?> GetByCallbackIdAsync(string callbackId, CancellationToken ct = default)
        {
            var sql = $"SELECT {SelectColumns} FROM dbo.jpm_callback_archive WHERE callback_id = @id;";
            await using var conn = KoreDb.CreateResolved(_connectionString);
            await conn.OpenAsync(ct);
            await using var cmd = conn.Command(KoreDb.Sql(sql, null, null));
            cmd.AddParam("id", callbackId);
            return await ReadSingleAsync(cmd, ct);
        }

        public async Task<ArchiveCounts> CountAsync(DateTime fromUtc, DateTime toUtc, CancellationToken ct = default)
        {
            const string sql = @"
SELECT
    COUNT(*)::int AS total,
    COUNT(*) FILTER (WHERE disposition = 'accepted')::int AS accepted,
    COUNT(*) FILTER (WHERE disposition = 'dead-lettered')::int AS dead_lettered
FROM dbo.jpm_callback_archive
WHERE received_at_utc >= @from AND received_at_utc < @to;";

            await using var conn = KoreDb.CreateResolved(_connectionString);
            await conn.OpenAsync(ct);
            await using var cmd = conn.Command(KoreDb.Sql(sql, null, null));
            cmd.AddParam("from", DateTime.SpecifyKind(fromUtc, DateTimeKind.Utc));
            cmd.AddParam("to", DateTime.SpecifyKind(toUtc, DateTimeKind.Utc));
            await using var reader = await cmd.ExecuteReaderAsync(ct);
            if (!await reader.ReadAsync(ct))
            {
                return new ArchiveCounts();
            }

            return new ArchiveCounts
            {
                Total = reader.GetInt32(0),
                Accepted = reader.GetInt32(1),
                DeadLettered = reader.GetInt32(2)
            };
        }

        private static async Task<ArchivedCallback?> ReadSingleAsync(DbCommand cmd, CancellationToken ct)
        {
            await using var reader = await cmd.ExecuteReaderAsync(ct);
            if (!await reader.ReadAsync(ct))
            {
                return null;
            }

            return new ArchivedCallback
            {
                CallbackId = reader.GetString(0),
                CorrelationId = reader.GetString(1),
                PayloadSha256 = reader.GetString(2),
                Source = reader.GetString(3),
                ContentType = reader.GetString(4),
                SignatureAlgorithm = reader.GetString(5),
                SignatureHex = reader.GetString(6),
                RawPayload = reader.GetString(7),
                ReceivedAtUtc = reader.GetDateTime(8),
                Disposition = reader.GetString(9),
                DeadLetterReason = reader.IsDBNull(10) ? null : reader.GetString(10)
            };
        }
    }
}
