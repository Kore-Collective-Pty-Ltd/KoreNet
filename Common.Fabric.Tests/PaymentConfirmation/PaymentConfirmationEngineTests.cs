using Common.Fabric.ObserverNode.Models;
using Common.Fabric.PaymentConfirmation.Models;
using Common.Fabric.PaymentConfirmation.Services;
using Xunit;

namespace Common.Fabric.Tests.PaymentConfirmation;

public sealed class PaymentConfirmationEngineTests
{
    private static readonly DateTimeOffset Now = new(2026, 8, 18, 12, 0, 0, TimeSpan.Zero);

    private static PaymentReference IsoRef(string endToEnd = "E2E-1") =>
        new(null, endToEnd, null, null, "SRCBZAJJ", "BNKAZAJJ", "iso20022-pacs");

    private static PaymentReference SwiftRef(string uetr) =>
        new(uetr, null, "TRX-1", null, "SRCBZAJJ", "BNKAZAJJ", "swift");

    private static ObservedEvidence Obs(
        string id, string subject,
        ProvenanceClass provenance = ProvenanceClass.BankOriginated,
        EvidenceKind kind = EvidenceKind.PaymentStatusMessage,
        string source = "BNKAZAJJ") =>
        new(id, "obs-za-1", subject, kind, source, provenance, new string('a', 64),
            Now, Now.AddSeconds(2), "iso20022-pacs", $"raw://{id}");

    private static PaymentEvidenceSubmission Submit(
        PaymentReference r, PaymentEvidenceType t, ObservedEvidence o) => new(r, t, o);

    private static PaymentConfirmationEngine Engine() =>
        new(new InMemoryPaymentEvidenceStore(), new RailFinalityEvaluator());

    [Fact]
    public async Task IsoRail_FullExternalEvidenceChain_ReachesBeneficiaryAvailability()
    {
        var engine = Engine();
        var r = IsoRef();

        var steps = new[]
        {
            (PaymentEvidenceType.Pacs002, FinalityState.NetworkConfirmed),
            (PaymentEvidenceType.BankApiStatus, FinalityState.BankAccepted),
            (PaymentEvidenceType.Camt054, FinalityState.BankCreditConfirmed),
            (PaymentEvidenceType.PostingConfirmation, FinalityState.SettlementFinalityConfirmed),
            (PaymentEvidenceType.BankStatement, FinalityState.BeneficiaryAvailabilityVerified),
        };

        PaymentConfirmationRecord? c = null;
        for (var i = 0; i < steps.Length; i++)
        {
            var res = await engine.RecordEvidenceAsync(
                Submit(r, steps[i].Item1, Obs($"ev-{i}", "E2E-1")));
            Assert.True(res.Accepted, $"step {i} rejected: {res.RejectionReason}");
            c = res.Confirmation;
            Assert.Equal(steps[i].Item2, c!.CurrentState);
        }

        Assert.Equal(5, c!.Advancements.Count);
        Assert.All(c.Advancements, a => Assert.Equal("BNKAZAJJ", a.AssertingParty));
    }

    [Fact]
    public async Task Mt103_ConfirmsNetwork_NeverProvesBeneficiaryCredit()
    {
        var engine = Engine();
        var uetr = Guid.NewGuid().ToString();
        var r = SwiftRef(uetr);

        var res = await engine.RecordEvidenceAsync(
            Submit(r, PaymentEvidenceType.Mt103, Obs("ev-1", uetr)));
        Assert.True(res.Accepted);
        Assert.Equal(FinalityState.NetworkConfirmed, res.Confirmation!.CurrentState);

        // A second Mt103 cannot push past network confirmation — bank-side
        // states need bank-originated evidence, and credit needs more still.
        res = await engine.RecordEvidenceAsync(
            Submit(r, PaymentEvidenceType.Mt103, Obs("ev-2", uetr)));
        Assert.True(res.Accepted);
        Assert.Equal(FinalityState.NetworkConfirmed, res.Confirmation!.CurrentState);
        Assert.Single(res.Confirmation!.Advancements);
    }

    [Theory]
    [InlineData(ProvenanceClass.InternalProjection)]
    [InlineData(ProvenanceClass.AgentSelfReport)]
    public async Task InternalAndSelfReportedEvidence_AdvancesNothing(ProvenanceClass provenance)
    {
        var engine = Engine();
        var r = IsoRef();

        var res = await engine.RecordEvidenceAsync(
            Submit(r, PaymentEvidenceType.PostingConfirmation,
                Obs("ev-1", "E2E-1", provenance: provenance)));

        Assert.True(res.Accepted); // recorded, but cannot advance
        Assert.Equal(FinalityState.PendingEvidence, res.Confirmation!.CurrentState);
        Assert.Empty(res.Confirmation!.Advancements);
    }

    [Fact]
    public async Task SwiftRail_CannotReachBeneficiaryAvailability()
    {
        var engine = Engine();
        var uetr = Guid.NewGuid().ToString();
        var r = SwiftRef(uetr);

        await engine.RecordEvidenceAsync(Submit(r, PaymentEvidenceType.Mt199, Obs("e1", uetr)));
        await engine.RecordEvidenceAsync(Submit(r, PaymentEvidenceType.BankApiStatus, Obs("e2", uetr)));
        await engine.RecordEvidenceAsync(Submit(r, PaymentEvidenceType.PostingConfirmation, Obs("e3", uetr)));
        var res = await engine.RecordEvidenceAsync(
            Submit(r, PaymentEvidenceType.SettlementSystemEvidence, Obs("e4", uetr)));
        Assert.Equal(FinalityState.SettlementFinalityConfirmed, res.Confirmation!.CurrentState);

        // Ceiling reached: a beneficiary-availability assertion on SWIFT is
        // recorded but the state cannot advance past the rail's ceiling.
        res = await engine.RecordEvidenceAsync(
            Submit(r, PaymentEvidenceType.BankStatement, Obs("e5", uetr)));
        Assert.Equal(FinalityState.SettlementFinalityConfirmed, res.Confirmation!.CurrentState);
    }

    [Fact]
    public async Task InternalRail_NeverAdvances()
    {
        var engine = Engine();
        var r = new PaymentReference(null, "INT-1", null, null, null, null, "internal");

        var res = await engine.RecordEvidenceAsync(
            Submit(r, PaymentEvidenceType.ObserverAttestation,
                Obs("ev-1", "INT-1", provenance: ProvenanceClass.IndependentObserver)));

        Assert.True(res.Accepted);
        Assert.Equal(FinalityState.PendingEvidence, res.Confirmation!.CurrentState);
    }

    [Fact]
    public async Task RejectionOrReturn_IsTerminal_AndBlocksFurtherEvidence()
    {
        var engine = Engine();
        var r = IsoRef();

        await engine.RecordEvidenceAsync(Submit(r, PaymentEvidenceType.Pacs002, Obs("e1", "E2E-1")));
        var res = await engine.RecordEvidenceAsync(
            Submit(r, PaymentEvidenceType.Pacs004, Obs("e2", "E2E-1")));

        Assert.Equal(PaymentTerminalOutcome.RejectedOrReturned, res.Confirmation!.Terminal);
        Assert.True(res.Confirmation.IsTerminal);

        res = await engine.RecordEvidenceAsync(
            Submit(r, PaymentEvidenceType.BankStatement, Obs("e3", "E2E-1")));
        Assert.False(res.Accepted);
        Assert.Equal("PAYMENT_TERMINAL", res.RejectionReason);
    }

    [Fact]
    public async Task RejectionKindObservation_Terminates_EvenWithoutPacs004()
    {
        var engine = Engine();
        var r = IsoRef();

        var res = await engine.RecordEvidenceAsync(
            Submit(r, PaymentEvidenceType.Camt029,
                Obs("e1", "E2E-1", kind: EvidenceKind.RejectionOrReturn)));

        Assert.Equal(PaymentTerminalOutcome.RejectedOrReturned, res.Confirmation!.Terminal);
    }

    [Fact]
    public async Task DuplicateObservation_IsIdempotent()
    {
        var engine = Engine();
        var r = IsoRef();
        var obs = Obs("dup-1", "E2E-1");

        var first = await engine.RecordEvidenceAsync(Submit(r, PaymentEvidenceType.Pacs002, obs));
        var second = await engine.RecordEvidenceAsync(Submit(r, PaymentEvidenceType.Pacs002, obs));

        Assert.True(first.Accepted && second.Accepted);
        Assert.Equal(FinalityState.NetworkConfirmed, second.Confirmation!.CurrentState);
        Assert.Single(second.Confirmation!.Advancements);
        Assert.Single(second.Confirmation.ObservationIds);
    }

    [Fact]
    public async Task SubjectMismatch_IsRejected()
    {
        var engine = Engine();
        var res = await engine.RecordEvidenceAsync(
            Submit(IsoRef(), PaymentEvidenceType.Pacs002, Obs("e1", "E2E-OTHER")));

        Assert.False(res.Accepted);
        Assert.Equal("SUBJECT_MISMATCH", res.RejectionReason);
    }

    [Fact]
    public async Task UnknownRail_FailsClosed()
    {
        var engine = Engine();
        var r = new PaymentReference(null, "E2E-1", null, null, null, null, "cart-rail");

        var res = await engine.RecordEvidenceAsync(
            Submit(r, PaymentEvidenceType.Pacs002, Obs("e1", "E2E-1")));

        Assert.False(res.Accepted);
        Assert.Equal("UNKNOWN_RAIL", res.RejectionReason);
    }

    [Fact]
    public async Task NonUtcTimestamps_AreRejected()
    {
        var engine = Engine();
        var r = IsoRef();
        var bad = Obs("e1", "E2E-1") with { CapturedAtUtc = Now.ToOffset(TimeSpan.FromHours(2)) };

        var res = await engine.RecordEvidenceAsync(Submit(r, PaymentEvidenceType.Pacs002, bad));

        Assert.False(res.Accepted);
        Assert.Equal("NON_UTC_TIMESTAMPS", res.RejectionReason);
    }

    [Fact]
    public async Task Advancement_RecordsProvenance()
    {
        var engine = Engine();
        var r = IsoRef();

        var res = await engine.RecordEvidenceAsync(
            Submit(r, PaymentEvidenceType.Pacs002, Obs("e1", "E2E-1", source: "CLRGSYZA")));

        var adv = Assert.Single(res.Confirmation!.Advancements);
        Assert.Equal(FinalityState.PendingEvidence, adv.From);
        Assert.Equal(FinalityState.NetworkConfirmed, adv.To);
        Assert.Equal(PaymentEvidenceType.Pacs002, adv.EvidenceType);
        Assert.Equal("CLRGSYZA", adv.AssertingParty);
        Assert.Equal("raw://e1", adv.EvidenceRef);
    }

    [Fact]
    public void Correlation_UetrAndEndToEndRules()
    {
        var a = SwiftRef("aaaaaaaa-0000-0000-0000-000000000001");
        var sameUetr = SwiftRef("AAAAAAAA-0000-0000-0000-000000000001");
        var diffUetr = SwiftRef("bbbbbbbb-0000-0000-0000-000000000002");

        Assert.True(a.Correlates(sameUetr));   // UETR match, case-insensitive
        Assert.False(a.Correlates(diffUetr));  // different UETR never merges

        var x = IsoRef("E2E-9");
        var y = IsoRef("E2E-9");
        var z = new PaymentReference(null, "E2E-9", null, null, null, null, "swift");
        Assert.True(x.Correlates(y));   // EndToEndId + same rail
        Assert.False(x.Correlates(z));  // same EndToEndId, different rail
    }
}
