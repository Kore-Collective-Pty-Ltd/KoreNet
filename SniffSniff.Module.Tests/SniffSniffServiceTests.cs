using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Common.Fabric.Messaging;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using SniffSniff.Module.Services;
using Xunit;

namespace SniffSniff.Module.Tests;

public class SniffSniffServiceTests
{
    private readonly Mock<ITraceStore> _store = new();
    private readonly Mock<IMessageBus> _bus = new();

    private SniffSniffService Service() => new(
        NullLogger<SniffSniffService>.Instance,
        Mock.Of<IAuditTrail>(),
        Mock.Of<IStructuredLogger>(),
        Mock.Of<IHttpClientFactory>(),
        _store.Object,
        _bus.Object);

    private static readonly TraceReceipt Receipt = new(1, TraceChain.GenesisHash, new string('a', 64), DateTime.UtcNow);

    [Fact]
    public async Task Unconfigured_store_refuses_writes_and_reports_unhealthy()
    {
        _store.SetupGet(s => s.IsConfigured).Returns(false);
        var svc = Service();

        var trace = await svc.CreateTraceAsync(new CreateTraceRequest("svc", "op"));
        var span = await svc.StartSpanAsync(new StartSpanRequest(trace.TraceId, null, "op"));
        var alert = await svc.CreateAlertAsync(new CreateAlertRequest("a", "HIGH", "m"));
        var health = await svc.GetHealthAsync();

        Assert.False(trace.Success);
        Assert.False(span.Success);
        Assert.False(alert.Success);
        Assert.False(health.IsHealthy);
        _store.Verify(s => s.CreateTraceAsync(It.IsAny<TraceRecord>(), It.IsAny<CancellationToken>()), Times.Never);
    }

    [Fact]
    public async Task Store_failure_fails_closed_and_publishes_to_the_error_topic()
    {
        _store.SetupGet(s => s.IsConfigured).Returns(true);
        _store.Setup(s => s.CreateTraceAsync(It.IsAny<TraceRecord>(), It.IsAny<CancellationToken>()))
            .ThrowsAsync(new InvalidOperationException("db down"));

        var result = await Service().CreateTraceAsync(new CreateTraceRequest("svc", "op"));

        Assert.False(result.Success);
        Assert.Equal("FAILED", result.Status);
        _bus.Verify(b => b.PublishAsync<It.IsAnyType>(SniffSniffService.ErrorTopic, It.IsAny<It.IsAnyType>()), Times.Once);
    }

    [Fact]
    public async Task Span_for_unknown_trace_is_refused()
    {
        _store.SetupGet(s => s.IsConfigured).Returns(true);
        _store.Setup(s => s.StartSpanAsync(It.IsAny<SpanRecord>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync((TraceReceipt?)null);

        var result = await Service().StartSpanAsync(new StartSpanRequest("missing", null, "op"));

        Assert.False(result.Success);
        Assert.Equal("NOT_FOUND", result.Status);
    }

    [Fact]
    public async Task Successful_write_is_persisted_through_the_store()
    {
        _store.SetupGet(s => s.IsConfigured).Returns(true);
        TraceRecord? stored = null;
        _store.Setup(s => s.CreateTraceAsync(It.IsAny<TraceRecord>(), It.IsAny<CancellationToken>()))
            .Callback<TraceRecord, CancellationToken>((t, _) => stored = t)
            .ReturnsAsync(Receipt);

        var result = await Service().CreateTraceAsync(new CreateTraceRequest("svc", "op"));

        Assert.True(result.Success);
        Assert.NotNull(stored);
        Assert.Equal(result.TraceId, stored!.TraceId);
        Assert.Equal("svc", stored.ServiceName);
    }

    [Fact]
    public async Task ScanTelemetry_reports_failed_stuck_and_slow_traces_from_store_evidence()
    {
        _store.SetupGet(s => s.IsConfigured).Returns(true);
        var now = DateTime.UtcNow;
        var traces = new List<TraceRecord>
        {
            new("aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa", "bank", "settle", "FAILED", now.AddMinutes(-1), now.AddSeconds(-30)),
            new("bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb", "bank", "authorize", "ACTIVE", now.AddMinutes(-3), null),
            new("cccccccccccccccccccccccccccccccc", "bank", "post", "COMPLETED", now.AddMinutes(-2), now.AddMinutes(-1)),
            new("dddddddddddddddddddddddddddddddd", "bank", "normal", "ACTIVE", now.AddSeconds(-20), null),
        };
        _store.Setup(s => s.QueryTracesSinceAsync(It.IsAny<DateTime>(), 1000, It.IsAny<CancellationToken>()))
            .ReturnsAsync(traces);

        var result = await Service().ScanTelemetryAsync(5, 0.7);

        Assert.True(result.Success);
        Assert.Equal(4, result.ScannedTraceCount);
        Assert.Equal(3, result.Anomalies.Count);
        Assert.Contains(result.Anomalies, a => a.Type == "TRACE_FAILURE" && a.Severity == 0.95);
        Assert.Contains(result.Anomalies, a => a.Type == "TRACE_STUCK_ACTIVE" && a.Severity == 0.85);
        Assert.Contains(result.Anomalies, a => a.Type == "TRACE_SLOW" && a.Severity == 0.75);
        Assert.DoesNotContain(result.Anomalies, a => a.Data["traceId"].ToString() == "dddddddddddddddddddddddddddddddd");
        Assert.Equal(result.Anomalies.Select(a => a.Id).Distinct().Count(), result.Anomalies.Count);
    }

    [Fact]
    public async Task ScanTelemetry_threshold_filters_lower_severity_evidence()
    {
        _store.SetupGet(s => s.IsConfigured).Returns(true);
        var now = DateTime.UtcNow;
        _store.Setup(s => s.QueryTracesSinceAsync(It.IsAny<DateTime>(), 1000, It.IsAny<CancellationToken>()))
            .ReturnsAsync(new List<TraceRecord>
            {
                new("eeeeeeeeeeeeeeeeeeeeeeeeeeeeeeee", "bank", "post", "COMPLETED", now.AddMinutes(-2), now.AddMinutes(-1)),
                new("ffffffffffffffffffffffffffffffff", "bank", "settle", "FAILED", now.AddMinutes(-1), now.AddSeconds(-30)),
            });

        var result = await Service().ScanTelemetryAsync(5, 0.9);

        Assert.True(result.Success);
        Assert.Single(result.Anomalies);
        Assert.Equal("TRACE_FAILURE", result.Anomalies[0].Type);
    }

    [Fact]
    public async Task ScanTelemetry_unconfigured_store_fails_closed_without_scanning()
    {
        _store.SetupGet(s => s.IsConfigured).Returns(false);

        var result = await Service().ScanTelemetryAsync(5, 0.7);

        Assert.False(result.Success);
        Assert.Equal("Trace store not configured", result.ErrorMessage);
        _store.Verify(s => s.QueryTracesSinceAsync(It.IsAny<DateTime>(), It.IsAny<int>(), It.IsAny<CancellationToken>()), Times.Never);
    }
}
