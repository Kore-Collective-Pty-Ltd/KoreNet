using Xunit;
using GBCC.Core.Services;
using Microsoft.Extensions.Logging.Abstractions;

namespace GBCC.IntegrationTests;

public class GBCCIntegrationTests
{
    [Fact]
    public void FullApprovalWorkflow_QuorumOf2()
    {
        var svc = new ApprovalService(NullLogger<ApprovalService>.Instance);
        var req = svc.CreateRequest("DeployToProduction", "dev-lead", "Deploy v2.0.0", 2);
        Assert.Equal("PendingApproval", req.Status);

        var afterFirst = svc.Approve(req.RequestId, "tech-lead");
        Assert.Equal("PendingApproval", afterFirst.Status);
        Assert.Equal(1, afterFirst.CurrentApprovals);

        var afterSecond = svc.Approve(req.RequestId, "cto");
        Assert.Equal("Approved", afterSecond.Status);
        Assert.Equal(2, afterSecond.CurrentApprovals);
    }
}
