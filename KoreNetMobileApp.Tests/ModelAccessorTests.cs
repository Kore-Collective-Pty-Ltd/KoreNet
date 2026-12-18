using KoreNetMobileApp.Models;
using Xunit;

namespace KoreNetMobileApp.Tests;

/// <summary>Model-level accessors: canonical status + provenance labelling on wire models.</summary>
public class ModelAccessorTests
{
    [Theory]
    [InlineData("Pending", PaymentLifecycleStatus.AwaitingApproval)]
    [InlineData("approved", PaymentLifecycleStatus.Approved)]
    [InlineData("settled", PaymentLifecycleStatus.Settled)]
    [InlineData("completed", PaymentLifecycleStatus.Settled)]
    [InlineData("RECONCILED", PaymentLifecycleStatus.Reconciled)]
    [InlineData("nonsense-value", PaymentLifecycleStatus.Unknown)]
    [InlineData(null, PaymentLifecycleStatus.Unknown)]
    public void Payment_StatusInfo_MapsWireToCanonical(string? wire, PaymentLifecycleStatus expected)
    {
        var payment = new Payment { Status = wire! };
        Assert.Equal(expected, payment.StatusInfo.Status);
    }

    [Fact]
    public void Payment_InternalCredit_IsNotExternallyVerified()
    {
        var payment = new Payment { Status = "credited" };
        Assert.Equal(PaymentLifecycleStatus.CreditedInternalEvidence, payment.StatusInfo.Status);
        Assert.False(payment.StatusInfo.IsExternallyVerified);
    }

    [Fact]
    public void Payment_BankConfirmedCredit_IsExternallyVerified()
    {
        var payment = new Payment { Status = "bank_confirmed" };
        Assert.Equal(PaymentLifecycleStatus.CreditedBankConfirmed, payment.StatusInfo.Status);
        Assert.True(payment.StatusInfo.IsExternallyVerified);
    }

    [Fact]
    public void Vault_WithoutProvenance_LabelsUnverified()
    {
        var vault = new Vault();
        Assert.Equal("Unverified", vault.ProvenanceLabel);
    }

    [Fact]
    public void Vault_KoreNetLedgerProvenance_LabelsKoreNetLedgerNotConfirmed()
    {
        var vault = new Vault
        {
            Provenance = new DataProvenance
            {
                SourceSystem = ProvenanceSource.KoreNetLedger,
                Environment = ProvenanceEnvironment.Production,
                Verified = true
            }
        };
        Assert.Equal("KoreNet ledger", vault.ProvenanceLabel);
    }

    [Fact]
    public void Vault_KoreNetHostedAgent_IsNeverLabelledBankSide()
    {
        var vault = new Vault
        {
            Provenance = new DataProvenance
            {
                SourceSystem = ProvenanceSource.Agent,
                AgentDeployment = AgentDeploymentLocation.KoreNetAks,
                Environment = ProvenanceEnvironment.Production,
                Verified = true,
                Provider = "STANDARD_BANK"
            }
        };
        Assert.Equal("KoreNet-hosted adapter (not bank-side)", vault.ProvenanceLabel);
    }

    [Fact]
    public void Vault_BankHostedAgent_LabelsBankHostedAgent()
    {
        var vault = new Vault
        {
            Provenance = new DataProvenance
            {
                SourceSystem = ProvenanceSource.Agent,
                AgentDeployment = AgentDeploymentLocation.BankHosted,
                Environment = ProvenanceEnvironment.Production,
                Verified = true
            }
        };
        Assert.Equal("Bank-hosted agent", vault.ProvenanceLabel);
    }

    [Fact]
    public void Payment_DefaultStatus_MapsToAwaitingApproval()
    {
        // The model's client-side default "Pending" must never render as a
        // backend-confirmed state — it is pre-approval at best.
        var payment = new Payment();
        Assert.Equal(PaymentLifecycleStatus.AwaitingApproval, payment.StatusInfo.Status);
        Assert.False(payment.StatusInfo.IsExternallyVerified);
        Assert.Empty(payment.Transitions);
    }
}
