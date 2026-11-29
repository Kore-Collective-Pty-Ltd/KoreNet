using System;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Data.SqlClient;
using Microsoft.Extensions.Logging;

namespace KoreNet.JPM.CallbackUnifier.Services
{
    /// <summary>
    /// Azure SQL-backed durable archive. Rows carry no expiry: a counterparty bank's record of a
    /// payment or settlement is removed only by an explicit retention policy, never by the writer.
    /// </summary>
    public sealed class SqlCallbackArchive : ICallbackArchive
    {
        private const string Schema = @"
IF OBJECT_ID('dbo.jpm_callback_archive', 'U') IS NULL
BEGIN
    CREATE TABLE dbo.jpm_callback_archive (
        callback_id          nvarchar(200)  NOT NULL PRIMARY KEY,
        correlation_id       nvarchar(200)  NOT NULL,
        payload_sha256       nvarchar(128)  NOT NULL,
        source               nvarchar(100)  NOT NULL,
        content_type         nvarchar(200)  NOT NULL,
        signature_algorithm  nvarchar(100)  NOT NULL,
        signature_hex        nvarchar(4000) NOT NULL,
        raw_payload          nvarchar(max)  NOT NULL,
        received_at_utc      datetime2      NOT NULL,
        disposition          nvarchar(50)   NOT NULL,
        dead_letter_reason   nvarchar(1000) NULL
    );
END
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'ix_jpm_callback_archive_correlation' AND object_id = OBJECT_ID('dbo.jpm_callback_archive'))
    CREATE INDEX ix_jpm_callback_archive_correlation ON dbo.jpm_callback_archive (correlation_id, received_at_utc DESC);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'ux_jpm_callback_archive_dedupe' AND object_id = OBJECT_ID('dbo.jpm_callback_archive'))
    CREATE UNIQUE INDEX ux_jpm_callback_archive_dedupe ON dbo.jpm_callback_archive (correlation_id, payload_sha256);
IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = 'ix_jpm_callback_archive_received' AND object_id = OBJECT_ID('dbo.jpm_callback_archive'))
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
            await using var conn = new SqlConnection(_connectionString);
            await conn.OpenAsync(ct);
            await using var cmd = new SqlCommand(Schema, conn);
            await cmd.ExecuteNonQueryAsync(ct);
            _logger.LogInformation("Callback archive schema ready (table dbo.jpm_callback_archive, no row expiry)");
        }

        public async Task<string> AppendAsync(ArchivedCallback record, CancellationToken ct = default)
        {
            const string sql = @"
MERGE dbo.jpm_callback_archive WITH (HOLDLOCK) AS t
USING (SELECT @corr AS correlation_id, @sha AS payload_sha256) AS s
    ON t.correlation_id = s.correlation_id AND t.payload_sha256 = s.payload_sha256
WHEN MATCHED THEN
    UPDATE SET correlation_id = t.correlation_id
WHEN NOT MATCHED THEN
    INSERT (callback_id, correlation_id, payload_sha256, source, content_type,
            signature_algorithm, signature_hex, raw_payload, received_at_utc,
            disposition, dead_letter_reason)
    VALUES (@id, @corr, @sha, @src, @ctype, @alg, @sig, @raw, @recv, @disp, @reason)
OUTPUT INSERTED.callback_id;";

            await using var conn = new SqlConnection(_connectionString);
            await conn.OpenAsync(ct);
            await using var cmd = new SqlCommand(sql, conn);
            cmd.Parameters.AddWithValue("@id", record.CallbackId);
            cmd.Parameters.AddWithValue("@corr", record.CorrelationId);
            cmd.Parameters.AddWithValue("@sha", record.PayloadSha256);
            cmd.Parameters.AddWithValue("@src", record.Source);
            cmd.Parameters.AddWithValue("@ctype", record.ContentType);
            cmd.Parameters.AddWithValue("@alg", record.SignatureAlgorithm);
            cmd.Parameters.AddWithValue("@sig", record.SignatureHex);
            cmd.Parameters.AddWithValue("@raw", record.RawPayload);
            cmd.Parameters.AddWithValue("@recv", record.ReceivedAtUtc);
            cmd.Parameters.AddWithValue("@disp", record.Disposition);
            cmd.Parameters.AddWithValue("@reason", (object?)record.DeadLetterReason ?? DBNull.Value);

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
            var sql = $"SELECT TOP 1 {SelectColumns} FROM dbo.jpm_callback_archive " +
                      "WHERE correlation_id = @corr ORDER BY received_at_utc DESC;";
            await using var conn = new SqlConnection(_connectionString);
            await conn.OpenAsync(ct);
            await using var cmd = new SqlCommand(sql, conn);
            cmd.Parameters.AddWithValue("@corr", correlationId);
            return await ReadSingleAsync(cmd, ct);
        }

        public async Task<ArchivedCallback?> GetByCallbackIdAsync(string callbackId, CancellationToken ct = default)
        {
            var sql = $"SELECT {SelectColumns} FROM dbo.jpm_callback_archive WHERE callback_id = @id;";
            await using var conn = new SqlConnection(_connectionString);
            await conn.OpenAsync(ct);
            await using var cmd = new SqlCommand(sql, conn);
            cmd.Parameters.AddWithValue("@id", callbackId);
            return await ReadSingleAsync(cmd, ct);
        }

        public async Task<ArchiveCounts> CountAsync(DateTime fromUtc, DateTime toUtc, CancellationToken ct = default)
        {
            const string sql = @"
SELECT
    COUNT(*) AS total,
    SUM(CASE WHEN disposition = 'accepted' THEN 1 ELSE 0 END) AS accepted,
    SUM(CASE WHEN disposition = 'dead-lettered' THEN 1 ELSE 0 END) AS dead_lettered
FROM dbo.jpm_callback_archive
WHERE received_at_utc >= @from AND received_at_utc < @to;";

            await using var conn = new SqlConnection(_connectionString);
            await conn.OpenAsync(ct);
            await using var cmd = new SqlCommand(sql, conn);
            cmd.Parameters.AddWithValue("@from", DateTime.SpecifyKind(fromUtc, DateTimeKind.Utc));
            cmd.Parameters.AddWithValue("@to", DateTime.SpecifyKind(toUtc, DateTimeKind.Utc));
            await using var reader = await cmd.ExecuteReaderAsync(ct);
            if (!await reader.ReadAsync(ct))
            {
                return new ArchiveCounts();
            }

            return new ArchiveCounts
            {
                Total = reader.GetInt32(0),
                Accepted = reader.IsDBNull(1) ? 0 : reader.GetInt32(1),
                DeadLettered = reader.IsDBNull(2) ? 0 : reader.GetInt32(2)
            };
        }

        private static async Task<ArchivedCallback?> ReadSingleAsync(SqlCommand cmd, CancellationToken ct)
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
