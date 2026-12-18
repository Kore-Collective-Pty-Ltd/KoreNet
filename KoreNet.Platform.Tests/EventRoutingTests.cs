using Microsoft.Extensions.DependencyInjection;
using KoreNet.Platform.Contracts;
using KoreNet.Platform.Events;
using KoreNet.Platform.Hosting;
using Xunit;

namespace KoreNet.Platform.Tests;

public sealed class EventRoutingTests
{
    private static ServiceProvider Build(
        Action<EventRoutingOptions>? routing = null,
        IPlatformEventTransport? transport = null)
    {
        var services = new ServiceCollection();
        services.AddLogging();
        services.AddKoreNetPlatform();
        if (transport is not null)
            services.AddSingleton(transport); // registered before routing so TryAdd keeps it
        services.AddKoreNetPlatformEventRouting(routing);
        return services.BuildServiceProvider();
    }

    private static async Task PublishAsync(ServiceProvider sp, PlatformEvent @event) =>
        await sp.GetRequiredService<IEventPublisher>().PublishAsync(@event);

    [Fact]
    public async Task ToolExecuted_routes_to_the_tool_exec_topic()
    {
        var sp = Build();
        await PublishAsync(sp, new ToolExecuted { CorrelationId = "c1", Tool = "t.x", Version = "1.0.0", DurationMs = 5, RiskScore = 0 });

        var transport = (InMemoryEventTransport)sp.GetRequiredService<IPlatformEventTransport>();
        var msg = Assert.Single(transport.ForTopic("korenet-platform-tool-exec"));
        Assert.Equal("ToolExecuted", msg.EventType);
        Assert.Equal("c1", msg.CorrelationId);
        Assert.Contains("t.x", msg.BodyJson);
    }

    [Fact]
    public async Task PolicyViolation_routes_to_the_compliance_errors_topic()
    {
        var sp = Build();
        await PublishAsync(sp, new PolicyViolation { CorrelationId = "c2", Tool = "t.x", Policy = "rbac", Detail = "missing perm" });

        var transport = (InMemoryEventTransport)sp.GetRequiredService<IPlatformEventTransport>();
        Assert.Single(transport.ForTopic("korenet-compliance-errors"));
    }

    [Fact]
    public async Task ToolExecutionFailed_routes_to_the_infrastructure_errors_topic()
    {
        var sp = Build();
        await PublishAsync(sp, new ToolExecutionFailed { CorrelationId = "c3", Tool = "t.x", Version = "1.0.0", ErrorCode = "TIMEOUT", ErrorMessage = "x" });

        var transport = (InMemoryEventTransport)sp.GetRequiredService<IPlatformEventTransport>();
        Assert.Single(transport.ForTopic("korenet-infrastructure-errors"));
    }

    [Fact]
    public async Task Routing_still_fans_out_to_in_process_subscribers()
    {
        var sp = Build();
        await PublishAsync(sp, new WorkflowStarted { CorrelationId = "c4", OrchestrationId = "o1", PlanName = "p" });

        // Inner in-process publisher snapshot still records the event (digital-twin/projection path preserved).
        var subscriber = sp.GetRequiredService<IEventSubscriber>();
        Assert.Contains(subscriber.Snapshot, e => e is WorkflowStarted w && w.OrchestrationId == "o1");
    }

    [Fact]
    public void Unmapped_event_type_resolves_to_the_default_topic()
    {
        var options = new EventRoutingOptions();
        Assert.Equal("korenet-platform-events", options.ResolveTopic("SomethingUnmapped"));
        options.DefaultTopic = "custom-default";
        Assert.Equal("custom-default", options.ResolveTopic("SomethingUnmapped"));
    }

    [Fact]
    public async Task Transport_failure_is_swallowed_when_ContinueOnTransportError_is_true()
    {
        var sp = Build(routing: o => o.ContinueOnTransportError = true, transport: new ThrowingTransport());

        // Must not throw despite the transport failing.
        await PublishAsync(sp, new ToolExecuted { CorrelationId = "c5", Tool = "t.x", Version = "1.0.0", DurationMs = 1, RiskScore = 0 });

        // In-process fan-out still succeeded.
        Assert.Contains(sp.GetRequiredService<IEventSubscriber>().Snapshot, e => e is ToolExecuted);
    }

    [Fact]
    public async Task Transport_failure_propagates_when_ContinueOnTransportError_is_false()
    {
        var sp = Build(routing: o => o.ContinueOnTransportError = false, transport: new ThrowingTransport());

        await Assert.ThrowsAsync<InvalidOperationException>(async () =>
            await PublishAsync(sp, new ToolExecuted { CorrelationId = "c6", Tool = "t.x", Version = "1.0.0", DurationMs = 1, RiskScore = 0 }));
    }

    private sealed class ThrowingTransport : IPlatformEventTransport
    {
        public ValueTask SendAsync(TransportMessage message, CancellationToken cancellationToken = default) =>
            throw new InvalidOperationException("bus down");
    }
}
