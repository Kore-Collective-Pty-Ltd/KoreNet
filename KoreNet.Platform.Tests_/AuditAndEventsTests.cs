using Microsoft.Extensions.DependencyInjection;
using KoreNet.Platform.Approvals;
using KoreNet.Platform.Audit;
using KoreNet.Platform.Contracts;
using KoreNet.Platform.Events;
using KoreNet.Platform.Governance;
using KoreNet.Platform.Mcp;
using KoreNet.Platform.Orchestration;
using KoreNet.Platform.ToolHub;
using Xunit;

namespace KoreNet.Platform.Tests;

public sealed class AuditAndEventsTests
{
    [Fact]
    public async Task Successful_execution_is_audited_and_publishes_ToolExecuted()
    {
        var sp = TestHost.Build(invoker: new SequenceInvoker().Ok("a.one"));
        var registry = sp.GetRequiredService<IToolRegistry>();
        var engine = sp.GetRequiredService<IOrchestrationEngine>();
        var audit = sp.GetRequiredService<IAuditSink>();
        var events = sp.GetRequiredService<IEventSubscriber>();
        var ctx = TestHost.Context();
        await registry.RegisterAsync(TestHost.Tool("a.one"), ctx);

        var run = await engine.RunAsync(TestHost.Plan("p", TestHost.Step("a.one")), ctx);

        var records = audit.Query(correlationId: ctx.CorrelationId);
        Assert.Single(records);
        Assert.Equal("Allow", records[0].PolicyOutcome);
        Assert.Equal("a.one", records[0].Tool);
        Assert.Contains(events.Snapshot, e => e is ToolExecuted t && t.Tool == "a.one");
    }

    [Fact]
    public async Task Denied_execution_is_audited_and_publishes_PolicyViolation()
    {
        var sp = TestHost.Build(invoker: new ThrowingInvoker());
        var registry = sp.GetRequiredService<IToolRegistry>();
        var engine = sp.GetRequiredService<IOrchestrationEngine>();
        var audit = sp.GetRequiredService<IAuditSink>();
        var events = sp.GetRequiredService<IEventSubscriber>();
        var ctx = TestHost.Context();
        await registry.RegisterAsync(TestHost.Tool("a.secure", permissions: new[] { "admin" }), ctx);

        await engine.RunAsync(TestHost.Plan("p", TestHost.Step("a.secure")), ctx);

        var record = Assert.Single(audit.Query(correlationId: ctx.CorrelationId));
        Assert.Equal("Denied", record.PolicyOutcome);
        Assert.Contains(events.Snapshot, e => e is PolicyViolation v && v.Tool == "a.secure");
    }

    [Fact]
    public async Task Every_event_carries_the_correlation_id()
    {
        var sp = TestHost.Build(invoker: new SequenceInvoker().Ok("a.one"));
        var registry = sp.GetRequiredService<IToolRegistry>();
        var engine = sp.GetRequiredService<IOrchestrationEngine>();
        var events = sp.GetRequiredService<IEventSubscriber>();
        var ctx = TestHost.Context();
        await registry.RegisterAsync(TestHost.Tool("a.one"), ctx);

        await engine.RunAsync(TestHost.Plan("p", TestHost.Step("a.one")), ctx);

        Assert.NotEmpty(events.Snapshot);
        Assert.All(events.Snapshot, e => Assert.False(string.IsNullOrWhiteSpace(e.CorrelationId)));
        Assert.Contains(events.Snapshot, e => e is WorkflowStarted);
        Assert.Contains(events.Snapshot, e => e is WorkflowCompleted);
    }
}

public sealed class PlatformWiringTests
{
    [Fact]
    public void All_platform_services_resolve()
    {
        var sp = TestHost.Build();

        Assert.NotNull(sp.GetRequiredService<IToolRegistry>());
        Assert.NotNull(sp.GetRequiredService<IAgentRegistry>());
        Assert.NotNull(sp.GetRequiredService<IGovernanceEngine>());
        Assert.NotNull(sp.GetRequiredService<IApprovalEngine>());
        Assert.NotNull(sp.GetRequiredService<IAuditSink>());
        Assert.NotNull(sp.GetRequiredService<IMcpCatalogGenerator>());
        Assert.NotNull(sp.GetRequiredService<IOrchestrationEngine>());
        Assert.NotNull(sp.GetRequiredService<IEventPublisher>());
        Assert.NotNull(sp.GetRequiredService<IToolInvoker>());
    }

    [Fact]
    public void Agent_registry_registers_and_lists_agents()
    {
        var registry = TestHost.Build().GetRequiredService<IAgentRegistry>();
        registry.Register(new AgentDescriptor { AgentId = "copilot-prime", DisplayName = "Copilot Prime" });

        Assert.NotNull(registry.Get("copilot-prime"));
        Assert.Single(registry.List());
        Assert.True(registry.Remove("copilot-prime"));
    }
}
