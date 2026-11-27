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
}
