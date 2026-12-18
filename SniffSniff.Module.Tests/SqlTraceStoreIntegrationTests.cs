using Microsoft.Data.SqlClient;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using SniffSniff.Module.Services;
using Xunit;

namespace SniffSniff.Module.Tests;

/// <summary>
/// Runs against a real SQL Server when SNIFFSNIFF_TEST_SQL holds a connection string
/// (e.g. a local mcr.microsoft.com/mssql/server container); otherwise it is a no-op.
/// Each test gets its own database because the tamper tests break the chain on purpose.
/// </summary>
public class SqlTraceStoreIntegrationTests
{
    private static readonly string? Server = Environment.GetEnvironmentVariable("SNIFFSNIFF_TEST_SQL");
    private static readonly CancellationToken Ct = CancellationToken.None;

    private static async Task<string> FreshDatabaseAsync()
    {
        var name = "sniffsniff_it_" + Guid.NewGuid().ToString("N")[..12];
        await using (var conn = new SqlConnection(Server))
        {
            await conn.OpenAsync(Ct);
            await using var cmd = new SqlCommand($"CREATE DATABASE [{name}]", conn);
            await cmd.ExecuteNonQueryAsync(Ct);
        }
        return new SqlConnectionStringBuilder(Server) { InitialCatalog = name }.ConnectionString;
    }

    private static SqlTraceStore Store(string cs) => new(
        new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["ConnectionStrings:SniffSniffDb"] = cs,
        }).Build(),
        NullLogger<SqlTraceStore>.Instance);

    private static string Hex(int bytes) => Convert.ToHexString(System.Security.Cryptography.RandomNumberGenerator.GetBytes(bytes)).ToLowerInvariant();

    private static async Task SqlAsync(string cs, string sql)
    {
        await using var conn = new SqlConnection(cs);
        await conn.OpenAsync(Ct);
        await using var cmd = new SqlCommand(sql, conn);
        await cmd.ExecuteNonQueryAsync(Ct);
    }

    /// <summary>Simulates someone with ALTER rights bypassing the append-only triggers.</summary>
    private static Task BypassTriggersAsync(string cs, string table, string sql) => SqlAsync(cs,
        $"DISABLE TRIGGER ALL ON dbo.{table}; {sql}; ENABLE TRIGGER ALL ON dbo.{table};");

    private static async Task<(string TraceId, string SpanId, TraceReceipt Last)> SeedAsync(SqlTraceStore store)
    {
        var traceId = Hex(16);
        var spanId = Hex(8);
        var start = DateTime.UtcNow;
        await store.CreateTraceAsync(new TraceRecord(traceId, "svc-it", "op", "ACTIVE", start, null), Ct);
        await store.StartSpanAsync(new SpanRecord(spanId, traceId, null, "op", "ACTIVE", start, null), Ct);
        await store.AddSpanEventAsync(spanId, new SpanEvent("EVT-" + Hex(4), "e", new() { ["k"] = "v" }, DateTime.UtcNow), Ct);
        await store.EndSpanAsync(spanId, "COMPLETED", start.AddMilliseconds(250), Ct);
        await store.TrackRouteAsync(new RouteTrace("RT-" + Hex(4), "r", "a", "b", "ACTIVE", DateTime.UtcNow, new() { "a", "b" }), Ct);
        var last = await store.CreateAlertAsync(new AlertRecord("ALT-" + Hex(4), "n", "HIGH", "m", "ACTIVE", DateTime.UtcNow), Ct);
        return (traceId, spanId, last);
    }

    [Fact]
    public async Task Traces_are_shared_across_replicas_and_the_chain_verifies()
    {
        if (string.IsNullOrEmpty(Server)) return;
        var cs = await FreshDatabaseAsync();
        var replicaA = Store(cs);
        var replicaB = Store(cs);

        var traceId = Hex(16);
        var spanId = Hex(8);
        var start = DateTime.UtcNow;
        var r1 = await replicaA.CreateTraceAsync(new TraceRecord(traceId, "svc-it", "op", "ACTIVE", start, null), Ct);
        var r2 = await replicaB.StartSpanAsync(new SpanRecord(spanId, traceId, null, "op", "ACTIVE", start, null), Ct);
        Assert.NotNull(r2);
        Assert.Equal(r1.RecordHash, r2!.PreviousHash);
        Assert.Equal(r1.Sequence + 1, r2.Sequence);

        Assert.NotNull(await replicaA.AddSpanEventAsync(spanId, new SpanEvent("EVT-" + Hex(4), "e", new() { ["k"] = "v" }, DateTime.UtcNow), Ct));
        var ended = await replicaB.EndSpanAsync(spanId, "COMPLETED", start.AddMilliseconds(250), Ct);
        Assert.Equal("COMPLETED", ended!.Value.Span.Status);
        Assert.Null(await replicaA.StartSpanAsync(new SpanRecord(Hex(8), Hex(16), null, "op", "ACTIVE", start, null), Ct));

        var seen = await replicaB.GetTraceAsync(traceId, Ct);
        Assert.Equal(1, seen!.Value.SpanCount);
        Assert.Contains(await replicaB.QueryTracesAsync("svc-it", null, 10, Ct), t => t.TraceId == traceId);
        var (count, avg) = await replicaA.GetPerformanceAsync("svc-it", Ct);
        Assert.True(count >= 1 && avg > 0);

        var routeId = "RT-" + Hex(4);
        await replicaA.TrackRouteAsync(new RouteTrace(routeId, "r", "a", "b", "ACTIVE", DateTime.UtcNow, new() { "a", "b" }), Ct);
        Assert.Equal(new[] { "a", "b" }, (await replicaB.GetRouteAsync(routeId, Ct))!.Hops);
        var alertId = "ALT-" + Hex(4);
        await replicaB.CreateAlertAsync(new AlertRecord(alertId, "n", "HIGH", "m", "ACTIVE", DateTime.UtcNow), Ct);
        Assert.Contains(await replicaA.GetActiveAlertsAsync("HIGH", Ct), a => a.AlertId == alertId);

        var verified = await Store(cs).VerifyChainAsync(null, Ct);
        Assert.True(verified.Valid, verified.Reason);
        Assert.Equal(6, verified.ReceiptCount);
    }

    [Fact]
    public async Task Receipts_and_state_rows_reject_update_and_delete()
    {
        if (string.IsNullOrEmpty(Server)) return;
        var cs = await FreshDatabaseAsync();
        await SeedAsync(Store(cs));

        foreach (var sql in new[]
        {
            "UPDATE dbo.sniffsniff_trace_receipt SET action = 'X'",
            "DELETE FROM dbo.sniffsniff_trace_receipt",
            "UPDATE dbo.sniffsniff_trace SET status = 'X'",
            "DELETE FROM dbo.sniffsniff_span",
            "UPDATE dbo.sniffsniff_span_event SET event_name = 'X'",
            "DELETE FROM dbo.sniffsniff_route",
            "UPDATE dbo.sniffsniff_alert SET message = 'X'",
            "UPDATE dbo.sniffsniff_span SET operation_name = 'X'",
            "UPDATE dbo.sniffsniff_span SET status = 'X', end_time = SYSUTCDATETIME()",
        })
        {
            await Assert.ThrowsAsync<SqlException>(() => SqlAsync(cs, sql));
        }
        Assert.True((await Store(cs).VerifyChainAsync(null, Ct)).Valid);
    }

    [Theory]
    [InlineData("sniffsniff_alert", "UPDATE dbo.sniffsniff_alert SET message = 'edited'", "differs from its latest receipt")]
    [InlineData("sniffsniff_span", "UPDATE dbo.sniffsniff_span SET status = 'FAILED'", "differs from its latest receipt")]
    [InlineData("sniffsniff_route", "DELETE FROM dbo.sniffsniff_route", "missing from state")]
    [InlineData("sniffsniff_trace", "INSERT INTO dbo.sniffsniff_trace VALUES (REPLICATE('f', 32), 's', 'o', 'ACTIVE', SYSUTCDATETIME(), NULL)", "without receipt")]
    [InlineData("sniffsniff_trace_receipt", "UPDATE dbo.sniffsniff_trace_receipt SET payload_json = payload_json + ' ' WHERE seq = 2", "payload hash mismatch")]
    [InlineData("sniffsniff_span_event", "UPDATE dbo.sniffsniff_span_event SET trace_id = REPLICATE('0', 32)", "trace id differs")]
    public async Task Direct_state_or_receipt_tampering_is_detected(string table, string tamper, string reason)
    {
        if (string.IsNullOrEmpty(Server)) return;
        var cs = await FreshDatabaseAsync();
        await SeedAsync(Store(cs));

        await BypassTriggersAsync(cs, table, tamper);

        var result = await Store(cs).VerifyChainAsync(null, Ct);
        Assert.False(result.Valid);
        Assert.Contains(reason, result.Reason);
    }

    [Fact]
    public async Task Deleting_the_newest_receipts_is_detected_and_blocks_further_writes()
    {
        if (string.IsNullOrEmpty(Server)) return;
        var cs = await FreshDatabaseAsync();
        var writer = Store(cs);
        var (_, _, last) = await SeedAsync(writer);
        var externalAnchor = new TraceChainAnchor(last.Sequence, last.RecordHash);

        await BypassTriggersAsync(cs, "sniffsniff_trace_receipt", $"DELETE FROM dbo.sniffsniff_trace_receipt WHERE seq >= {last.Sequence - 1}");

        var byWriter = await writer.VerifyChainAsync(null, Ct);
        Assert.False(byWriter.Valid);
        Assert.Contains("truncated", byWriter.Reason);

        var byFreshReplica = await Store(cs).VerifyChainAsync(externalAnchor, Ct);
        Assert.False(byFreshReplica.Valid);
        Assert.Contains("truncated", byFreshReplica.Reason);

        await Assert.ThrowsAsync<InvalidOperationException>(() =>
            writer.CreateAlertAsync(new AlertRecord("ALT-" + Hex(4), "n", "HIGH", "m", "ACTIVE", DateTime.UtcNow), Ct));
    }

    [Fact]
    public async Task Span_edited_before_it_is_ended_is_detected()
    {
        if (string.IsNullOrEmpty(Server)) return;
        var cs = await FreshDatabaseAsync();
        var writer = Store(cs);
        var traceId = Hex(16);
        var spanId = Hex(8);
        await writer.CreateTraceAsync(new TraceRecord(traceId, "svc-it", "op", "ACTIVE", DateTime.UtcNow, null), Ct);
        await writer.StartSpanAsync(new SpanRecord(spanId, traceId, null, "op", "ACTIVE", DateTime.UtcNow, null), Ct);

        await BypassTriggersAsync(cs, "sniffsniff_span", $"UPDATE dbo.sniffsniff_span SET operation_name = 'edited' WHERE span_id = '{spanId}'");
        Assert.NotNull(await writer.EndSpanAsync(spanId, "COMPLETED", DateTime.UtcNow, Ct));

        var result = await Store(cs).VerifyChainAsync(null, Ct);
        Assert.False(result.Valid);
        Assert.Contains("differs from its start receipt", result.Reason);
    }

    [Fact]
    public async Task Open_span_status_cannot_change_without_ending_and_retried_end_is_idempotent()
    {
        if (string.IsNullOrEmpty(Server)) return;
        var cs = await FreshDatabaseAsync();
        var writer = Store(cs);
        var traceId = Hex(16);
        var spanId = Hex(8);
        await writer.CreateTraceAsync(new TraceRecord(traceId, "svc-it", "op", "ACTIVE", DateTime.UtcNow, null), Ct);
        await writer.StartSpanAsync(new SpanRecord(spanId, traceId, null, "op", "ACTIVE", DateTime.UtcNow, null), Ct);

        await Assert.ThrowsAsync<SqlException>(() => SqlAsync(cs, $"UPDATE dbo.sniffsniff_span SET status = 'X' WHERE span_id = '{spanId}'"));

        var first = await writer.EndSpanAsync(spanId, "COMPLETED", DateTime.UtcNow, Ct);
        var retry = await writer.EndSpanAsync(spanId, "FAILED", DateTime.UtcNow, Ct);
        Assert.NotNull(retry);
        Assert.Equal(first!.Value.Receipt, retry!.Value.Receipt);
        Assert.Equal("COMPLETED", retry.Value.Span.Status);
        Assert.Null(await writer.EndSpanAsync(Hex(8), "COMPLETED", DateTime.UtcNow, Ct));
        Assert.True((await Store(cs).VerifyChainAsync(null, Ct)).Valid);
    }

    [Fact]
    public async Task Rewritten_head_receipt_blocks_further_writes()
    {
        if (string.IsNullOrEmpty(Server)) return;
        var cs = await FreshDatabaseAsync();
        var writer = Store(cs);
        var (_, _, last) = await SeedAsync(writer);

        await BypassTriggersAsync(cs, "sniffsniff_trace_receipt",
            $"UPDATE dbo.sniffsniff_trace_receipt SET record_hash = REPLICATE('a', 64) WHERE seq = {last.Sequence}");

        var ex = await Assert.ThrowsAsync<InvalidOperationException>(() =>
            writer.CreateAlertAsync(new AlertRecord("ALT-" + Hex(4), "n", "HIGH", "m", "ACTIVE", DateTime.UtcNow), Ct));
        Assert.Contains("rewritten", ex.Message);
    }

    [Fact]
    public async Task Rewriting_the_anchored_receipt_is_detected()
    {
        if (string.IsNullOrEmpty(Server)) return;
        var cs = await FreshDatabaseAsync();
        var (_, _, last) = await SeedAsync(Store(cs));

        var forged = new TraceChainAnchor(last.Sequence, new string('0', 64));
        var result = await Store(cs).VerifyChainAsync(forged, Ct);

        Assert.False(result.Valid);
        Assert.Equal(last.Sequence, result.FirstInvalidSequence);
    }
}
