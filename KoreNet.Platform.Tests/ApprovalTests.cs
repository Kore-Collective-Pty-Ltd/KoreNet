using Microsoft.Extensions.DependencyInjection;
using KoreNet.Platform.Approvals;
using KoreNet.Platform.Contracts;
using KoreNet.Platform.Events;
using Xunit;

namespace KoreNet.Platform.Tests;

public sealed class ApprovalTests
{
    private static (IApprovalEngine Engine, IEventSubscriber Events) New()
    {
        var sp = TestHost.Build();
        return (sp.GetRequiredService<IApprovalEngine>(), sp.GetRequiredService<IEventSubscriber>());
    }

    private static ApprovalRequest Request(params string[] stages) => new()
    {
        Tool = "a.risky",
        CorrelationId = Guid.NewGuid().ToString("D"),
        RequestedBy = "user-1",
        Reason = "risk",
        Stages = stages.Length == 0 ? new[] { "default" } : stages,
    };

    [Fact]
    public async Task Request_publishes_ApprovalRequested()
    {
        var (engine, events) = New();
        var req = await engine.RequestAsync(Request());

        Assert.Equal(ApprovalStatus.Pending, req.Status);
        Assert.Contains(events.Snapshot, e => e is ApprovalRequested a && a.ApprovalId == req.Id);
    }

    [Fact]
    public async Task Single_stage_approve_completes_and_publishes_ApprovalCompleted()
    {
        var (engine, events) = New();
        var req = await engine.RequestAsync(Request());

        var approved = await engine.ApproveAsync(req.Id, "approver-1", "looks good");

        Assert.NotNull(approved);
        Assert.Equal(ApprovalStatus.Approved, approved!.Status);
        Assert.Contains(events.Snapshot, e => e is ApprovalCompleted c && c.ApprovalId == req.Id);
    }

    [Fact]
    public async Task Multi_stage_requires_every_stage_to_approve()
    {
        var (engine, _) = New();
        var req = await engine.RequestAsync(Request("risk", "finance", "sovereign"));

        Assert.Equal(ApprovalStatus.Pending, (await engine.ApproveAsync(req.Id, "risk-officer"))!.Status);
        Assert.Equal(ApprovalStatus.Pending, (await engine.ApproveAsync(req.Id, "finance-officer"))!.Status);
        Assert.Equal(ApprovalStatus.Approved, (await engine.ApproveAsync(req.Id, "sovereign-signer"))!.Status);
    }

    [Fact]
    public async Task Reject_terminates_and_publishes_ApprovalRejected()
    {
        var (engine, events) = New();
        var req = await engine.RequestAsync(Request("risk", "finance"));

        var rejected = await engine.RejectAsync(req.Id, "risk-officer", "insufficient evidence");

        Assert.Equal(ApprovalStatus.Rejected, rejected!.Status);
        Assert.Contains(events.Snapshot, e => e is ApprovalRejected r && r.ApprovalId == req.Id);
    }

    [Fact]
    public async Task List_filters_by_status()
    {
        var (engine, _) = New();
        var a = await engine.RequestAsync(Request());
        await engine.RequestAsync(Request());
        await engine.ApproveAsync(a.Id, "approver");

        Assert.Single(engine.List(ApprovalStatus.Approved));
        Assert.Single(engine.List(ApprovalStatus.Pending));
    }
}
