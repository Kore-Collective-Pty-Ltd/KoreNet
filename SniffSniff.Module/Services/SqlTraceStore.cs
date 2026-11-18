using System.Data;
using System.Text.Json;
using Microsoft.Data.SqlClient;

namespace SniffSniff.Module.Services;

/// <summary>
/// SQL Server trace store. State lives in <c>dbo.sniffsniff_*</c> tables shared by every replica;
/// each mutation appends a row to <c>dbo.sniffsniff_trace_receipt</c> whose hash commits to the
/// previous receipt, so an edited, deleted or reordered receipt breaks the chain.
/// </summary>
public sealed class SqlTraceStore : ITraceStore
{
    private const string ChainLock = "sniffsniff_trace_receipt_chain";

    internal const string Schema = @"
IF OBJECT_ID(N'dbo.sniffsniff_trace', 'U') IS NULL
    CREATE TABLE dbo.sniffsniff_trace (
        trace_id CHAR(32) NOT NULL PRIMARY KEY,
        service_name NVARCHAR(200) NOT NULL,
        operation_name NVARCHAR(200) NOT NULL,
        status NVARCHAR(40) NOT NULL,
        start_time DATETIME2(7) NOT NULL,
        end_time DATETIME2(7) NULL,
        INDEX ix_sniffsniff_trace_service (service_name, start_time));
IF OBJECT_ID(N'dbo.sniffsniff_span', 'U') IS NULL
    CREATE TABLE dbo.sniffsniff_span (
        span_id CHAR(16) NOT NULL PRIMARY KEY,
        trace_id CHAR(32) NOT NULL REFERENCES dbo.sniffsniff_trace (trace_id),
        parent_span_id CHAR(16) NULL,
        operation_name NVARCHAR(200) NOT NULL,
        status NVARCHAR(40) NOT NULL,
        start_time DATETIME2(7) NOT NULL,
        end_time DATETIME2(7) NULL,
        INDEX ix_sniffsniff_span_trace (trace_id));
IF OBJECT_ID(N'dbo.sniffsniff_span_event', 'U') IS NULL
    CREATE TABLE dbo.sniffsniff_span_event (
        event_id NVARCHAR(64) NOT NULL PRIMARY KEY,
        span_id CHAR(16) NOT NULL REFERENCES dbo.sniffsniff_span (span_id),
        trace_id CHAR(32) NOT NULL,
        event_name NVARCHAR(200) NOT NULL,
        attributes_json NVARCHAR(MAX) NULL,
        event_time DATETIME2(7) NOT NULL);
IF OBJECT_ID(N'dbo.sniffsniff_route', 'U') IS NULL
    CREATE TABLE dbo.sniffsniff_route (
        route_id NVARCHAR(64) NOT NULL PRIMARY KEY,
        route_name NVARCHAR(200) NOT NULL,
        source_service NVARCHAR(200) NOT NULL,
        destination_service NVARCHAR(200) NOT NULL,
        status NVARCHAR(40) NOT NULL,
        created_at DATETIME2(7) NOT NULL,
        hops_json NVARCHAR(MAX) NOT NULL);
IF OBJECT_ID(N'dbo.sniffsniff_alert', 'U') IS NULL
    CREATE TABLE dbo.sniffsniff_alert (
        alert_id NVARCHAR(64) NOT NULL PRIMARY KEY,
        alert_name NVARCHAR(200) NOT NULL,
        severity NVARCHAR(40) NOT NULL,
        message NVARCHAR(2000) NOT NULL,
        status NVARCHAR(40) NOT NULL,
        created_at DATETIME2(7) NOT NULL,
        INDEX ix_sniffsniff_alert_status (status, created_at));
IF OBJECT_ID(N'dbo.sniffsniff_trace_receipt', 'U') IS NULL
    CREATE TABLE dbo.sniffsniff_trace_receipt (
        seq BIGINT NOT NULL PRIMARY KEY,
        entity_type NVARCHAR(20) NOT NULL,
        entity_id NVARCHAR(64) NOT NULL,
        trace_id NVARCHAR(64) NOT NULL,
        action NVARCHAR(40) NOT NULL,
        payload_json NVARCHAR(MAX) NOT NULL,
        payload_sha256 CHAR(64) NOT NULL,
        previous_hash CHAR(64) NOT NULL,
        record_hash CHAR(64) NOT NULL,
        recorded_at DATETIME2(7) NOT NULL,
        INDEX ix_sniffsniff_trace_receipt_trace (trace_id));";

    private readonly string? _connectionString;
    private readonly ILogger<SqlTraceStore> _logger;
    private readonly SemaphoreSlim _schemaGate = new(1, 1);
    private volatile bool _schemaReady;

    public SqlTraceStore(IConfiguration configuration, ILogger<SqlTraceStore> logger)
    {
        _connectionString = configuration.GetConnectionString("SniffSniffDb")
            ?? configuration.GetConnectionString("FabricDb");
        _logger = logger;
        if (!IsConfigured)
            _logger.LogError("SniffSniff trace store has no ConnectionStrings:SniffSniffDb or FabricDb; trace operations will be refused");
    }

    public bool IsConfigured => !string.IsNullOrWhiteSpace(_connectionString);

    public async Task<TraceReceipt> CreateTraceAsync(TraceRecord t, CancellationToken ct) =>
        await WriteAsync(async (conn, tx) =>
        {
            await ExecAsync(conn, tx, ct, @"INSERT INTO dbo.sniffsniff_trace
                (trace_id, service_name, operation_name, status, start_time, end_time)
                VALUES (@id, @svc, @op, @status, @start, @end)",
                ("@id", t.TraceId), ("@svc", t.ServiceName), ("@op", t.OperationName),
                ("@status", t.Status), ("@start", t.StartTime), ("@end", t.EndTime));
            return await AppendReceiptAsync(conn, tx, "TRACE", t.TraceId, t.TraceId, "CREATE", t, ct);
        }, ct) ?? throw new InvalidOperationException("Trace receipt was not recorded");

    public async Task<(TraceRecord Trace, int SpanCount)?> GetTraceAsync(string traceId, CancellationToken ct)
    {
        await using var conn = await OpenAsync(ct);
        await using var cmd = Command(conn, null, @"SELECT trace_id, service_name, operation_name, status, start_time, end_time,
                (SELECT COUNT(*) FROM dbo.sniffsniff_span s WHERE s.trace_id = t.trace_id)
            FROM dbo.sniffsniff_trace t WHERE trace_id = @id", ("@id", traceId));
        await using var r = await cmd.ExecuteReaderAsync(ct);
        if (!await r.ReadAsync(ct)) return null;
        return (ReadTrace(r), r.GetInt32(6));
    }

    public async Task<IReadOnlyList<TraceRecord>> QueryTracesAsync(string? serviceName, string? operationName, int limit, CancellationToken ct)
    {
        await using var conn = await OpenAsync(ct);
        await using var cmd = Command(conn, null, @"SELECT TOP (@limit) trace_id, service_name, operation_name, status, start_time, end_time
            FROM dbo.sniffsniff_trace
            WHERE (@svc IS NULL OR service_name = @svc) AND (@op IS NULL OR operation_name = @op)
            ORDER BY start_time DESC",
            ("@limit", limit), ("@svc", NullIfEmpty(serviceName)), ("@op", NullIfEmpty(operationName)));
        var list = new List<TraceRecord>();
        await using var r = await cmd.ExecuteReaderAsync(ct);
        while (await r.ReadAsync(ct)) list.Add(ReadTrace(r));
        return list;
    }

    public Task<TraceReceipt?> StartSpanAsync(SpanRecord s, CancellationToken ct) =>
        WriteAsync(async (conn, tx) =>
        {
            var exists = await ScalarAsync(conn, tx, ct,
                "SELECT 1 FROM dbo.sniffsniff_trace WITH (UPDLOCK) WHERE trace_id = @id", ("@id", s.TraceId));
            if (exists is null) return null;
            await ExecAsync(conn, tx, ct, @"INSERT INTO dbo.sniffsniff_span
                (span_id, trace_id, parent_span_id, operation_name, status, start_time, end_time)
                VALUES (@id, @trace, @parent, @op, @status, @start, @end)",
                ("@id", s.SpanId), ("@trace", s.TraceId), ("@parent", s.ParentSpanId), ("@op", s.OperationName),
                ("@status", s.Status), ("@start", s.StartTime), ("@end", s.EndTime));
            return await AppendReceiptAsync(conn, tx, "SPAN", s.SpanId, s.TraceId, "START", s, ct);
        }, ct);

    public async Task<(SpanRecord Span, TraceReceipt Receipt)?> EndSpanAsync(string spanId, string status, DateTime endTime, CancellationToken ct)
    {
        SpanRecord? ended = null;
        var receipt = await WriteAsync(async (conn, tx) =>
        {
            await using (var cmd = Command(conn, tx, @"UPDATE dbo.sniffsniff_span SET status = @status, end_time = @end
                OUTPUT inserted.span_id, inserted.trace_id, inserted.parent_span_id, inserted.operation_name,
                       inserted.status, inserted.start_time, inserted.end_time
                WHERE span_id = @id", ("@id", spanId), ("@status", status), ("@end", endTime)))
            await using (var r = await cmd.ExecuteReaderAsync(ct))
            {
                if (!await r.ReadAsync(ct)) return null;
                ended = new SpanRecord(r.GetString(0).Trim(), r.GetString(1).Trim(), r.IsDBNull(2) ? null : r.GetString(2).Trim(),
                    r.GetString(3), r.GetString(4), Utc(r.GetDateTime(5)), r.IsDBNull(6) ? null : Utc(r.GetDateTime(6)));
            }
            return await AppendReceiptAsync(conn, tx, "SPAN", ended.SpanId, ended.TraceId, "END", ended, ct);
        }, ct);
        return receipt is null || ended is null ? null : (ended, receipt);
    }

    public Task<TraceReceipt?> AddSpanEventAsync(string spanId, SpanEvent e, CancellationToken ct) =>
        WriteAsync(async (conn, tx) =>
        {
            var traceId = await ScalarAsync(conn, tx, ct,
                "SELECT trace_id FROM dbo.sniffsniff_span WITH (UPDLOCK) WHERE span_id = @id", ("@id", spanId)) as string;
            if (traceId is null) return null;
            traceId = traceId.Trim();
            await ExecAsync(conn, tx, ct, @"INSERT INTO dbo.sniffsniff_span_event
                (event_id, span_id, trace_id, event_name, attributes_json, event_time)
                VALUES (@id, @span, @trace, @name, @attrs, @ts)",
                ("@id", e.EventId), ("@span", spanId), ("@trace", traceId), ("@name", e.EventName),
                ("@attrs", e.Attributes is null ? null : JsonSerializer.Serialize(e.Attributes)), ("@ts", e.Timestamp));
            return await AppendReceiptAsync(conn, tx, "SPAN_EVENT", e.EventId, traceId, "ADD", new { spanId, e }, ct);
        }, ct);

    public async Task<TraceReceipt> TrackRouteAsync(RouteTrace rt, CancellationToken ct) =>
        await WriteAsync(async (conn, tx) =>
        {
            await ExecAsync(conn, tx, ct, @"INSERT INTO dbo.sniffsniff_route
                (route_id, route_name, source_service, destination_service, status, created_at, hops_json)
                VALUES (@id, @name, @src, @dst, @status, @created, @hops)",
                ("@id", rt.RouteId), ("@name", rt.RouteName), ("@src", rt.SourceService), ("@dst", rt.DestinationService),
                ("@status", rt.Status), ("@created", rt.CreatedAt), ("@hops", JsonSerializer.Serialize(rt.Hops)));
            return await AppendReceiptAsync(conn, tx, "ROUTE", rt.RouteId, rt.RouteId, "TRACK", rt, ct);
        }, ct) ?? throw new InvalidOperationException("Trace receipt was not recorded");

    public async Task<RouteTrace?> GetRouteAsync(string routeId, CancellationToken ct)
    {
        await using var conn = await OpenAsync(ct);
        await using var cmd = Command(conn, null, @"SELECT route_id, route_name, source_service, destination_service, status, created_at, hops_json
            FROM dbo.sniffsniff_route WHERE route_id = @id", ("@id", routeId));
        await using var r = await cmd.ExecuteReaderAsync(ct);
        if (!await r.ReadAsync(ct)) return null;
        return new RouteTrace(r.GetString(0), r.GetString(1), r.GetString(2), r.GetString(3), r.GetString(4),
            Utc(r.GetDateTime(5)), JsonSerializer.Deserialize<List<string>>(r.GetString(6)) ?? new List<string>());
    }

    public async Task<(int TraceCount, double AvgSpanDurationMs)> GetPerformanceAsync(string serviceName, CancellationToken ct)
    {
        await using var conn = await OpenAsync(ct);
        await using var cmd = Command(conn, null, @"SELECT
                (SELECT COUNT(*) FROM dbo.sniffsniff_trace WHERE service_name = @svc),
                (SELECT AVG(CAST(DATEDIFF_BIG(MICROSECOND, s.start_time, s.end_time) AS FLOAT)) / 1000.0
                   FROM dbo.sniffsniff_span s JOIN dbo.sniffsniff_trace t ON t.trace_id = s.trace_id
                  WHERE t.service_name = @svc AND s.end_time IS NOT NULL)", ("@svc", serviceName));
        await using var r = await cmd.ExecuteReaderAsync(ct);
        await r.ReadAsync(ct);
        return (r.GetInt32(0), r.IsDBNull(1) ? 0 : r.GetDouble(1));
    }

    public async Task<TraceReceipt> CreateAlertAsync(AlertRecord a, CancellationToken ct) =>
        await WriteAsync(async (conn, tx) =>
        {
            await ExecAsync(conn, tx, ct, @"INSERT INTO dbo.sniffsniff_alert
                (alert_id, alert_name, severity, message, status, created_at)
                VALUES (@id, @name, @sev, @msg, @status, @created)",
                ("@id", a.AlertId), ("@name", a.AlertName), ("@sev", a.Severity), ("@msg", a.Message),
                ("@status", a.Status), ("@created", a.CreatedAt));
            return await AppendReceiptAsync(conn, tx, "ALERT", a.AlertId, a.AlertId, "CREATE", a, ct);
        }, ct) ?? throw new InvalidOperationException("Trace receipt was not recorded");

    public async Task<IReadOnlyList<AlertRecord>> GetActiveAlertsAsync(string? severity, CancellationToken ct)
    {
        await using var conn = await OpenAsync(ct);
        await using var cmd = Command(conn, null, @"SELECT TOP (500) alert_id, alert_name, severity, message, status, created_at
            FROM dbo.sniffsniff_alert WHERE status = 'ACTIVE' AND (@sev IS NULL OR severity = @sev)
            ORDER BY created_at DESC", ("@sev", NullIfEmpty(severity)));
        var list = new List<AlertRecord>();
        await using var r = await cmd.ExecuteReaderAsync(ct);
        while (await r.ReadAsync(ct))
            list.Add(new AlertRecord(r.GetString(0), r.GetString(1), r.GetString(2), r.GetString(3), r.GetString(4), Utc(r.GetDateTime(5))));
        return list;
    }

    public async Task<TraceChainVerification> VerifyChainAsync(CancellationToken ct)
    {
        await using var conn = await OpenAsync(ct);
        await using var cmd = Command(conn, null, @"SELECT seq, entity_type, entity_id, trace_id, action, payload_json,
                payload_sha256, previous_hash, record_hash, recorded_at
            FROM dbo.sniffsniff_trace_receipt ORDER BY seq");
        await using var r = await cmd.ExecuteReaderAsync(ct);
        long expectedSeq = 1, count = 0;
        var previous = TraceChain.GenesisHash;
        while (await r.ReadAsync(ct))
        {
            var seq = r.GetInt64(0);
            if (seq != expectedSeq) return new(false, count, seq, $"sequence gap: expected {expectedSeq}");
            var payloadSha = r.GetString(6);
            if (TraceChain.Sha256Hex(r.GetString(5)) != payloadSha) return new(false, count, seq, "payload hash mismatch");
            if (r.GetString(7) != previous) return new(false, count, seq, "previous hash mismatch");
            var expected = TraceChain.ComputeRecordHash(seq, previous, r.GetString(1), r.GetString(2), r.GetString(3),
                r.GetString(4), payloadSha, Utc(r.GetDateTime(9)));
            if (r.GetString(8) != expected) return new(false, count, seq, "record hash mismatch");
            previous = expected;
            expectedSeq++;
            count++;
        }
        return new(true, count, null, null);
    }

    private async Task<TraceReceipt> AppendReceiptAsync(SqlConnection conn, SqlTransaction tx, string entityType,
        string entityId, string traceId, string action, object payload, CancellationToken ct)
    {
        var lockResult = new SqlParameter("@result", SqlDbType.Int) { Direction = ParameterDirection.ReturnValue };
        await using (var lockCmd = new SqlCommand("sp_getapplock", conn, tx) { CommandType = CommandType.StoredProcedure })
        {
            lockCmd.Parameters.AddWithValue("@Resource", ChainLock);
            lockCmd.Parameters.AddWithValue("@LockMode", "Exclusive");
            lockCmd.Parameters.AddWithValue("@LockOwner", "Transaction");
            lockCmd.Parameters.AddWithValue("@LockTimeout", 10000);
            lockCmd.Parameters.Add(lockResult);
            await lockCmd.ExecuteNonQueryAsync(ct);
        }
        if ((int)lockResult.Value < 0)
            throw new InvalidOperationException($"Trace receipt chain lock not acquired ({lockResult.Value})");

        long seq = 1;
        var previous = TraceChain.GenesisHash;
        await using (var head = Command(conn, tx, "SELECT TOP 1 seq, record_hash FROM dbo.sniffsniff_trace_receipt ORDER BY seq DESC"))
        await using (var r = await head.ExecuteReaderAsync(ct))
        {
            if (await r.ReadAsync(ct))
            {
                seq = r.GetInt64(0) + 1;
                previous = r.GetString(1);
            }
        }

        var payloadJson = JsonSerializer.Serialize(payload);
        var payloadSha = TraceChain.Sha256Hex(payloadJson);
        var recordedAt = DateTime.UtcNow;
        var recordHash = TraceChain.ComputeRecordHash(seq, previous, entityType, entityId, traceId, action, payloadSha, recordedAt);
        await ExecAsync(conn, tx, ct, @"INSERT INTO dbo.sniffsniff_trace_receipt
            (seq, entity_type, entity_id, trace_id, action, payload_json, payload_sha256, previous_hash, record_hash, recorded_at)
            VALUES (@seq, @type, @entity, @trace, @action, @payload, @payloadSha, @prev, @hash, @at)",
            ("@seq", seq), ("@type", entityType), ("@entity", entityId), ("@trace", traceId), ("@action", action),
            ("@payload", payloadJson), ("@payloadSha", payloadSha), ("@prev", previous), ("@hash", recordHash), ("@at", recordedAt));
        return new TraceReceipt(seq, previous, recordHash, recordedAt);
    }

    private async Task<T?> WriteAsync<T>(Func<SqlConnection, SqlTransaction, Task<T?>> work, CancellationToken ct) where T : class
    {
        await using var conn = await OpenAsync(ct);
        await using var tx = (SqlTransaction)await conn.BeginTransactionAsync(IsolationLevel.ReadCommitted, ct);
        var result = await work(conn, tx);
        if (result is null)
        {
            await tx.RollbackAsync(ct);
            return null;
        }
        await tx.CommitAsync(ct);
        return result;
    }

    private async Task<SqlConnection> OpenAsync(CancellationToken ct)
    {
        if (!IsConfigured) throw new InvalidOperationException("SniffSniff trace store is not configured");
        var conn = new SqlConnection(_connectionString);
        try
        {
            await conn.OpenAsync(ct);
            await EnsureSchemaAsync(conn, ct);
            return conn;
        }
        catch
        {
            await conn.DisposeAsync();
            throw;
        }
    }

    private async Task EnsureSchemaAsync(SqlConnection conn, CancellationToken ct)
    {
        if (_schemaReady) return;
        await _schemaGate.WaitAsync(ct);
        try
        {
            if (_schemaReady) return;
            // Replicas can start together on a fresh database; the app lock makes the
            // IF OBJECT_ID ... CREATE TABLE checks atomic across processes.
            await ExecAsync(conn, null, ct,
                "BEGIN TRAN; DECLARE @r INT; EXEC @r = sp_getapplock @Resource = N'sniffsniff_trace_schema', " +
                "@LockMode = 'Exclusive', @LockOwner = 'Transaction', @LockTimeout = 30000; " +
                "IF @r < 0 BEGIN ROLLBACK; THROW 51000, 'SniffSniff schema lock not acquired', 1; END; " +
                Schema + " COMMIT;");
            _schemaReady = true;
        }
        finally
        {
            _schemaGate.Release();
        }
    }

    private static SqlCommand Command(SqlConnection conn, SqlTransaction? tx, string sql, params (string Name, object? Value)[] ps)
    {
        var cmd = new SqlCommand(sql, conn, tx);
        foreach (var (name, value) in ps)
        {
            var p = cmd.Parameters.AddWithValue(name, value ?? DBNull.Value);
            if (value is DateTime) p.SqlDbType = SqlDbType.DateTime2;
        }
        return cmd;
    }

    private static async Task ExecAsync(SqlConnection conn, SqlTransaction? tx, CancellationToken ct, string sql, params (string, object?)[] ps)
    {
        await using var cmd = Command(conn, tx, sql, ps);
        await cmd.ExecuteNonQueryAsync(ct);
    }

    private static async Task<object?> ScalarAsync(SqlConnection conn, SqlTransaction tx, CancellationToken ct, string sql, params (string, object?)[] ps)
    {
        await using var cmd = Command(conn, tx, sql, ps);
        var v = await cmd.ExecuteScalarAsync(ct);
        return v is DBNull ? null : v;
    }

    private static TraceRecord ReadTrace(SqlDataReader r) =>
        new(r.GetString(0).Trim(), r.GetString(1), r.GetString(2), r.GetString(3), Utc(r.GetDateTime(4)),
            r.IsDBNull(5) ? null : Utc(r.GetDateTime(5)));

    private static DateTime Utc(DateTime value) => DateTime.SpecifyKind(value, DateTimeKind.Utc);

    private static string? NullIfEmpty(string? value) => string.IsNullOrEmpty(value) ? null : value;
}
