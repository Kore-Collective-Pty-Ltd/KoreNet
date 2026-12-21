using KoreNetMobileApp.Models;
using Xunit;

namespace KoreNetMobileApp.Tests;

public class ProvenanceTests
{
    [Fact]
    public void NullProvenance_LabelsUnverified()
    {
        Assert.Equal("Unverified", ProvenanceDisplay.ToLabel(null));
        Assert.Equal("Unverified", ProvenanceDisplay.ToLabel(new DataProvenance()));
    }

    [Fact]
    public void VerifiedBankApi_LabelsBankConfirmed()
    {
        var p = new DataProvenance
        {
            SourceSystem = ProvenanceSource.BankApi,
            Provider = "STANDARD_BANK",
            Environment = ProvenanceEnvironment.Production,
            Verified = true
        };
        Assert.Equal("Bank-confirmed (API)", ProvenanceDisplay.ToLabel(p));
        Assert.True(p.IsExternalBankEvidence);
    }

    [Fact]
    public void ShadowLedger_IsNeverLabelledBankConfirmed()
    {
        var p = new DataProvenance
        {
            SourceSystem = ProvenanceSource.KoreNetShadowLedger,
            Verified = true,
            Environment = ProvenanceEnvironment.Production
        };
        Assert.Equal("KoreNet shadow ledger", ProvenanceDisplay.ToLabel(p));
        Assert.False(p.IsExternalBankEvidence);
    }

    [Fact]
    public void KoreNetHostedAgentNamedAfterBank_IsNotBankSide()
    {
        // A KoreNet-hosted adapter labelled with a bank's name must never
        // present as bank-side confirmation.
        var p = new DataProvenance
        {
            SourceSystem = ProvenanceSource.Agent,
            Provider = "Standard Bank",
            AgentDeployment = AgentDeploymentLocation.KoreNetAks,
            Verified = true,
            Environment = ProvenanceEnvironment.Production
        };
        var label = ProvenanceDisplay.ToLabel(p);
        Assert.Contains("not bank-side", label);
        Assert.False(p.IsExternalBankEvidence);
    }

    [Fact]
    public void BankHostedAgent_CanLabelAsBankHostedAgent()
    {
        var p = new DataProvenance
        {
            SourceSystem = ProvenanceSource.Agent,
            AgentDeployment = AgentDeploymentLocation.BankHosted
        };
        Assert.Equal("Bank-hosted agent", ProvenanceDisplay.ToLabel(p));
    }

    [Fact]
    public void Simulator_NeverPresentsAsReal()
    {
        var p = new DataProvenance
        {
            SourceSystem = ProvenanceSource.Simulator,
            Verified = true,
            Environment = ProvenanceEnvironment.Production
        };
        Assert.Equal("Simulated", ProvenanceDisplay.ToLabel(p));
        Assert.False(p.IsExternalBankEvidence);
    }

    [Fact]
    public void BlockchainRpcVerified_IsBlockchainEvidence()
    {
        var p = new DataProvenance { SourceSystem = ProvenanceSource.BlockchainRpc, Verified = true };
        Assert.True(p.IsBlockchainEvidence);
        Assert.Equal("On-chain confirmed", ProvenanceDisplay.ToLabel(p));
    }
}
