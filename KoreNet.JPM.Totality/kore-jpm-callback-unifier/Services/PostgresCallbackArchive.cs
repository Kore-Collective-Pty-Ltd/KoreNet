using System;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Npgsql;

namespace KoreNet.JPM.CallbackUnifier.Services
{
    /// <summary>
    /// PostgreSQL-backed durable archive. Rows carry no expiry: a counterparty bank's record of a
    /// payment or settlement is removed only by an explicit retention policy, never by the writer.
    /// </summary>
    public sealed class PostgresCallbackArchive : ICallbackArchive
    {
        private const string Schema = @"
CREATE TABLE IF NOT EXISTS jpm_callback_archive (
    callback_id          text PRIMARY KEY,
    correlation_id       text NOT NULL,
    payload_sha256       text NOT NULL,
    source               text NOT NULL,
    content_type         text NOT NULL,
    signature_algorithm  text NOT NULL,
    signature_hex        text NOT NULL,
    raw_payload          text NOT NULL,
    received_at_utc      timestamptz NOT NULL,
    disposition          text NOT NULL,
    dead_letter_reason   text NULL
);
CREATE INDEX IF NOT EXISTS ix_jpm_callback_archive_correlation
    ON jpm_callback_archive (correlation_id, received_at_utc DESC);
CREATE UNIQUE INDEX IF NOT EXISTS ux_jpm_callback_archive_dedupe
    ON jpm_callback_archive (correlation_id, payload_sha256);
CREATE INDEX IF NOT EXISTS ix_jpm_callback_archive_received
    ON jpm_callback_archive (received_at_utc);";

        private const string SelectColumns =
            "callback_id, correlation_id, payload_sha256, source, content_type, signature_algorithm, " +
            "signature_hex, raw_payload, received_at_utc, disposition, dead_letter_reason";

        private readonly ILogger<PostgresCallbackArchive> _logger;
        private readonly string _connectionString;

        public PostgresCallbackArchive(ILogger<PostgresCallbackArchive> logger, string connectionString)
        {
            _logger = logger;
            _connectionString = connectionString;
        }

        public async Task InitializeAsync(CancellationToken ct = default)
        {
            await using var conn = new NpgsqlConnection(_connectionString);
            await conn.OpenAsync(ct);
            await using var cmd = new NpgsqlCommand(Schema, conn);
            await cmd.ExecuteNonQueryAsync(ct);
            _logger.LogInformation("Callback archive schema ready (table jpm_callback_archive, no row expiry)");
        }

        public async Task<string> AppendAsync(ArchivedCallback record, CancellationToken ct = default)
        {
            const string sql = @"
INSERT INTO jpm_callback_archive (
    callback_id, correlation_id, payload_sha256, source, content_type,
    signature_algorithm, signature_hex, raw_payload, received_at_utc,
    disposition, dead_letter_reason)
VALUES (@id, @corr, @sha, @src, @ctype, @alg, @sig, @raw, @recv, @disp, @reason)
ON CONFLICT (correlation_id, payload_sha256)
DO UPDATE SET correlation_id = EXCLUDED.correlation_id
RETURNING callback_id;";

            await using var conn = new NpgsqlConnection(_connectionString);
            await conn.OpenAsync(ct);
            await using var cmd = new NpgsqlCommand(sql, conn);
            cmd.Parameters.AddWithValue("id", record.CallbackId);
            cmd.Parameters.AddWithValue("corr", record.CorrelationId);
            cmd.Parameters.AddWithValue("sha", record.PayloadSha256);
            cmd.Parameters.AddWithValue("src", record.Source);
            cmd.Parameters.AddWithValue("ctype", record.ContentType);
            cmd.Parameters.AddWithValue("alg", record.SignatureAlgorithm);
            cmd.Parameters.AddWithValue("sig", record.SignatureHex);
            cmd.Parameters.AddWithValue("raw", record.RawPayload);
            cmd.Parameters.AddWithValue("recv", record.ReceivedAtUtc);
            cmd.Parameters.AddWithValue("disp", record.Disposition);
            cmd.Parameters.AddWithValue("reason", (object?)record.DeadLetterReason ?? DBNull.Value);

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
            var sql = $"SELECT {SelectColumns} FROM jpm_callback_archive " +
                      "WHERE correlation_id = @corr ORDER BY received_at_utc DESC LIMIT 1;";
            await using var conn = new NpgsqlConnection(_connectionString);
            await conn.OpenAsync(ct);
            await using var cmd = new NpgsqlCommand(sql, conn);
            cmd.Parameters.AddWithValue("corr", correlationId);
            return await ReadSingleAsync(cmd, ct);
        }

        public async Task<ArchivedCallback?> GetByCallbackIdAsync(string callbackId, CancellationToken ct = default)
        {
            var sql = $"SELECT {SelectColumns} FROM jpm_callback_archive WHERE callback_id = @id;";
            await using var conn = new NpgsqlConnection(_connectionString);
            await conn.OpenAsync(ct);
            await using var cmd = new NpgsqlCommand(sql, conn);
            cmd.Parameters.AddWithValue("id", callbackId);
            return await ReadSingleAsync(cmd, ct);
        }

        public async Task<ArchiveCounts> CountAsync(DateTime fromUtc, DateTime toUtc, CancellationToken ct = default)
        {
            const string sql = @"
SELECT
    COUNT(*)::int AS total,
    COUNT(*) FILTER (WHERE disposition = 'accepted')::int AS accepted,
    COUNT(*) FILTER (WHERE disposition = 'dead-lettered')::int AS dead_lettered
FROM jpm_callback_archive
WHERE received_at_utc >= @from AND received_at_utc < @to;";

            await using var conn = new NpgsqlConnection(_connectionString);
            await conn.OpenAsync(ct);
            await using var cmd = new NpgsqlCommand(sql, conn);
            cmd.Parameters.AddWithValue("from", DateTime.SpecifyKind(fromUtc, DateTimeKind.Utc));
            cmd.Parameters.AddWithValue("to", DateTime.SpecifyKind(toUtc, DateTimeKind.Utc));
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

        private static async Task<ArchivedCallback?> ReadSingleAsync(NpgsqlCommand cmd, CancellationToken ct)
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
