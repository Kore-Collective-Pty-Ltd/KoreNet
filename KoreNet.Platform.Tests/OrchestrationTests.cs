using Microsoft.Extensions.DependencyInjection;
using KoreNet.Platform.Contracts;
using KoreNet.Platform.Governance;
using KoreNet.Platform.Orchestration;
using KoreNet.Platform.ToolHub;
using Xunit;

namespace KoreNet.Platform.Tests;

public sealed class OrchestrationTests
{
    private static async Task<(IOrchestrationEngine Engine, IToolRegistry Registry)> Setup(
        IToolInvoker invoker,
        Action<GovernanceOptions>? governance = null,
        params ToolDescriptor[] tools)
    {
        var sp = TestHost.Build(governance, invoker);
        var registry = sp.GetRequiredService<IToolRegistry>();
        var ctx = TestHost.Context();
        foreach (var t in tools)
            await registry.RegisterAsync(t, ctx);
        return (sp.GetRequiredService<IOrchestrationEngine>(), registry);
    }

    [Fact]
    public async Task Sequential_stages_all_execute_and_complete()
    {
        var invoker = new SequenceInvoker().Ok("a.one").Ok("b.two");
        var (engine, _) = await Setup(invoker, null, TestHost.Tool("a.one"), TestHost.Tool("b.two"));

        var plan = new OrchestrationPlan
        {
            Name = "seq",
            Stages = new[]
            {
                new OrchestrationStage { Name = "s1", Steps = new[] { TestHost.Step("a.one") } },
                new OrchestrationStage { Name = "s2", Steps = new[] { TestHost.Step("b.two") } },
            },
        };

        var run = await engine.RunAsync(plan, TestHost.Context());

        Assert.Equal(OrchestrationStatus.Completed, run.Status);
        Assert.All(run.StepResults, r => Assert.Equal("Executed", r.Outcome));
        Assert.NotNull(engine.Get(run.Id));
    }

    [Fact]
    public async Task Steps_in_one_stage_run_in_parallel()
    {
        var invoker = new SequenceInvoker().Ok("a.one").Ok("b.two");
        var (engine, _) = await Setup(invoker, null, TestHost.Tool("a.one"), TestHost.Tool("b.two"));

        var plan = TestHost.Plan("parallel", TestHost.Step("a.one"), TestHost.Step("b.two"));
        var run = await engine.RunAsync(plan, TestHost.Context());

        Assert.Equal(OrchestrationStatus.Completed, run.Status);
        Assert.Equal(2, run.StepResults.Count);
    }

    [Fact]
    public async Task Transient_failure_is_retried_then_succeeds()
    {
        var invoker = new SequenceInvoker().Timeout("a.one").Ok("a.one");
        var (engine, _) = await Setup(invoker, null, TestHost.Tool("a.one"));

        var plan = TestHost.Plan("retry", TestHost.Step("a.one", retries: 1));
        var run = await engine.RunAsync(plan, TestHost.Context());

        Assert.Equal(OrchestrationStatus.Completed, run.Status);
        Assert.Equal("Executed", run.StepResults[0].Outcome);
        Assert.Equal(2, invoker.CallCount("a.one"));
    }

    [Fact]
    public async Task Non_transient_failure_falls_back_to_the_fallback_tool()
    {
        var invoker = new SequenceInvoker().HardFail("a.primary").Ok("a.fallback");
        var (engine, _) = await Setup(invoker, null, TestHost.Tool("a.primary"), TestHost.Tool("a.fallback"));

        var plan = TestHost.Plan("fallback", TestHost.Step("a.primary", fallback: "a.fallback"));
        var run = await engine.RunAsync(plan, TestHost.Context());

        Assert.Equal(OrchestrationStatus.Completed, run.Status);
        Assert.Equal("Executed", run.StepResults[0].Outcome);
        Assert.True(run.StepResults[0].UsedFallback);
    }

    [Fact]
    public async Task Governance_denied_step_fails_the_run()
    {
        var invoker = new ThrowingInvoker(); // must never be called
        var (engine, _) = await Setup(invoker, null, TestHost.Tool("a.secure", permissions: new[] { "admin" }));

        var plan = TestHost.Plan("denied", TestHost.Step("a.secure"));
        var run = await engine.RunAsync(plan, TestHost.Context()); // caller lacks 'admin'

        Assert.Equal(OrchestrationStatus.Failed, run.Status);
        Assert.Equal("Denied", run.StepResults[0].Outcome);
        Assert.Equal("GOVERNANCE_DENIED", run.StepResults[0].ErrorCode);
    }

    [Fact]
    public async Task Approval_required_step_pauses_the_run()
    {
        var invoker = new ThrowingInvoker(); // must never be called before approval
        var (engine, _) = await Setup(invoker, null, TestHost.Tool("a.risky", requiresApproval: true));

        var plan = TestHost.Plan("approval", TestHost.Step("a.risky"));
        var run = await engine.RunAsync(plan, TestHost.Context());

        Assert.Equal(OrchestrationStatus.AwaitingApproval, run.Status);
        Assert.Equal("AwaitingApproval", run.StepResults[0].Outcome);
        Assert.Single(run.PendingApprovals);
        Assert.NotNull(run.StepResults[0].ApprovalId);
    }

    [Fact]
    public async Task Simulate_evaluates_governance_without_invoking_tools()
    {
        var invoker = new ThrowingInvoker(); // proves no invocation happens
        var (engine, _) = await Setup(invoker, null,
            TestHost.Tool("a.ok"), TestHost.Tool("b.secure", permissions: new[] { "admin" }));

        var plan = TestHost.Plan("sim", TestHost.Step("a.ok"), TestHost.Step("b.secure"));
        var run = await engine.SimulateAsync(plan, TestHost.Context());

        Assert.Equal(OrchestrationStatus.Failed, run.Status); // b.secure denied
        Assert.Contains(run.StepResults, r => r.Tool == "a.ok" && r.Outcome == "Executed");
        Assert.Contains(run.StepResults, r => r.Tool == "b.secure" && r.Outcome == "Denied");
    }

    [Fact]
    public async Task Unregistered_tool_fails_the_step()
    {
        var (engine, _) = await Setup(new SequenceInvoker());

        var plan = TestHost.Plan("missing", TestHost.Step("nope.missing"));
        var run = await engine.RunAsync(plan, TestHost.Context());

        Assert.Equal(OrchestrationStatus.Failed, run.Status);
        Assert.Equal("TOOL_NOT_FOUND", run.StepResults[0].ErrorCode);
    }
}
