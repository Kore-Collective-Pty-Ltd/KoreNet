using Common.Fabric.Finality;
using Common.Fabric.ObserverNode.Models;
using Common.Fabric.PaymentConfirmation.Models;
using Common.Fabric.PaymentConfirmation.Services;
using Xunit;

namespace Common.Fabric.Tests.PaymentConfirmation;

public sealed class FinalityVectorProjectionTests
{
    private static readonly DateTimeOffset Now = new(2026, 11, 5, 12, 0, 0, TimeSpan.Zero);

    private static PaymentReference IsoRef() =>
        new(null, "E2E-1", null, null, "SRCBZAJJ", "BNKAZAJJ", "iso20022-pacs");

    private static ObservedEvidence Obs(string id, string subject,
        ProvenanceClass provenance = ProvenanceClass.BankOriginated) =>
        new(id, "obs-za-1", subject, EvidenceKind.PaymentStatusMessage, "BNKAZAJJ",
            provenance, new string('a', 64), Now, Now.AddSeconds(2),
            "iso20022-pacs", $"raw://{id}");

    private static PaymentConfirmationEngine Engine() =>
        new(new InMemoryPaymentEvidenceStore(), new RailFinalityEvaluator());

    private static async Task<PaymentConfirmationRecord> DriveToTop(
        PaymentConfirmationEngine engine, bool withCompliance = true)
    {
        var r = IsoRef();
        var types = new List<PaymentEvidenceType>
        {
            PaymentEvidenceType.Pacs002, PaymentEvidenceType.BankApiStatus,
            PaymentEvidenceType.Camt054, PaymentEvidenceType.PostingConfirmation,
            PaymentEvidenceType.BankStatement,
        };
        if (withCompliance) types.Add(PaymentEvidenceType.ComplianceScreeningEvidence);

        PaymentConfirmationRecord? c = null;
        for (var i = 0; i < types.Count; i++)
        {
            var res = await engine.RecordEvidenceAsync(
                new PaymentEvidenceSubmission(r, types[i], Obs($"ev-{i}", "E2E-1")));
            Assert.True(res.Accepted);
            c = res.Confirmation;
        }
        Assert.Equal(FinalityState.BeneficiaryAvailabilityVerified, c!.CurrentState);
        return c;
    }

    [Fact]
    public async Task FullChain_WithComplianceEvidence_ProducesFullyFinalVector()
    {
        var engine = Engine();
        var record = await DriveToTop(engine, withCompliance: true);

        var v = FinalityVectorProjection.Project(record, Now);

        Assert.Equal(PaymentFinalityPolicy.SchemaVersion, v.SchemaVersion);
        Assert.Equal("FINAL", v.FinalityState);
        Assert.Equal("DELIVERY_FINAL", v.ConvergenceState);
        Assert.Equal("E2E-1", v.PaymentId);
        Assert.Equal(10, v.Dimensions.Count);
        foreach (var name in FinalityVectorProjection.DimensionNames)
            Assert.True(v.Dimensions.ContainsKey(name), $"missing {name}");

        Assert.All(v.Dimensions.Values, d => Assert.Equal("VERIFIED", d.Status));
        Assert.All(v.Dimensions.Values, d => Assert.Equal("PASS", d.VerificationOutcome));
        Assert.True(v.Final);
        Assert.True(PaymentFinalityPolicy.IsFinal(v));
        Assert.True(PaymentFinalityPolicy.IsLiquiditySpendable(v));
    }

    [Fact]
    public async Task FullChain_WithoutCompliance_StaysPending_NotFinal()
    {
        var engine = Engine();
        var record = await DriveToTop(engine, withCompliance: false);

        var v = FinalityVectorProjection.Project(record, Now);

        // Legs converged but compliance authorization is still open, so the
        // vector is DELIVERY_FINAL yet NOT_FINAL — spendable stays false.
        Assert.Equal("NOT_FINAL", v.FinalityState);
        Assert.Equal("DELIVERY_FINAL", v.ConvergenceState);
        Assert.Equal("PENDING_EVIDENCE", v.Dimensions["complianceAuthorization"].Status);
        Assert.False(v.Final);
        Assert.False(PaymentFinalityPolicy.IsFinal(v));
        // Spendability requires compliance authorization — pending compliance
        // evidence keeps the payment unspendable even at the top engine state.
        Assert.False(PaymentFinalityPolicy.IsLiquiditySpendable(v));
        Assert.Contains(v.Escalations, e => e.Contains("compliance", StringComparison.OrdinalIgnoreCase));
    }

    [Fact]
    public async Task InternalComplianceEvidence_DoesNotAuthorize()
    {
        var engine = Engine();
        var record = await DriveToTop(engine, withCompliance: false);
        var r = IsoRef();
        var res = await engine.RecordEvidenceAsync(
            new PaymentEvidenceSubmission(r, PaymentEvidenceType.ComplianceScreeningEvidence,
                Obs("internal-comp", "E2E-1", provenance: ProvenanceClass.InternalProjection)));
        record = res.Confirmation!;

        var v = FinalityVectorProjection.Project(record, Now);

        Assert.Equal("PENDING_EVIDENCE", v.Dimensions["complianceAuthorization"].Status);
        Assert.Equal("INSUFFICIENT_EVIDENCE", v.Dimensions["evidenceAuthenticity"].Status);
        Assert.False(v.Final);
    }

    [Fact]
    public void NullRecord_ProducesPendingVector()
    {
        var v = FinalityVectorProjection.Project(null, Now);

        Assert.Equal("NOT_FINAL", v.FinalityState);
        Assert.Equal("NOT_CONVERGED", v.ConvergenceState);
        Assert.False(v.Final);
        Assert.All(v.Dimensions.Values, d => Assert.NotEqual("VERIFIED", d.Status));
        Assert.False(PaymentFinalityPolicy.IsLiquiditySpendable(v));
    }

    [Fact]
    public async Task MidChain_OnlySatisfiedDimensionsVerified()
    {
        var engine = Engine();
        var r = IsoRef();
        var res = await engine.RecordEvidenceAsync(
            new PaymentEvidenceSubmission(r, PaymentEvidenceType.Pacs002, Obs("e1", "E2E-1")));
        var record = res.Confirmation!;

        var v = FinalityVectorProjection.Project(record, Now);

        Assert.Equal("NOT_FINAL", v.FinalityState);
        Assert.Equal("PARTIALLY_CONVERGED", v.ConvergenceState);
        Assert.Equal("VERIFIED", v.Dimensions["instructionAcceptance"].Status);
        Assert.Equal("PENDING_EVIDENCE", v.Dimensions["beneficiaryCredit"].Status);
        Assert.Equal("PENDING_EVIDENCE", v.Dimensions["interbankSettlement"].Status);
        Assert.False(PaymentFinalityPolicy.IsLiquiditySpendable(v));
        Assert.NotEmpty(PaymentFinalityPolicy.OutstandingConditions(v, "beneficiaryCredit"));
    }

    [Fact]
    public async Task InternalEvidence_MarksAuthenticityInsufficient()
    {
        var engine = Engine();
        var r = IsoRef();
        var res = await engine.RecordEvidenceAsync(
            new PaymentEvidenceSubmission(r, PaymentEvidenceType.PostingConfirmation,
                Obs("e1", "E2E-1", provenance: ProvenanceClass.InternalProjection)));

        var v = FinalityVectorProjection.Project(res.Confirmation, Now);

        Assert.Equal("INSUFFICIENT_EVIDENCE", v.Dimensions["evidenceAuthenticity"].Status);
        Assert.Contains(v.Escalations, e => e.Contains("internal", StringComparison.OrdinalIgnoreCase));
        Assert.False(PaymentFinalityPolicy.IsLiquiditySpendable(v));
    }

    [Fact]
    public async Task RejectedPayment_ProducesRefutedVector()
    {
        var engine = Engine();
        var r = IsoRef();
        await engine.RecordEvidenceAsync(
            new PaymentEvidenceSubmission(r, PaymentEvidenceType.Pacs002, Obs("e1", "E2E-1")));
        var res = await engine.RecordEvidenceAsync(
            new PaymentEvidenceSubmission(r, PaymentEvidenceType.Pacs004, Obs("e2", "E2E-1")));

        var v = FinalityVectorProjection.Project(res.Confirmation, Now);

        Assert.Equal("REFUTED", v.FinalityState);
        Assert.Equal("CONVERGENCE_EXCEPTION", v.ConvergenceState);
        Assert.Equal("DISPUTED", v.Dimensions["interbankSettlement"].Status);
        Assert.Equal("DISPUTED", v.Dimensions["beneficiaryCredit"].Status);
        Assert.False(PaymentFinalityPolicy.IsLiquiditySpendable(v));
        Assert.Contains(v.Escalations, e => e.Contains("rejected", StringComparison.OrdinalIgnoreCase));
    }

    [Fact]
    public async Task DimensionEvidenceReferences_TraceToObservations()
    {
        var engine = Engine();
        var record = await DriveToTop(engine);

        var v = FinalityVectorProjection.Project(record, Now);

        var acceptDim = v.Dimensions["instructionAcceptance"];
        Assert.NotEmpty(acceptDim.EvidenceReferences);
        Assert.All(acceptDim.EvidenceReferences, r => Assert.StartsWith("raw://", r));
        Assert.Equal("BNKAZAJJ", acceptDim.SourceAuthority);
        Assert.Equal("BANK_ATTESTED", acceptDim.Assurance);
    }
}
