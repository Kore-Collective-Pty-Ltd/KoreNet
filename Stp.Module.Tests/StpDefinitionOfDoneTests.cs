using Stp.Module.Models;
using Stp.Module.Services;
using Xunit;

namespace Stp.Module.Tests;

/// <summary>
/// Definition-of-done invariants for KORE-NO-INTERNAL-HOLDS-STP-FIX-001.
/// These tests pin the measurable end-state, not just individual flows.
/// </summary>
public class StpDefinitionOfDoneTests
{
    [Fact]
    public void NoDiscretionaryHoldStatesExist()
    {
        // The forward machine contains no hold states whatsoever.
        foreach (var state in StpStates.AllStates)
            Assert.DoesNotContain("HOLD", state);

        // The exception taxonomy contains no hold states either — every
        // exception is a deterministic refusal or active reconciliation.
        foreach (var state in StpExceptionStates.All)
            Assert.DoesNotContain("HOLD", state);

        // Specifically banned legacy dispositions must not exist in either list.
        string[] banned = ["ROUTING_HOLD", "CLEARING_HOLD", "SETTLEMENT_HOLD", "PENDING_INTERNAL_REVIEW"];
        foreach (var b in banned)
        {
            Assert.DoesNotContain(b, StpStates.AllStates);
            Assert.DoesNotContain(b, StpExceptionStates.All);
        }
    }

    [Fact]
    public async Task CorrelationIdPropagatesToEveryEvent()
    {
        var h = new StpFixtures.Harness();
        var transfer = StpFixtures.BankTransfer();
        var result = await h.Orchestrator.ExecuteAsync(transfer);
        Assert.True(result.Executed, result.ExceptionDetail);

        var events = h.Publisher.Events.ToList();
        Assert.NotEmpty(events);
        // correlationId propagation: 100% — every event carries it.
        Assert.All(events, e => Assert.Equal(transfer.CorrelationId, e.CorrelationId));
    }

    [Fact]
    public async Task DestinationPreservedAcrossFailover()
    {
        var h = new StpFixtures.Harness();
        h.AdapterFor(StpRails.FEDWIRE).SendBehaviour = _ => AdapterSubmissionResult.Rejected("down");
        var transfer = StpFixtures.BankTransfer(rail: StpRails.FEDWIRE);
        var approvedAddress = transfer.Destination.Address;
        var result = await h.Orchestrator.ExecuteAsync(transfer);

        Assert.True(result.Executed, result.ExceptionDetail);
        // 100% destination preservation — failover may change rail, never destination.
        Assert.Equal(approvedAddress, transfer.Destination.Address);
        var ledger = await h.Ledger.GetByPaymentIdAsync(transfer.PaymentId, default);
        Assert.Equal(approvedAddress, ledger!.DestinationAddress);
    }

    [Fact]
    public async Task UncertifiedRouteCannotServeStp()
    {
        var h = new StpFixtures.Harness();
        // Strip certification on every route — productionActivation: ROUTE_DISABLED.
        foreach (var route in h.Routes.GetRoutes())
            route.Enabled = false;

        var result = await h.Orchestrator.ExecuteAsync(StpFixtures.BankTransfer());
        Assert.False(result.Executed);
        Assert.Equal(StpExceptionStates.REJECT_NO_ROUTE, result.ExceptionCode);
    }

    [Fact]
    public void RouteStpPermittedRequiresEnabledAndCertified()
    {
        var uncertified = new RouteEntry { Rail = StpRails.ACH, Provider = "X", Enabled = true };
        Assert.False(uncertified.StpPermitted);

        var certifiedDisabled = new RouteEntry
        {
            Rail = StpRails.ACH, Provider = "X", Enabled = false,
            Certification = StpFixtures.FullyCertified
        };
        Assert.False(certifiedDisabled.StpPermitted);

        var certifiedEnabled = new RouteEntry
        {
            Rail = StpRails.ACH, Provider = "X", Enabled = true,
            Certification = StpFixtures.FullyCertified
        };
        Assert.True(certifiedEnabled.StpPermitted);
    }

    [Fact]
    public async Task UnknownOutcomeNeverBlindResends()
    {
        var h = new StpFixtures.Harness();
        h.AckSource.AckProvider = _ => null; // no ack — inconclusive evidence stays RECONCILING
        h.AdapterFor(StpRails.FEDWIRE).SendBehaviour = _ => AdapterSubmissionResult.Unknown(error: "timeout");
        // Query never resolves — transfer stays RECONCILING, never re-submitted.
        var transfer = StpFixtures.BankTransfer(rail: StpRails.FEDWIRE);
        var result = await h.Orchestrator.ExecuteAsync(transfer);

        Assert.Equal(1, h.AdapterFor(StpRails.FEDWIRE).DispatchCount);
        Assert.False(result.Executed);
        Assert.Equal(StpExceptionStates.RECONCILING, result.State);
    }

    [Fact]
    public void FinalityRequiresInternalAndExternalEvidence()
    {
        // internalFinalityDoesNotProveExternalBankCredit: receipt levels are distinct.
        Assert.NotEqual(StpFinalityLevels.INTERNAL_FINAL, StpFinalityLevels.FINAL);

        var bankEvidence = new BankFinalityEvidence();
        Assert.False(bankEvidence.Complete); // nothing asserted → not complete
        var completeBank = new BankFinalityEvidence
        {
            AuthenticatedExternalEvidence = true, BeneficiaryMatch = true,
            DestinationMatch = true, AmountMatch = true, CurrencyMatch = true
        };
        Assert.True(completeBank.Complete);

        var dltEvidence = new DltFinalityEvidence();
        Assert.False(dltEvidence.Complete);
        var completeDlt = new DltFinalityEvidence
        {
            ExpectedNetwork = true, ExpectedAsset = true, ExpectedDestination = true,
            TransactionHashCaptured = true, NetworkFinalityConfirmed = true
        };
        Assert.True(completeDlt.Complete);
    }

    [Fact]
    public void StateMachineHasExactlyTheHandoffStates()
    {
        Assert.Equal(
            ["RECEIVED", "VALIDATING", "VALIDATED", "FUNDED", "PRE_SETTLED", "ROUTED", "SUBMITTED",
             "ACCEPTED", "CLEARING", "SETTLED", "RECONCILED", "FINAL"],
            StpStates.AllStates);
    }

    [Fact]
    public async Task ExceptionStatesAreDeterministicNotHolds()
    {
        var h = new StpFixtures.Harness();
        h.Compliance.Allowed = false;
        var result = await h.Orchestrator.ExecuteAsync(StpFixtures.BankTransfer());

        Assert.False(result.Executed);
        Assert.Equal(StpExceptionStates.COMPLIANCE_EXCEPTION, result.ExceptionCode);

        var record = await h.Store.GetByPaymentIdAsync(result.PaymentId!, default);
        Assert.True(StpExceptionStates.IsTerminalException(record!.State));
    }
}
