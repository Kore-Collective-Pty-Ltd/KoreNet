using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Messaging;
using KoreNet.API.Services;
using Microsoft.Extensions.Caching.Distributed;
using Microsoft.Extensions.Caching.Memory;
using Microsoft.Extensions.Logging.Abstractions;
using Microsoft.Extensions.Options;
using Moq;
using Xunit;

namespace KoreNet.API.Tests;

/// <summary>
/// A WAIT step must hold an operation until an explicit decision arrives; these tests
/// exist because the engine previously advanced straight through approvals.
/// </summary>
public class WorkflowApprovalLifecycleTests
{
    private static WorkflowEngineDefinition ApprovalWorkflow() => new()
    {
        WorkflowType = "SOVEREIGN_OPERATION",
        Name = "settlement-release",
        Steps = new List<WorkflowStepDefinition>
        {
            new() { StepId = "approve", StepName = "Await approval", StepType = "WAIT" },
            new() { StepId = "dispatch", StepName = "Dispatch", StepType = "PUBLISH_EVENT" }
        },
        Configuration = new Dictionary<string, object>(),
        Parameters = new Dictionary<string, object>()
    };

    private static (WorkflowEngineService Service, Mock<IMessageBus> Bus) CreateService()
    {
        var cache = new MemoryDistributedCache(
            Options.Create(new MemoryDistributedCacheOptions()));

        var bus = new Mock<IMessageBus>();
        bus.Setup(b => b.PublishAsync(It.IsAny<string>(), It.IsAny<object>()))
            .Returns(Task.CompletedTask);

        var audit = new Mock<IAuditTrail>();
        audit.Setup(a => a.LogAsync(It.IsAny<string>(), It.IsAny<object>()))
            .Returns(Task.CompletedTask);

        var notifications = new Mock<INotificationOrchestrationService>();
        notifications
            .Setup(n => n.NotifyWorkflowStatusAsync(It.IsAny<string>(), It.IsAny<string>()))
            .Returns(Task.CompletedTask);

        var service = new WorkflowEngineService(
            NullLogger<WorkflowEngineService>.Instance,
            bus.Object,
            audit.Object,
            notifications.Object,
            cache);

        return (service, bus);
    }

    // StartWorkflowAsync dispatches execution on a background task, so tests must
    // observe the persisted state rather than assume step timing.
    private static async Task<WorkflowEngineExecution> WaitForStatusAsync(
        WorkflowEngineService service,
        string workflowId,
        string expectedStatus,
        int timeoutMilliseconds = 10000)
    {
        var deadline = DateTime.UtcNow.AddMilliseconds(timeoutMilliseconds);
        while (DateTime.UtcNow < deadline)
        {
            var execution = await service.GetWorkflowStatusAsync(workflowId);
            if (execution != null && execution.Status == expectedStatus)
                return execution;
            await Task.Delay(20);
        }

        var last = await service.GetWorkflowStatusAsync(workflowId);
        throw new TimeoutException(
            $"Workflow {workflowId} never reached '{expectedStatus}'; last status was '{last?.Status}'.");
    }

    [Fact]
    public async Task WaitStep_HoldsWorkflow_AndDoesNotDispatchDownstreamStep()
    {
        var (service, bus) = CreateService();

        var workflowId = await service.StartWorkflowAsync(ApprovalWorkflow());

        var execution = await WaitForStatusAsync(service, workflowId, "WAITING_APPROVAL");

        Assert.Equal("WAITING_APPROVAL", execution.Status);
        Assert.Equal("approve", execution.CurrentStep);
        Assert.DoesNotContain("approve", execution.CompletedSteps);
        bus.Verify(
            b => b.PublishAsync("korenet.workflow.sovereign_operation", It.IsAny<object>()),
            Times.Never);
    }

    [Fact]
    public async Task Approval_ResumesWorkflow_AtNextStep()
    {
        var (service, _) = CreateService();

        var workflowId = await service.StartWorkflowAsync(ApprovalWorkflow());
        await WaitForStatusAsync(service, workflowId, "WAITING_APPROVAL");

        var accepted = await service.RecordApprovalDecisionAsync(workflowId, true, "operator@korenet.cloud");
        var execution = await service.GetWorkflowStatusAsync(workflowId);

        Assert.True(accepted);
        Assert.Equal("dispatch", execution.CurrentStep);
        Assert.Contains("approve", execution.CompletedSteps);
    }

    [Fact]
    public async Task Rejection_TerminatesWorkflow_WithoutAdvancing()
    {
        var (service, bus) = CreateService();

        var workflowId = await service.StartWorkflowAsync(ApprovalWorkflow());
        await WaitForStatusAsync(service, workflowId, "WAITING_APPROVAL");

        var accepted = await service.RecordApprovalDecisionAsync(
            workflowId, false, "operator@korenet.cloud", "insufficient evidence");
        var execution = await service.GetWorkflowStatusAsync(workflowId);

        Assert.True(accepted);
        Assert.Equal("REJECTED", execution.Status);
        Assert.NotNull(execution.CompletedAt);
        Assert.Equal("insufficient evidence", execution.ErrorMessage);
        bus.Verify(
            b => b.PublishAsync("korenet.workflow.sovereign_operation", It.IsAny<object>()),
            Times.Never);
    }

    [Fact]
    public async Task ApprovalDecision_IsRefused_WhenWorkflowIsNoLongerWaiting()
    {
        var (service, _) = CreateService();

        var workflowId = await service.StartWorkflowAsync(ApprovalWorkflow());
        await WaitForStatusAsync(service, workflowId, "WAITING_APPROVAL");

        Assert.True(await service.RecordApprovalDecisionAsync(workflowId, true, "operator@korenet.cloud"));

        // The step already advanced, so a replayed decision must not be accepted again.
        await Assert.ThrowsAsync<InvalidOperationException>(
            () => service.RecordApprovalDecisionAsync(workflowId, true, "operator@korenet.cloud"));
    }

    [Fact]
    public async Task ApprovalDecision_RequiresIdentifiedActor()
    {
        var (service, _) = CreateService();

        var workflowId = await service.StartWorkflowAsync(ApprovalWorkflow());
        await WaitForStatusAsync(service, workflowId, "WAITING_APPROVAL");

        await Assert.ThrowsAsync<ArgumentException>(
            () => service.RecordApprovalDecisionAsync(workflowId, true, "   "));
    }
}
