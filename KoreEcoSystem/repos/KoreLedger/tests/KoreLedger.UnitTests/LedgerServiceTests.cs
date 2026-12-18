using Xunit;
using KoreLedger.Core;
using KoreLedger.Core.Services;
using Microsoft.Extensions.Logging.Abstractions;

namespace KoreLedger.UnitTests;

public class LedgerServiceTests
{
    private readonly LedgerService _svc = new(NullLogger<LedgerService>.Instance);

    [Fact]
    public void PostEntry_CreatesEntryWithId()
    {
        var entry = _svc.PostEntry("ACC001", "TXN001", "Debit", -1000m, "ZAR");
        Assert.Equal("Posted", entry.Status);
        Assert.Equal(-1000m, entry.Amount);
    }

    [Fact]
    public void GetAccountBalance_SumsPostedEntries()
    {
        _svc.PostEntry("ACC001", "TXN001", "Credit", 5000m, "ZAR");
        _svc.PostEntry("ACC001", "TXN002", "Debit", -2000m, "ZAR");
        Assert.Equal(3000m, _svc.GetAccountBalance("ACC001"));
    }

    [Fact]
    public void CheckCreditLine_ReturnsNotConfigured_WhenNoLimit()
    {
        var result = _svc.CheckCreditLine("INST001");
        Assert.Equal("NotConfigured", result.Status);
        Assert.Equal(0m, result.CreditLimit);
    }

    [Fact]
    public void CheckCreditLine_ReturnsAvailable_WhenUnderLimit()
    {
        _svc.SetCreditLimit("INST001", 1_000_000m);
        _svc.PostEntry("CL-INST001", "TXN001", "Drawdown", -500_000m, "ZAR");
        var result = _svc.CheckCreditLine("INST001");
        Assert.Equal("Available", result.Status);
        Assert.Equal(500_000m, result.AvailableCredit);
    }

    [Fact]
    public void CalculateExposure_RatesRisk()
    {
        var result = _svc.CalculateExposure("INST001", "INST002", 500_000m);
        Assert.Equal("Low", result.RiskRating);
    }

    [Fact]
    public void ParityEngine_CoreVsGL_DetectsDrift()
    {
        var engine = new ParityEngine(NullLogger<ParityEngine>.Instance);
        var result = engine.CheckCoreLedgerParity(100_000m, 99_500m);
        Assert.False(result.InParity);
        Assert.Equal(500m, result.Drift);
    }

    [Fact]
    public void ParityEngine_SuspenseDetection_CriticalThreshold()
    {
        var engine = new ParityEngine(NullLogger<ParityEngine>.Instance);
        var result = engine.DetectSuspense(2_000_000m);
        Assert.True(result.HasSuspense);
        Assert.Equal("Critical", result.Severity);
    }
}
