using System.Data.Common;
using System.Text.Json;
using KoreAudit.Core.Interfaces;
using KoreAudit.Core.Models;
using KoreAudit.Core.Services;
using Microsoft.Extensions.Logging;

namespace KoreAudit.Infrastructure;

/// <summary>
/// PRODUCTION: database-backed audit store (SqlServer default; PostgreSQL arm
/// retained until WO-2026-1005 WS-07).
/// Append-only hash-chained log stored in the korenet_fabric database.
/// No in-memory fallback. Fails fast if the database is unreachable.
/// </summary>
public sealed class PostgresAuditStore : IAuditStore
{
    private readonly string _connectionString;
    private readonly HashChainService _hashChain;
    private readonly ILogger<PostgresAuditStore> _logger;
    private readonly bool _isSql = EcoDb.IsSqlServer;

    private const string CreateTableSqlPg = @"
        CREATE TABLE IF NOT EXISTS audit_entries (
            event_id        TEXT        PRIMARY KEY,
            stream_id       TEXT        NOT NULL,
            event_type      TEXT        NOT NULL,
            payload         TEXT        NOT NULL,
            payload_hash    TEXT        NOT NULL,
            lick_signature  TEXT        NOT NULL,
            lick_key_id     TEXT        NOT NULL,
            sequence_number BIGINT      NOT NULL,
            previous_hash   TEXT        NOT NULL,
            entry_hash      TEXT        NOT NULL,
            timestamp       TIMESTAMPTZ NOT NULL DEFAULT NOW(),
            correlation_id  TEXT
        );
        CREATE INDEX IF NOT EXISTS idx_audit_entries_stream ON audit_entries (stream_id, sequence_number);
    ";

    private const string CreateTableSqlServer = @"
        IF OBJECT_ID(N'dbo.audit_entries', N'U') IS NULL
        CREATE TABLE dbo.audit_entries (
            event_id        NVARCHAR(64)    NOT NULL,
            stream_id       NVARCHAR(256)   NOT NULL,
            event_type      NVARCHAR(128)   NOT NULL,
            payload         NVARCHAR(MAX)   NOT NULL,
            payload_hash    NVARCHAR(128)   NOT NULL,
            lick_signature  NVARCHAR(MAX)   NOT NULL,
            lick_key_id     NVARCHAR(256)   NOT NULL,
            sequence_number BIGINT          NOT NULL,
            previous_hash   NVARCHAR(128)   NOT NULL,
            entry_hash      NVARCHAR(128)   NOT NULL,
            [timestamp]     DATETIMEOFFSET  NOT NULL DEFAULT SYSUTCDATETIME(),
            correlation_id  NVARCHAR(256)   NULL,
            CONSTRAINT PK_audit_entries PRIMARY KEY (event_id)
        );
        IF NOT EXISTS (SELECT 1 FROM sys.indexes WHERE name = N'idx_audit_entries_stream' AND object_id = OBJECT_ID(N'dbo.audit_entries'))
        CREATE INDEX idx_audit_entries_stream ON dbo.audit_entries (stream_id, sequence_number);
    ";

    public PostgresAuditStore(string connectionString, HashChainService hashChain, ILogger<PostgresAuditStore> logger)
    {
        _connectionString = connectionString ?? throw new ArgumentNullException(nameof(connectionString));
        _hashChain = hashChain;
        _logger = logger;
        EnsureSchemaAsync().GetAwaiter().GetResult();
    }

    private async Task EnsureSchemaAsync()
    {
        await using var conn = EcoDb.Create(_connectionString);
        await conn.OpenAsync();
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = _isSql ? CreateTableSqlServer : CreateTableSqlPg;
        await cmd.ExecuteNonQueryAsync();
    }

    public async Task<AuditEntry> AppendAsync(string streamId, string eventType, string payload,
        string payloadHash, string lickSignature, string lickKeyId, string? correlationId,
        CancellationToken ct = default)
    {
        await using var conn = EcoDb.Create(_connectionString);
        await conn.OpenAsync(ct);

        await using var tx = await conn.BeginTransactionAsync(System.Data.IsolationLevel.Serializable, ct);
        try
        {
            // Get current sequence and previous hash for this stream under lock
            await using var seqCmd = conn.CreateCommand();
            seqCmd.Transaction = tx;
            seqCmd.CommandText = _isSql
                ? @"
                SELECT TOP 1 sequence_number, entry_hash
                FROM dbo.audit_entries WITH (UPDLOCK, HOLDLOCK)
                WHERE stream_id = @streamId
                ORDER BY sequence_number DESC"
                : @"
                SELECT sequence_number, entry_hash
                FROM audit_entries
                WHERE stream_id = @streamId
                ORDER BY sequence_number DESC
                LIMIT 1
                FOR UPDATE";
            seqCmd.AddParam("streamId", streamId);

            long seq = 0;
            string prevHash = "genesis";
            await using (var reader = await seqCmd.ExecuteReaderAsync(ct))
            {
                if (await reader.ReadAsync(ct))
                {
                    seq = reader.GetInt64(0) + 1;
                    prevHash = reader.GetString(1);
                }
            }

            var entryHash = _hashChain.ComputeEntryHash(payloadHash, prevHash, seq, streamId);
            var eventId = Guid.NewGuid().ToString("N");

            await using var insertCmd = conn.CreateCommand();
            insertCmd.Transaction = tx;
            insertCmd.CommandText = _isSql
                ? @"
                INSERT INTO dbo.audit_entries
                    (event_id, stream_id, event_type, payload, payload_hash, lick_signature, lick_key_id,
                     sequence_number, previous_hash, entry_hash, correlation_id)
                VALUES
                    (@eventId, @streamId, @eventType, @payload, @payloadHash, @lickSignature, @lickKeyId,
                     @seq, @prevHash, @entryHash, @correlationId)"
                : @"
                INSERT INTO audit_entries
                    (event_id, stream_id, event_type, payload, payload_hash, lick_signature, lick_key_id,
                     sequence_number, previous_hash, entry_hash, correlation_id)
                VALUES
                    (@eventId, @streamId, @eventType, @payload, @payloadHash, @lickSignature, @lickKeyId,
                     @seq, @prevHash, @entryHash, @correlationId)";
            insertCmd.AddParam("eventId", eventId);
            insertCmd.AddParam("streamId", streamId);
            insertCmd.AddParam("eventType", eventType);
            insertCmd.AddParam("payload", payload);
            insertCmd.AddParam("payloadHash", payloadHash);
            insertCmd.AddParam("lickSignature", lickSignature);
            insertCmd.AddParam("lickKeyId", lickKeyId);
            insertCmd.AddParam("seq", seq);
            insertCmd.AddParam("prevHash", prevHash);
            insertCmd.AddParam("entryHash", entryHash);
            insertCmd.AddParam("correlationId", (object?)correlationId ?? DBNull.Value);
            await insertCmd.ExecuteNonQueryAsync(ct);

            await tx.CommitAsync(ct);

            return new AuditEntry
            {
                EventId = eventId,
                StreamId = streamId,
                EventType = eventType,
                Payload = payload,
                PayloadHash = payloadHash,
                LickSignature = lickSignature,
                LickKeyId = lickKeyId,
                SequenceNumber = seq,
                PreviousHash = prevHash,
                EntryHash = entryHash,
                CorrelationId = correlationId
            };
        }
        catch
        {
            await tx.RollbackAsync(ct);
            throw;
        }
    }

    public async Task<AuditEntry?> GetEntryAsync(string eventId, CancellationToken ct = default)
    {
        await using var conn = EcoDb.Create(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = _isSql
            ? @"
            SELECT event_id, stream_id, event_type, payload, payload_hash,
                   lick_signature, lick_key_id, sequence_number, previous_hash,
                   entry_hash, timestamp, correlation_id
            FROM dbo.audit_entries
            WHERE event_id = @eventId"
            : @"
            SELECT event_id, stream_id, event_type, payload, payload_hash,
                   lick_signature, lick_key_id, sequence_number, previous_hash,
                   entry_hash, timestamp, correlation_id
            FROM audit_entries
            WHERE event_id = @eventId";
        cmd.AddParam("eventId", eventId);
        await using var reader = await cmd.ExecuteReaderAsync(ct);
        if (!await reader.ReadAsync(ct)) return null;
        return MapRow(reader);
    }

    public async Task<IReadOnlyList<AuditEntry>> GetStreamAsync(string streamId, CancellationToken ct = default)
    {
        await using var conn = EcoDb.Create(_connectionString);
        await conn.OpenAsync(ct);
        await using var cmd = conn.CreateCommand();
        cmd.CommandText = _isSql
            ? @"
            SELECT event_id, stream_id, event_type, payload, payload_hash,
                   lick_signature, lick_key_id, sequence_number, previous_hash,
                   entry_hash, timestamp, correlation_id
            FROM dbo.audit_entries
            WHERE stream_id = @streamId
            ORDER BY sequence_number"
            : @"
            SELECT event_id, stream_id, event_type, payload, payload_hash,
                   lick_signature, lick_key_id, sequence_number, previous_hash,
                   entry_hash, timestamp, correlation_id
            FROM audit_entries
            WHERE stream_id = @streamId
            ORDER BY sequence_number";
        cmd.AddParam("streamId", streamId);
        await using var reader = await cmd.ExecuteReaderAsync(ct);
        var result = new List<AuditEntry>();
        while (await reader.ReadAsync(ct))
            result.Add(MapRow(reader));
        return result;
    }

    private static AuditEntry MapRow(DbDataReader r) => new()
    {
        EventId = r.GetString(0),
        StreamId = r.GetString(1),
        EventType = r.GetString(2),
        Payload = r.GetString(3),
        PayloadHash = r.GetString(4),
        LickSignature = r.GetString(5),
        LickKeyId = r.GetString(6),
        SequenceNumber = r.GetInt64(7),
        PreviousHash = r.GetString(8),
        EntryHash = r.GetString(9),
        Timestamp = r.GetFieldValue<DateTimeOffset>(10),
        CorrelationId = r.IsDBNull(11) ? null : r.GetString(11)
    };
}
