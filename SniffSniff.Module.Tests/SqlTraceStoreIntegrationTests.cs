using Microsoft.Data.SqlClient;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using SniffSniff.Module.Services;
using Xunit;

namespace SniffSniff.Module.Tests;

/// <summary>
/// Runs against a real SQL Server when SNIFFSNIFF_TEST_SQL holds a connection string
/// (e.g. a local mcr.microsoft.com/mssql/server container); otherwise it is a no-op.
/// </summary>
public class SqlTraceStoreIntegrationTests
{
    private static readonly string? ConnectionString = Environment.GetEnvironmentVariable("SNIFFSNIFF_TEST_SQL");

    private static SqlTraceStore Store() => new(
        new ConfigurationBuilder().AddInMemoryCollection(new Dictionary<string, string?>
        {
            ["ConnectionStrings:SniffSniffDb"] = ConnectionString,
        }).Build(),
        NullLogger<SqlTraceStore>.Instance);

    private static string Hex(int bytes) => Convert.ToHexString(System.Security.Cryptography.RandomNumberGenerator.GetBytes(bytes)).ToLowerInvariant();

    [Fact]
    public async Task Traces_are_shared_across_replicas_and_receipts_are_tamper_evident()
    {
        if (string.IsNullOrEmpty(ConnectionString)) return;
        var ct = CancellationToken.None;
        var replicaA = Store();
        var replicaB = Store();

        var traceId = Hex(16);
        var spanId = Hex(8);
        var start = DateTime.UtcNow;
        var r1 = await replicaA.CreateTraceAsync(new TraceRecord(traceId, "svc-it", "op", "ACTIVE", start, null), ct);
        var r2 = await replicaB.StartSpanAsync(new SpanRecord(spanId, traceId, null, "op", "ACTIVE", start, null), ct);
        Assert.NotNull(r2);
        Assert.Equal(r1.RecordHash, r2!.PreviousHash);
        Assert.Equal(r1.Sequence + 1, r2.Sequence);

        Assert.NotNull(await replicaA.AddSpanEventAsync(spanId, new SpanEvent("EVT-" + Hex(4), "e", new() { ["k"] = "v" }, DateTime.UtcNow), ct));
        var ended = await replicaB.EndSpanAsync(spanId, "COMPLETED", start.AddMilliseconds(250), ct);
        Assert.Equal("COMPLETED", ended!.Value.Span.Status);
        Assert.Null(await replicaA.StartSpanAsync(new SpanRecord(Hex(8), Hex(16), null, "op", "ACTIVE", start, null), ct));

        var seen = await replicaB.GetTraceAsync(traceId, ct);
        Assert.Equal(1, seen!.Value.SpanCount);
        Assert.Contains(await replicaB.QueryTracesAsync("svc-it", null, 10, ct), t => t.TraceId == traceId);
        var (count, avg) = await replicaA.GetPerformanceAsync("svc-it", ct);
        Assert.True(count >= 1 && avg > 0);

        var routeId = "RT-" + Hex(4);
        await replicaA.TrackRouteAsync(new RouteTrace(routeId, "r", "a", "b", "ACTIVE", DateTime.UtcNow, new() { "a", "b" }), ct);
        Assert.Equal(new[] { "a", "b" }, (await replicaB.GetRouteAsync(routeId, ct))!.Hops);
        var alertId = "ALT-" + Hex(4);
        await replicaB.CreateAlertAsync(new AlertRecord(alertId, "n", "HIGH", "m", "ACTIVE", DateTime.UtcNow), ct);
        Assert.Contains(await replicaA.GetActiveAlertsAsync("HIGH", ct), a => a.AlertId == alertId);

        Assert.True((await replicaA.VerifyChainAsync(ct)).Valid);

        await using (var conn = new SqlConnection(ConnectionString))
        {
            await conn.OpenAsync(ct);
            await using var cmd = new SqlCommand(
                "UPDATE dbo.sniffsniff_trace_receipt SET payload_json = payload_json + ' ' WHERE seq = @seq", conn);
            cmd.Parameters.AddWithValue("@seq", r2.Sequence);
            await cmd.ExecuteNonQueryAsync(ct);
        }
        var broken = await replicaB.VerifyChainAsync(ct);
        Assert.False(broken.Valid);
        Assert.Equal(r2.Sequence, broken.FirstInvalidSequence);
    }
}
