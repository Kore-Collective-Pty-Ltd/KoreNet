using Common.Fabric.Audit;
using KoreTradeX.Module.Services;
using Microsoft.AspNetCore.Http;
using Microsoft.Extensions.Logging.Abstractions;
using System.Text.Json;
using Xunit;

namespace KoreTradeX.Module.Tests;

public sealed class KoreTradeXAuditTrailTests
{
    [Fact]
    public async Task NormalAudit_DoesNotPublishInfrastructureError()
    {
        var publisher = new RecordingPublisher();
        var audit = CreateAudit(publisher, new DefaultHttpContext());

        await audit.LogAsync("TradeRead", new { tradeId = "trade-1" });

        Assert.Null(publisher.Event);
    }

    [Fact]
    public async Task GuardViolation_PublishesRequiredStructuredEnvelope()
    {
        var correlationId = Guid.NewGuid();
        var causationId = Guid.NewGuid();
        var context = new DefaultHttpContext();
        context.Request.Headers["X-Correlation-Id"] = correlationId.ToString();
        context.Request.Headers["X-Causation-Id"] = causationId.ToString();
        var publisher = new RecordingPublisher();
        var audit = CreateAudit(publisher, context);
        var safeContext = new
        {
            koreId = "KORE-123",
            rejectionType = "BLOCKED_HEADER",
            rejectionDetail = "X-Simulation-Mode=true",
            path = "/api/orders",
            method = "POST",
            userAgent = "secret-must-not-be-published"
        };

        await audit.LogAsync("SimulationGuardViolation", safeContext);

        var errorEvent = Assert.IsType<InfrastructureErrorEvent>(publisher.Event);
        Assert.Equal(correlationId.ToString(), errorEvent.CorrelationId);
        Assert.Equal(causationId.ToString(), errorEvent.CausationId);
        Assert.Equal("CRITICAL", errorEvent.Severity);
        Assert.Equal("KoreTradeX.Module", errorEvent.Component);
        Assert.Equal("SIMULATION_MODE_BLOCKED", errorEvent.ErrorCode);
        var publishedContext = JsonSerializer.Serialize(errorEvent.Context);
        Assert.Contains("KORE-123", publishedContext);
        Assert.Contains("BLOCKED_HEADER", publishedContext);
        Assert.DoesNotContain("secret-must-not-be-published", publishedContext);
    }

    [Fact]
    public async Task GuardViolation_ReplacesMalformedCallerIdentifiers()
    {
        var context = new DefaultHttpContext();
        context.Request.Headers["X-Correlation-Id"] = "not-a-uuid";
        context.Request.Headers["X-Causation-Id"] = "also-not-a-uuid";
        var publisher = new RecordingPublisher();
        var audit = CreateAudit(publisher, context);

        await audit.LogAsync("SimulationGuardViolation", new { rejectionType = "query" });

        Assert.True(Guid.TryParse(publisher.Event?.CorrelationId, out _));
        Assert.Equal(publisher.Event?.CorrelationId, publisher.Event?.CausationId);
    }

    [Fact]
    public async Task GuardViolation_PropagatesPublisherFailure()
    {
        var audit = CreateAudit(new RecordingPublisher(new InvalidOperationException("bus unavailable")),
            new DefaultHttpContext());

        var exception = await Assert.ThrowsAsync<InvalidOperationException>(() =>
            audit.LogAsync("SimulationGuardViolation", new { rejectionType = "body" }));

        Assert.Equal("bus unavailable", exception.Message);
    }

    private static KoreTradeXAuditTrail CreateAudit(
        IInfrastructureErrorPublisher publisher,
        HttpContext context)
    {
        var accessor = new HttpContextAccessor { HttpContext = context };
        return new KoreTradeXAuditTrail(
            NullLogger<KoreTradeXAuditTrail>.Instance,
            publisher,
            accessor);
    }

    private sealed class RecordingPublisher(Exception? exception = null) : IInfrastructureErrorPublisher
    {
        public InfrastructureErrorEvent? Event { get; private set; }

        public Task PublishAsync(
            InfrastructureErrorEvent errorEvent,
            CancellationToken cancellationToken = default)
        {
            if (exception is not null) throw exception;
            Event = errorEvent;
            return Task.CompletedTask;
        }
    }
}