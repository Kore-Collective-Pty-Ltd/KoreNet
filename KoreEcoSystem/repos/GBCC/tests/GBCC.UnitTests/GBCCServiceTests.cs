using Xunit;
using GBCC.Core;
using GBCC.Core.Services;
using Microsoft.Extensions.Logging.Abstractions;

namespace GBCC.UnitTests;

public class GBCCServiceTests
{
    [Fact]
    public void GetDashboard_ReturnsOperationalStatus()
    {
        var svc = new GBCCService();
        var dashboard = svc.GetDashboard();
        Assert.Equal("Operational", dashboard.TransactionFlowStatus);
    }

    [Fact]
    public void ApprovalService_CreateAndApprove()
    {
        var svc = new ApprovalService(NullLogger<ApprovalService>.Instance);
        var req = svc.CreateRequest("FreezeCorridorZA-US", "admin", "Freeze corridor due to drift", 1);
        Assert.Equal("PendingApproval", req.Status);
        var approved = svc.Approve(req.RequestId, "supervisor");
        Assert.Equal("Approved", approved.Status);
    }

    [Fact]
    public void ApprovalService_SelfApprovalRejected()
    {
        var svc = new ApprovalService(NullLogger<ApprovalService>.Instance);
        var req = svc.CreateRequest("Test", "admin", "Test request");
        Assert.Throws<InvalidOperationException>(() => svc.Approve(req.RequestId, "admin"));
    }

    [Fact]
    public void RunbookService_ExecuteAndComplete()
    {
        var svc = new RunbookService(NullLogger<RunbookService>.Instance);
        var exec = svc.Execute("FreezeCorridorRunbook", "ops", new[] { "StopTransactions", "NotifyCounterparty", "UpdateDashboard" });
        Assert.Equal("Running", exec.Status);
        svc.CompleteStep(exec.ExecutionId, "StopTransactions", "Done");
        svc.CompleteStep(exec.ExecutionId, "NotifyCounterparty", "Email sent");
        var final = svc.CompleteStep(exec.ExecutionId, "UpdateDashboard", "Dashboard updated");
        Assert.Equal("Completed", final!.Status);
    }

    [Fact]
    public void EscalationService_EscalateAndResolve()
    {
        var svc = new EscalationService(NullLogger<EscalationService>.Instance);
        var esc = svc.Escalate("DriftMonitor", "Critical", "Drift > 5% on ZA-US corridor", "ops-team");
        Assert.Equal("Open", esc.Status);
        var resolved = svc.Resolve(esc.EscalationId, "ops-lead");
        Assert.Equal("Resolved", resolved!.Status);
    }
}
