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
        context_json NVARCHAR(MAX) NULL,
        INDEX ix_sniffsniff_alert_status (status, created_at));
IF OBJECT_ID(N'dbo.sniffsniff_alert', 'U') IS NOT NULL AND COL_LENGTH(N'dbo.sniffsniff_alert', N'context_json') IS NULL
    ALTER TABLE dbo.sniffsniff_alert ADD context_json NVARCHAR(MAX) NULL;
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

    /// <summary>Append-only / immutability guards; each is its own batch because CREATE TRIGGER must start a batch.</summary>
    internal static readonly (string Name, string Ddl)[] Triggers =
    {
        ("dbo.trg_sniffsniff_trace_receipt_append_only", @"CREATE TRIGGER dbo.trg_sniffsniff_trace_receipt_append_only
            ON dbo.sniffsniff_trace_receipt INSTEAD OF UPDATE, DELETE
            AS BEGIN THROW 51001, 'sniffsniff_trace_receipt is append-only', 1; END"),
        ("dbo.trg_sniffsniff_trace_immutable", @"CREATE TRIGGER dbo.trg_sniffsniff_trace_immutable
            ON dbo.sniffsniff_trace INSTEAD OF UPDATE, DELETE
            AS BEGIN THROW 51002, 'sniffsniff_trace rows are immutable', 1; END"),
        ("dbo.trg_sniffsniff_span_no_delete", @"CREATE TRIGGER dbo.trg_sniffsniff_span_no_delete
            ON dbo.sniffsniff_span INSTEAD OF DELETE
            AS BEGIN THROW 51003, 'sniffsniff_span rows cannot be deleted', 1; END"),
        ("dbo.trg_sniffsniff_span_end_only", @"CREATE TRIGGER dbo.trg_sniffsniff_span_end_only
            ON dbo.sniffsniff_span AFTER UPDATE
            AS BEGIN
                IF UPDATE(span_id) OR UPDATE(trace_id) OR UPDATE(parent_span_id) OR UPDATE(operation_name)
                   OR UPDATE(start_time) OR EXISTS (SELECT 1 FROM deleted WHERE end_time IS NOT NULL)
                   OR EXISTS (SELECT 1 FROM inserted WHERE end_time IS NULL)
                    THROW 51007, 'sniffsniff_span rows may only be ended, once', 1;
            END"),
        ("dbo.trg_sniffsniff_span_event_immutable", @"CREATE TRIGGER dbo.trg_sniffsniff_span_event_immutable
            ON dbo.sniffsniff_span_event INSTEAD OF UPDATE, DELETE
            AS BEGIN THROW 51004, 'sniffsniff_span_event rows are immutable', 1; END"),
        ("dbo.trg_sniffsniff_route_immutable", @"CREATE TRIGGER dbo.trg_sniffsniff_route_immutable
            ON dbo.sniffsniff_route INSTEAD OF UPDATE, DELETE
            AS BEGIN THROW 51005, 'sniffsniff_route rows are immutable', 1; END"),
        ("dbo.trg_sniffsniff_alert_immutable", @"CREATE TRIGGER dbo.trg_sniffsniff_alert_immutable
            ON dbo.sniffsniff_alert INSTEAD OF UPDATE, DELETE
            AS BEGIN THROW 51006, 'sniffsniff_alert rows are immutable', 1; END"),
    };

    private readonly string? _connectionString;
    private readonly ILogger<SqlTraceStore> _logger;
    private readonly SemaphoreSlim _schemaGate = new(1, 1);
    private volatile bool _schemaReady;
    private readonly object _highWaterLock = new();
    private TraceChainAnchor? _highWater;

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

    public async Task<IReadOnlyList<TraceRecord>> QueryTracesSinceAsync(DateTime sinceUtc, int limit, CancellationToken ct)
    {
        await using var conn = await OpenAsync(ct);
        await using var cmd = Command(conn, null, @"SELECT TOP (@limit) trace_id, service_name, operation_name, status, start_time, end_time
            FROM dbo.sniffsniff_trace
            WHERE start_time >= @since
            ORDER BY start_time DESC",
            ("@limit", limit), ("@since", sinceUtc));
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
            await using (var cmd = Command(conn, tx, @"DECLARE @ended TABLE (span_id CHAR(16), trace_id CHAR(32), parent_span_id CHAR(16), operation_name NVARCHAR(200),
                    status NVARCHAR(40), start_time DATETIME2(7), end_time DATETIME2(7));
                UPDATE dbo.sniffsniff_span SET status = @status, end_time = @end
                OUTPUT inserted.span_id, inserted.trace_id, inserted.parent_span_id, inserted.operation_name,
                       inserted.status, inserted.start_time, inserted.end_time INTO @ended
                WHERE span_id = @id AND end_time IS NULL;
                SELECT span_id, trace_id, parent_span_id, operation_name, status, start_time, end_time FROM @ended;", ("@id", spanId), ("@status", status), ("@end", endTime)))
            await using (var r = await cmd.ExecuteReaderAsync(ct))
            {
                if (await r.ReadAsync(ct)) ended = ReadSpan(r);
            }
            if (ended is not null)
                return await AppendReceiptAsync(conn, tx, "SPAN", ended.SpanId, ended.TraceId, "END", ended, ct);

            // A retried end of an already-ended span returns the original completion rather than NOT_FOUND.
            await using (var existing = Command(conn, tx, @"SELECT span_id, trace_id, parent_span_id, operation_name, status, start_time, end_time
                FROM dbo.sniffsniff_span WHERE span_id = @id AND end_time IS NOT NULL", ("@id", spanId)))
            await using (var r = await existing.ExecuteReaderAsync(ct))
            {
                if (!await r.ReadAsync(ct)) return null;
                ended = ReadSpan(r);
            }
            await using (var prior = Command(conn, tx, @"SELECT TOP 1 seq, previous_hash, record_hash, recorded_at
                FROM dbo.sniffsniff_trace_receipt WHERE entity_type = 'SPAN' AND entity_id = @id AND action = 'END'
                ORDER BY seq DESC", ("@id", spanId)))
            await using (var r = await prior.ExecuteReaderAsync(ct))
            {
                if (!await r.ReadAsync(ct)) throw new InvalidOperationException($"Ended span {spanId} has no END receipt");
                return new TraceReceipt(r.GetInt64(0), r.GetString(1), r.GetString(2), Utc(r.GetDateTime(3)));
            }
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
                (alert_id, alert_name, severity, message, status, created_at, context_json)
                VALUES (@id, @name, @sev, @msg, @status, @created, @context)",
                ("@id", a.AlertId), ("@name", a.AlertName), ("@sev", a.Severity), ("@msg", a.Message),
                ("@status", a.Status), ("@created", a.CreatedAt),
                ("@context", a.Context is null ? null : JsonSerializer.Serialize(a.Context)));
            return await AppendReceiptAsync(conn, tx, "ALERT", a.AlertId, a.AlertId, "CREATE", a, ct);
        }, ct) ?? throw new InvalidOperationException("Trace receipt was not recorded");

    public async Task<IReadOnlyList<AlertRecord>> GetActiveAlertsAsync(string? severity, CancellationToken ct)
    {
        await using var conn = await OpenAsync(ct);
        await using var cmd = Command(conn, null, @"SELECT TOP (500) alert_id, alert_name, severity, message, status, created_at, context_json
            FROM dbo.sniffsniff_alert WHERE status = 'ACTIVE' AND (@sev IS NULL OR severity = @sev)
            ORDER BY created_at DESC", ("@sev", NullIfEmpty(severity)));
        var list = new List<AlertRecord>();
        await using var r = await cmd.ExecuteReaderAsync(ct);
        while (await r.ReadAsync(ct))
            list.Add(ReadAlert(r));
        return list;
    }

    /// <summary>Highest receipt this instance has committed or verified; a shorter chain means receipts were removed.</summary>
    public TraceChainAnchor? HighWater
    {
        get { lock (_highWaterLock) return _highWater; }
    }

    public async Task<TraceChainVerification> VerifyChainAsync(TraceChainAnchor? anchor, CancellationToken ct)
    {
        var anchors = new[] { anchor, HighWater }.OfType<TraceChainAnchor>().ToList();
        var latest = new Dictionary<(string Type, string Id), (long Seq, string Payload, string TraceId)>();
        var spanStarts = new Dictionary<string, (long Seq, string Payload)>();
        await using var conn = await OpenAsync(ct);
        // Shared lock: no write can commit between reading receipts and reading state.
        await using var tx = (SqlTransaction)await conn.BeginTransactionAsync(IsolationLevel.ReadCommitted, ct);
        await AcquireAppLockAsync(conn, tx, ChainLock, "Shared", 30000, ct);

        long expectedSeq = 1, count = 0;
        var previous = TraceChain.GenesisHash;
        await using (var cmd = Command(conn, tx, @"SELECT seq, entity_type, entity_id, trace_id, action, payload_json,
                payload_sha256, previous_hash, record_hash, recorded_at
            FROM dbo.sniffsniff_trace_receipt ORDER BY seq"))
        await using (var r = await cmd.ExecuteReaderAsync(ct))
        {
            while (await r.ReadAsync(ct))
            {
                var seq = r.GetInt64(0);
                if (seq != expectedSeq) return new(false, count, seq, $"sequence gap: expected {expectedSeq}");
                var payload = r.GetString(5);
                var payloadSha = r.GetString(6);
                if (TraceChain.Sha256Hex(payload) != payloadSha) return new(false, count, seq, "payload hash mismatch");
                if (r.GetString(7) != previous) return new(false, count, seq, "previous hash mismatch");
                var expected = TraceChain.ComputeRecordHash(seq, previous, r.GetString(1), r.GetString(2), r.GetString(3),
                    r.GetString(4), payloadSha, Utc(r.GetDateTime(9)));
                if (r.GetString(8) != expected) return new(false, count, seq, "record hash mismatch");
                foreach (var a in anchors)
                    if (a.Sequence == seq && a.RecordHash != expected)
                        return new(false, count, seq, "receipt differs from anchored head");
                latest[(r.GetString(1), r.GetString(2))] = (seq, payload, r.GetString(3));
                if (r.GetString(1) == "SPAN" && r.GetString(4) == "START") spanStarts[r.GetString(2)] = (seq, payload);
                previous = expected;
                expectedSeq++;
                count++;
            }
        }

        foreach (var a in anchors)
            if (count < a.Sequence)
                return new(false, count, count + 1, $"chain truncated: anchored head is receipt {a.Sequence}, chain ends at {count}");

        var stateMismatch = await VerifyStateAsync(conn, tx, latest, spanStarts, ct);
        if (stateMismatch is not null) return stateMismatch with { ReceiptCount = count };

        if (count > 0) RecordHighWater(new TraceChainAnchor(count, previous));
        return new(true, count, null, null);
    }

    /// <summary>Every state row must equal the payload of its latest receipt, and every receipted entity must still exist.</summary>
    private static async Task<TraceChainVerification?> VerifyStateAsync(SqlConnection conn, SqlTransaction tx,
        Dictionary<(string Type, string Id), (long Seq, string Payload, string TraceId)> latest,
        Dictionary<string, (long Seq, string Payload)> spanStarts, CancellationToken ct)
    {
        var current = new Dictionary<(string Type, string Id), string>();
        var rowTraceIds = new Dictionary<(string Type, string Id), string>();
        var spans = new Dictionary<string, SpanRecord>();
        async Task Load(string sql, string type, Func<SqlDataReader, (string Id, object Payload)> map, int? traceIdColumn = null)
        {
            await using var cmd = Command(conn, tx, sql);
            await using var r = await cmd.ExecuteReaderAsync(ct);
            while (await r.ReadAsync(ct))
            {
                var (id, payload) = map(r);
                current[(type, id)] = JsonSerializer.Serialize(payload);
                if (traceIdColumn is { } c) rowTraceIds[(type, id)] = r.GetString(c).Trim();
            }
        }

        await Load("SELECT trace_id, service_name, operation_name, status, start_time, end_time FROM dbo.sniffsniff_trace",
            "TRACE", r => { var t = ReadTrace(r); return (t.TraceId, t); });
        await Load(@"SELECT span_id, trace_id, parent_span_id, operation_name, status, start_time, end_time FROM dbo.sniffsniff_span",
            "SPAN", r =>
            {
                var s = new SpanRecord(r.GetString(0).Trim(), r.GetString(1).Trim(), r.IsDBNull(2) ? null : r.GetString(2).Trim(),
                    r.GetString(3), r.GetString(4), Utc(r.GetDateTime(5)), r.IsDBNull(6) ? null : Utc(r.GetDateTime(6)));
                spans[s.SpanId] = s;
                return (s.SpanId, s);
            });
        await Load("SELECT event_id, span_id, event_name, attributes_json, event_time, trace_id FROM dbo.sniffsniff_span_event",
            "SPAN_EVENT", r =>
            {
                var e = new SpanEvent(r.GetString(0), r.GetString(2),
                    r.IsDBNull(3) ? null : JsonSerializer.Deserialize<Dictionary<string, string>>(r.GetString(3)), Utc(r.GetDateTime(4)));
                return (e.EventId, new { spanId = r.GetString(1).Trim(), e });
            }, traceIdColumn: 5);
        await Load("SELECT route_id, route_name, source_service, destination_service, status, created_at, hops_json FROM dbo.sniffsniff_route",
            "ROUTE", r =>
            {
                var rt = new RouteTrace(r.GetString(0), r.GetString(1), r.GetString(2), r.GetString(3), r.GetString(4),
                    Utc(r.GetDateTime(5)), JsonSerializer.Deserialize<List<string>>(r.GetString(6)) ?? new List<string>());
                return (rt.RouteId, rt);
            });
        await Load("SELECT alert_id, alert_name, severity, message, status, created_at, context_json FROM dbo.sniffsniff_alert",
            "ALERT", r =>
            {
                var a = ReadAlert(r);
                return (a.AlertId, a);
            });

        foreach (var (key, json) in current)
        {
            if (!latest.TryGetValue(key, out var receipt))
                return new(false, 0, null, $"state row without receipt: {key.Type} {key.Id}");
            if (receipt.Payload != json)
                return new(false, 0, receipt.Seq, $"state row differs from its latest receipt: {key.Type} {key.Id}");
            if (rowTraceIds.TryGetValue(key, out var rowTraceId) && rowTraceId != receipt.TraceId)
                return new(false, 0, receipt.Seq, $"state row trace id differs from its receipt: {key.Type} {key.Id}");
        }
        // An END receipt copies the span row, so the fields fixed at START are checked against the START receipt.
        foreach (var (spanId, span) in spans)
        {
            if (!spanStarts.TryGetValue(spanId, out var start))
                return new(false, 0, null, $"span without start receipt: {spanId}");
            var started = JsonSerializer.Deserialize<SpanRecord>(start.Payload);
            if (started is null || span with { Status = started.Status, EndTime = started.EndTime } != started)
                return new(false, 0, start.Seq, $"span differs from its start receipt: {spanId}");
        }
        foreach (var (key, receipt) in latest)
            if (!current.ContainsKey(key))
                return new(false, 0, receipt.Seq, $"receipted entity missing from state: {key.Type} {key.Id}");
        return null;
    }

    private void RecordHighWater(TraceChainAnchor anchor)
    {
        lock (_highWaterLock)
        {
            if (_highWater is null || anchor.Sequence > _highWater.Sequence) _highWater = anchor;
        }
    }

    private async Task<TraceReceipt> AppendReceiptAsync(SqlConnection conn, SqlTransaction tx, string entityType,
        string entityId, string traceId, string action, object payload, CancellationToken ct)
    {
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

        var highWater = HighWater;
        if (highWater is not null && seq - 1 < highWater.Sequence)
            throw new InvalidOperationException(
                $"Trace receipt chain ends at {seq - 1} but this replica has seen receipt {highWater.Sequence}; receipts were removed");

        if (highWater is not null && seq - 1 == highWater.Sequence && previous != highWater.RecordHash)
            throw new InvalidOperationException(
                $"Trace receipt {highWater.Sequence} no longer matches the hash this replica recorded; the chain head was rewritten");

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

    private static async Task AcquireAppLockAsync(SqlConnection conn, SqlTransaction tx, string resource, string mode,
        int timeoutMs, CancellationToken ct)
    {
        var result = new SqlParameter("@result", SqlDbType.Int) { Direction = ParameterDirection.ReturnValue };
        await using var cmd = new SqlCommand("sp_getapplock", conn, tx) { CommandType = CommandType.StoredProcedure };
        cmd.Parameters.AddWithValue("@Resource", resource);
        cmd.Parameters.AddWithValue("@LockMode", mode);
        cmd.Parameters.AddWithValue("@LockOwner", "Transaction");
        cmd.Parameters.AddWithValue("@LockTimeout", timeoutMs);
        cmd.Parameters.Add(result);
        await cmd.ExecuteNonQueryAsync(ct);
        if ((int)result.Value < 0)
            throw new InvalidOperationException($"SQL app lock {resource} ({mode}) not acquired ({result.Value})");
    }

    private async Task<TraceReceipt?> WriteAsync(Func<SqlConnection, SqlTransaction, Task<TraceReceipt?>> work, CancellationToken ct)
    {
        await using var conn = await OpenAsync(ct);
        await using var tx = (SqlTransaction)await conn.BeginTransactionAsync(IsolationLevel.ReadCommitted, ct);
        await AcquireAppLockAsync(conn, tx, ChainLock, "Exclusive", 10000, ct);
        var result = await work(conn, tx);
        if (result is null)
        {
            await tx.RollbackAsync(ct);
            return null;
        }
        await tx.CommitAsync(ct);
        RecordHighWater(new TraceChainAnchor(result.Sequence, result.RecordHash));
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
            // existence checks and CREATE statements atomic across processes.
            await using var tx = (SqlTransaction)await conn.BeginTransactionAsync(IsolationLevel.ReadCommitted, ct);
            await AcquireAppLockAsync(conn, tx, "sniffsniff_trace_schema", "Exclusive", 30000, ct);
            await ExecAsync(conn, tx, ct, Schema);
            foreach (var (name, ddl) in Triggers)
            {
                if (await ScalarAsync(conn, tx, ct, "SELECT OBJECT_ID(@name, 'TR')", ("@name", name)) is null)
                    await ExecAsync(conn, tx, ct, ddl);
            }
            await tx.CommitAsync(ct);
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

    private static SpanRecord ReadSpan(SqlDataReader r) =>
        new(r.GetString(0).Trim(), r.GetString(1).Trim(), r.IsDBNull(2) ? null : r.GetString(2).Trim(),
            r.GetString(3), r.GetString(4), Utc(r.GetDateTime(5)), r.IsDBNull(6) ? null : Utc(r.GetDateTime(6)));

    private static AlertRecord ReadAlert(SqlDataReader r)
    {
        Dictionary<string, string>? context = null;
        if (!r.IsDBNull(6))
            context = JsonSerializer.Deserialize<Dictionary<string, string>>(r.GetString(6));
        return new AlertRecord(r.GetString(0), r.GetString(1), r.GetString(2), r.GetString(3), r.GetString(4), Utc(r.GetDateTime(5)), context);
    }

    private static TraceRecord ReadTrace(SqlDataReader r) =>
        new(r.GetString(0).Trim(), r.GetString(1), r.GetString(2), r.GetString(3), Utc(r.GetDateTime(4)),
            r.IsDBNull(5) ? null : Utc(r.GetDateTime(5)));

    private static DateTime Utc(DateTime value) => DateTime.SpecifyKind(value, DateTimeKind.Utc);

    private static string? NullIfEmpty(string? value) => string.IsNullOrEmpty(value) ? null : value;
}
