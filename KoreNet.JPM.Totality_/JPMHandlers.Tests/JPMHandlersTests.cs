using System.Threading;
using System.Threading.Tasks;
using KoreNet.JPM.Gateway.Handlers;
using KoreNet.JPM.Gateway.Models;
using KoreNet.JPM.Gateway.Services;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace KoreNet.JPM.Gateway.Tests;

/// <summary>
/// Verifies the JPM handlers delegate to their real injected services and map results
/// faithfully — including failing closed (Failed / not-compliant) rather than fabricating
/// a success when the backend does not confirm.
/// </summary>
public class JPMHandlersTests
{
    [Fact]
    public async Task Settlement_MapsProcessed_ToCompletedSuccess()
    {
        var svc = new Mock<IJPMSettlementService>();
        svc.Setup(s => s.ProcessSettlementAsync(It.IsAny<JPMSettlementRequest>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(new JPMSettlementResult { SettlementId = "S1", Status = "PROCESSED" });

        var handler = new JPMSettlementHandler(svc.Object, NullLogger<JPMSettlementHandler>.Instance);
        var result = await handler.ProcessSettlementAsync(new SettlementRequest { SettlementId = "S1", Amount = 10m, Currency = "USD" });

        Assert.True(result.Success);
        Assert.Equal(SettlementStatusEnum.Completed, result.Status);
        Assert.Equal("S1", result.SettlementId);
    }

    [Fact]
    public async Task Settlement_UnknownStatus_FailsClosed()
    {
        var svc = new Mock<IJPMSettlementService>();
        svc.Setup(s => s.ProcessSettlementAsync(It.IsAny<JPMSettlementRequest>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(new JPMSettlementResult { SettlementId = "S2", Status = "SOMETHING_WEIRD" });

        var handler = new JPMSettlementHandler(svc.Object, NullLogger<JPMSettlementHandler>.Instance);
        var result = await handler.ProcessSettlementAsync(new SettlementRequest { SettlementId = "S2", Amount = 10m, Currency = "USD" });

        Assert.False(result.Success);
        Assert.Equal(SettlementStatusEnum.Failed, result.Status);
    }

    [Fact]
    public async Task Compliance_CompliantWhenRegulatorConfirms()
    {
        var reg = new Mock<IRegulatorHologramService>();
        reg.Setup(r => r.ValidateRegulatorComplianceAsync(It.IsAny<string>(), It.IsAny<RegulatorType>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(new RegulatorComplianceResult
            {
                Success = true,
                OverallStatus = "COMPLIANT",
                ComplianceChecks = new() { new ComplianceCheck { CheckName = "AML", Passed = true } }
            });

        var handler = new JPMRegulatorHandler(reg.Object, NullLogger<JPMRegulatorHandler>.Instance);
        var result = await handler.ValidateComplianceAsync(new ComplianceRequest { TransactionId = "T1", Jurisdiction = "ZA" });

        Assert.True(result.IsCompliant);
    }

    [Fact]
    public async Task Compliance_FailsClosed_WhenRegulatorNotCompliant()
    {
        var reg = new Mock<IRegulatorHologramService>();
        reg.Setup(r => r.ValidateRegulatorComplianceAsync(It.IsAny<string>(), It.IsAny<RegulatorType>(), It.IsAny<CancellationToken>()))
            .ReturnsAsync(new RegulatorComplianceResult
            {
                Success = true,
                OverallStatus = "REJECTED",
                ComplianceChecks = new() { new ComplianceCheck { CheckName = "Sanctions", Passed = false, Details = "hit" } }
            });

        var handler = new JPMRegulatorHandler(reg.Object, NullLogger<JPMRegulatorHandler>.Instance);
        var result = await handler.ValidateComplianceAsync(new ComplianceRequest { TransactionId = "T2", Jurisdiction = "US" });

        Assert.False(result.IsCompliant);
        Assert.False(string.IsNullOrEmpty(result.RejectionReason));
    }
}
