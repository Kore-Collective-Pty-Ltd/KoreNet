using System.Text;
using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Hummingbird.Module.Services;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;
using ServiceUnderTest = Hummingbird.Module.Services.HummingbirdService;

namespace Hummingbird.Module.Tests;

public sealed class HummingbirdServiceTests
{
    [Fact]
    public async Task TraceLifecyclePersistsMetadataSpansAndHealthCounts()
    {
        var service = CreateService();
        var created = await service.CreateTraceAsync(new("TX-1", "payments", "validate", new() { ["rail"] = "swift" }));
        var span = await service.StartSpanAsync(new(created.TraceId, "compliance"));
        Assert.True(await service.AddSpanEventAsync(span.SpanId, new("screened", DateTime.UtcNow)));
        Assert.True(await service.EndSpanAsync(span.SpanId, new("Completed", new() { ["result"] = "clear" })));
        Assert.True(await service.CompleteTraceAsync(created.TraceId, new("Completed", new() { ["receipt"] = "R-1" })));
        Assert.False(await service.CompleteTraceAsync(created.TraceId, new("Completed")));

        var trace = await service.GetTraceAsync(created.TraceId);
        Assert.Equal("Completed", trace.Status);
        Assert.Equal("R-1", trace.Metadata["receipt"]);
        Assert.Single(trace.Spans);
        Assert.Single(trace.Spans.Single().Events);
        var health = await service.GetHealthAsync();
        Assert.Equal(0, health.ActiveTraces);
        Assert.Equal(1, health.TotalTracesProcessed);
    }

    [Fact]
    public async Task ApiSpanCompletionFeedsMetricsAndLatencyAnalysis()
    {
        var service = CreateService();
        var api = await service.TraceApiRequestAsync(new("/health", "GET", "REQ-1", new()));
        Assert.True(await service.EndSpanAsync(api.SpanId, new("Completed", new() { ["statusCode"] = 200 })));
        Assert.True(await service.CompleteTraceAsync(api.TraceId, new("Completed")));

        var metrics = await service.GetPerformanceMetricsAsync("/health");
        Assert.Equal(1, metrics.TotalRequests);
        Assert.Equal(0, metrics.ErrorCount);
        var latency = await service.AnalyzeLatencyAsync(api.TraceId);
        Assert.Single(latency.Breakdown);
        Assert.Equal("HTTP request", latency.Bottleneck);
    }

    [Fact]
    public async Task LevelTraceQueriesExportsAndReportsContainRealData()
    {
        var service = CreateService();
        var level = await service.CreateLevelTraceAsync(3, new("TX-LEVEL", "ledger", "anchor", new() { ["block"] = 7 }));
        Assert.True(await service.CompleteTraceAsync(level.TraceId, new("Completed")));

        var levels = (await service.GetLevelTracesAsync("TX-LEVEL", 3)).ToArray();
        Assert.Single(levels);
        Assert.Equal("anchor", (await service.GetDetailedLevelTraceAsync(level.TraceId, 3)).Steps.Single().Operation);

        var export = await service.ExportTracesAsync(new([level.TraceId], Format: "json"));
        Assert.True(export.Success);
        Assert.Contains(level.TraceId, Encoding.UTF8.GetString(export.Data!));
        var pdf = await service.GenerateTraceReportAsync("TX-LEVEL", new(Format: "pdf"));
        Assert.StartsWith("%PDF-1.4", Encoding.ASCII.GetString(pdf.Content, 0, 8));
    }

    [Fact]
    public async Task InvalidReferencesAndLevelsFailExplicitly()
    {
        var service = CreateService();
        await Assert.ThrowsAsync<KeyNotFoundException>(() => service.GetTraceAsync("missing"));
        await Assert.ThrowsAsync<ArgumentOutOfRangeException>(() => service.CreateLevelTraceAsync(7, new("TX", "svc", "op", new())));
        var unsupported = await service.ExportTracesAsync(new(Format: "xml"));
        Assert.False(unsupported.Success);
        Assert.NotNull(unsupported.ErrorMessage);
    }

    private static ServiceUnderTest CreateService()
    {
        var audit = new Mock<IAuditTrail>();
        audit.Setup(x => x.LogAsync(It.IsAny<string>(), It.IsAny<object>())).Returns(Task.CompletedTask);
        var structured = new Mock<IStructuredLogger>();
        structured.Setup(x => x.LogInformationAsync(It.IsAny<string>(), It.IsAny<object?>())).Returns(Task.CompletedTask);
        return new ServiceUnderTest(NullLogger<ServiceUnderTest>.Instance, audit.Object, structured.Object);
    }
}